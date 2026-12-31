"""Explicit 4.9A diagnostics, separate from the unchanged acceptance test.

PYTEST_DONT_REWRITE
"""
import asyncio
from collections import defaultdict
import gc
import json
from pathlib import Path
import runpy
from statistics import median
import sys
from time import get_clock_info, perf_counter as now, process_time
from uuid import UUID

import httpx
from sqlalchemy import select

from backend.app.main import app
from backend.app.models import TelemetryMetric
from backend.app.proxy.profiles import DEMO_ROUTES
from backend.app.routers import proxy
from backend.app.shield import sanitizer, worker
from backend.tests.shield_evaluation import arm, breaches, emit, endpoint
from backend.tests.shield_gate import percentile
from backend.tests.test_observation_worker import registry
from backend.tests.test_proxy_live import DEMO, ORIGIN
from backend.tests.test_shield_policy import config, spec
from backend.tests.test_shield_worker import reconcile
from backend.tests.test_stage3_evaluation import working_set_mib


def distribution(values):
    if not values:
        return [None] * 4
    return [median(values), percentile(values), percentile(values, 99), max(values)]


class Meter:
    def __init__(self):
        self.samples = []
        self.timers = []
        self.memory = []
        self.stops = []
        self.cost = defaultdict(list)
        self.writer = app.state.worker
        self.shield = app.state.shield

    def gc_event(self, event, info):
        if event == "start":
            self.begin_gc = now()
        elif hasattr(self, "begin_gc"):
            self.stops.append((self.begin_gc, now()))

    def depths(self):
        return self.shield.queue.qsize() if self.shield else 0, self.writer.queue.qsize()

    def mark(self):
        w = self.writer.counts
        s = self.shield.counts if self.shield else {}
        return (now(), process_time(), len(self.samples), self.depths(),
                [s.get("accepted", 0), s.get("success", 0), w["persisted"],
                 w["queue_wait_ms"], w["persisted_ms"], len(self.timers)],
                sys.getallocatedblocks())

    async def probe(self):
        while True:
            start = now()
            await asyncio.sleep(0.005)
            wake = now()
            self.memory.append(working_set_mib())
            self.samples.append((start, wake, self.depths(), 1000 * (now() - wake)))

    async def delay(self):
        start = now()
        await asyncio.sleep(0.020)
        self.timers.append((start, now()))

    def wrap(self, patch, module, name, label):
        original = getattr(module, name)

        def timed(*args, **kwargs):
            start = now()
            result = original(*args, **kwargs)
            self.cost[label].append(1000 * (now() - start))
            return result

        patch.setattr(module, name, timed)

    def phase(self, begin, end):
        elapsed = end[0] - begin[0]
        samples = self.samples[begin[2]:end[2]]
        lag = [(b - a) * 1000 - 5 for a, b, _, _ in samples]
        peaks = [max(seq) for seq in zip(begin[3], end[3], *(s[2] for s in samples))]
        counts = [b - a for a, b in zip(begin[4], end[4])]
        pauses = [(a, b) for a, b in self.stops if begin[0] <= b < end[0]]
        return dict(ms=1000 * elapsed, cpu=100 * (end[1] - begin[1]) / elapsed,
                    n=len(lag), lag=distribution(lag), peak=peaks, end=end[3], counts=counts,
                    gc=len(pauses), pause=sum((b - a) * 1000 for a, b in pauses),
                    blocks=end[5] - begin[5],
                    gc_samples=sum(any(a < stop and b > start for start, stop in pauses)
                                   for a, b, _, _ in samples),
                    overhead=percentile([s[3] for s in samples]))


async def diagnostic(patch, factory, engine, mode, paths, reference):
    enabled = mode in ("normal", "delayed", "overlap")
    rules = [spec(template=t) for t in DEMO_ROUTES if t != "/health"]
    settings = config(json.dumps(rules), "true" if enabled else "false",
                      telemetry_enabled=True, observation_capacity=8)
    patch.setattr(proxy, "settings", settings)
    patch.setattr(proxy, "SessionLocal", factory)
    patch.setattr(proxy, "create_writer_engine", lambda: engine)

    class Delayed(worker.ShieldWorker):
        async def _process(self, queued, candidate):
            await meter.delay()
            return await super()._process(queued, candidate)

    if mode in ("delayed", "overlap"):
        patch.setattr(proxy, "ShieldWorker", Delayed)
    async with endpoint(True) as client:
        meter = Meter()
        writer, shield = meter.writer, meter.shield
        assert writer.ready and bool(shield) == enabled
        for module, name, label in [
            (proxy, "_prepare", "prepare"), (worker, "sanitize", "sanitize"),
            (worker, "validate_candidate", "admit"), (sanitizer, "validate_candidate", "candidate"),
            (sanitizer, "validate_output", "output"),
        ]:
            meter.wrap(patch, module, name, label)
        transport = app.state.transport
        send = transport.handle_async_request
        sent, seen, times = {}, set(), []
        pending = asyncio.Queue()
        outstanding = []

        async def clock_only():
            while True:
                await pending.get()
                await meter.delay()
                pending.task_done()
                await asyncio.sleep(0)

        async def observe(request):
            uid = UUID(request.headers["x-correlation-id"])
            assert uid not in sent and request.method == "GET" and not request.content
            sent[uid] = request.url.raw_path
            if mode == "timer":
                pending.put_nowait(None)
            return await send(request)

        async def requests(plan):
            for path in plan:
                if shield:
                    outstanding.append(shield.counts["outstanding"])
                start = now()
                reply = await client.get("/proxy/7" + path)
                times.append(1000 * (now() - start))
                uid = UUID(reply.headers["x-correlation-id"])
                assert uid not in seen and sent[uid] == path.encode()
                seen.add(uid)
                assert reply.status_code == 200
                assert (reply.content, reply.headers["content-type"]) == reference[path]

        patch.setattr(transport, "handle_async_request", observe)
        clock = asyncio.create_task(clock_only()) if mode == "timer" else None
        phases = {}

        async def cycle(plan, warm=False):
            monitor = asyncio.create_task(meter.probe())
            start = meter.mark()
            try:
                await asyncio.gather(requests(plan))
                split = meter.mark()
                if not warm and mode == "overlap":
                    await asyncio.gather(requests(paths[:8]))
                if shield:
                    await asyncio.wait_for(shield.queue.join(), 10)
                    reconcile(shield)
                if clock:
                    await asyncio.wait_for(pending.join(), 10)
                end = meter.mark()
            finally:
                monitor.cancel()
                await asyncio.gather(monitor, return_exceptions=True)
            tail_probe = asyncio.create_task(meter.probe())
            try:
                await asyncio.wait_for(writer.queue.join(), 15)
                tail = meter.mark()
            finally:
                tail_probe.cancel()
                await asyncio.gather(tail_probe, return_exceptions=True)
            if warm:
                phases["warm"] = meter.phase(start, end)
            else:
                phases["forward"] = meter.phase(start, split)
                phases["drain"] = meter.phase(split, end)
                phases["combined"] = meter.phase(start, end)
                phases["tail"] = meter.phase(end, tail)
            await asyncio.sleep(0.05)
            gc.collect()

        gc.callbacks.append(meter.gc_event)
        try:
            probe = asyncio.create_task(meter.probe())
            before = meter.mark()
            await asyncio.sleep(0.5)
            after = meter.mark()
            probe.cancel()
            await asyncio.gather(probe, return_exceptions=True)
            phases["idle"] = meter.phase(before, after)
            await cycle(paths[:8], True)
            assert writer.counts["persisted"] == 8
            writer.counts.clear()
            if shield:
                assert shield.counts["success"] == 8
                shield.counts.clear()
            app.state.observations.counts.clear()
            for sample in (meter.timers, meter.stops, meter.samples, meter.memory,
                           meter.cost, times, outstanding):
                sample.clear()
            await cycle(paths[8:])
        finally:
            gc.callbacks.remove(meter.gc_event)
            if clock:
                clock.cancel()
                await asyncio.gather(clock, return_exceptions=True)

        n = 56 if mode == "overlap" else 48
        assert len(seen) == len(sent) == n + 8
        assert app.state.observations.counts["observed"] == n
        assert all(writer.counts[k] == n for k in ("attempted", "enqueued", "dequeued", "persisted"))
        if shield:
            assert shield.counts["success"] == shield.counts["attempted"] == n
        with factory() as db:
            saved = db.scalars(select(TelemetryMetric.correlation_id).where(
                TelemetryMetric.correlation_id.in_(seen))).all()
            assert len(saved) == len(set(saved)) == len(seen)
        both = phases["combined"]
        assert both["n"] == phases["forward"]["n"] + phases["drain"]["n"]
        timers = [1000 * (b - a) - 20 for a, b in meter.timers]
        return dict(n=n, median=median(times[:48]), p95=percentile(times[:48]), worst=max(times),
                    peak=max(meter.memory), lag95=both["lag"][1], cpu=both["cpu"],
                    project95=percentile(meter.cost["prepare"]) if enabled else 0,
                    sanitize95=percentile(meter.cost["sanitize"]), settled=[], writer=dict(writer.counts),
                    phases=phases, costs={k: percentile(v) for k, v in meter.cost.items()},
                    wake=distribution(timers), backlog=sum(x > 0 for x in outstanding[48:]),
                    extra=distribution(times[48:]), depth=shield.counts["peak_depth"] if shield else 0)

def test_scheduling(registry, writer_engine, monkeypatch):
    async def run():
        loop = asyncio.get_running_loop()
        emit("CLOCK", loop=type(loop).__name__, resolution=loop._clock_resolution,
             monotonic=str(get_clock_info("monotonic")), cpu=str(get_clock_info("process_time")))
        plan = runpy.run_path(str(Path(DEMO) / "scripts/traffic.py"))["build_plan"](17, 56, read_only=True)
        assert len(plan) == 56 and all(m == "GET" for m, _ in plan)
        paths = [path for _, path in plan]
        reference = {}
        async with httpx.AsyncClient(trust_env=False) as client:
            for path in sorted(set(paths)):
                reply = await client.get(ORIGIN + path)
                assert reply.status_code == 200
                reference[path] = reply.content, reply.headers["content-type"]

        for trial in range(1, 6):
            results = {}
            groups = [["base", "original"], ["off", "delayed"], ["timer", "normal"], ["overlap"]]
            offset = (trial - 1) % len(groups)
            for group in groups[offset:] + groups[:offset]:
                for mode in group if trial % 2 else reversed(group):
                    with monkeypatch.context() as patch:
                        if mode in ("base", "original"):
                            row = await arm(patch, registry, writer_engine,
                                            "delayed" if mode == "original" else "off",
                                            mode == "original", paths, reference)
                            assert row["writer"]["persisted"] == 48
                        else:
                            row = await diagnostic(patch, registry, writer_engine, mode, paths, reference)
                    results[mode] = row
                    emit("ROW", trial=trial, mode=mode, **row)
            for off, on in [("base", "original"), ("off", "delayed"), ("off", "normal"),
                            ("off", "timer"), ("base", "off"), ("original", "delayed")]:
                emit("DELTA", trial=trial, pair=[off, on], hits=breaches(results[off], results[on]))

    asyncio.run(run())



async def matched_idle():
    """Give the original arm the same idle probe interval without wrapping its hot path."""
    async def probe():
        while True:
            await asyncio.sleep(0.005)
            working_set_mib()

    task = asyncio.create_task(probe())
    try:
        await asyncio.sleep(0.5)
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


def test_instrumentation(registry, writer_engine, monkeypatch):
    async def run():
        plan = runpy.run_path(str(Path(DEMO) / "scripts/traffic.py"))["build_plan"](17, 56, read_only=True)
        assert len(plan) == 56 and all(m == "GET" for m, _ in plan)
        paths = [path for _, path in plan]
        reference = {}
        async with httpx.AsyncClient(trust_env=False) as client:
            for path in sorted(set(paths)):
                reply = await client.get(ORIGIN + path)
                assert reply.status_code == 200
                reference[path] = reply.content, reply.headers["content-type"]

        for trial in range(1, 6):
            for enabled in ([False, True] if trial % 2 else [True, False]):
                rows = {}
                mode = "delayed" if enabled else "off"
                for detail in ([False, True] if (trial + enabled) % 2 else [True, False]):
                    with monkeypatch.context() as patch:
                        if detail:
                            row = await diagnostic(patch, registry, writer_engine, mode, paths, reference)
                        else:
                            await matched_idle()
                            row = await arm(patch, registry, writer_engine, mode, enabled, paths, reference)
                        assert row["writer"]["persisted"] == 48
                        rows[detail] = row
                        emit("CHECK", trial=trial, mode=mode, detail=detail, **row)
                emit("EFFECT", trial=trial, mode=mode, hits=breaches(rows[False], rows[True]))

    asyncio.run(run())
