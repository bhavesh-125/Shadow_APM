"""Task 4.9B timing variant. Keep the reference arm untouched for paired checks.

PYTEST_DONT_REWRITE
"""
import asyncio
from array import array
from collections import Counter
from dataclasses import asdict
import gc
import json
import random
from statistics import median
from time import perf_counter, process_time
from uuid import UUID

import httpx
from sqlalchemy import select

from backend.app.main import app
from backend.app.models import TelemetryMetric
from backend.app.proxy.profiles import DEMO_ROUTES
from backend.app.routers import proxy
from backend.app.shield import worker
from backend.app.shield.contracts import Candidate, Sanitized, Marker, Object, fits
from backend.tests.shield_evaluation import emit, endpoint, workload
from backend.tests.shield_gate import boundary, fixture, percentile, size
from backend.tests.test_shield_json import metadata
from backend.tests.test_shield_policy import config, spec
from backend.tests.test_shield_worker import reconcile
from backend.tests.test_stage3_evaluation import working_set_mib


def summary(values, seconds):
    result = dict(n=len(values), ms=seconds * 1000)
    if values:
        result.update(median=median(values), p95=percentile(values),
                      p99=percentile(values, 99), maximum=max(values))
    return result


class Recorder:
    """Single event-loop writer. No partial results on probe errors or overflow."""

    def __init__(self, capacity=8192):
        self.starts = array("d", [0]) * capacity
        self.wakes = array("d", [0]) * capacity
        self.memory = array("d", [0]) * capacity
        self.count = 0
        self.cycles = []

    async def probe(self):
        while True:
            start = perf_counter()
            await asyncio.sleep(0.005)
            wake = perf_counter()
            i = self.count
            if i >= len(self.starts):
                raise OverflowError("incomplete scheduling measurement")
            self.starts[i] = start
            self.wakes[i] = wake
            self.memory[i] = working_set_mib()
            self.count = i + 1

    def finish(self, split, elapsed, duration):
        if not 0 <= split <= self.count or not 0 <= elapsed <= duration:
            raise ValueError("invalid phase boundary")
        self.cycles.append((split, self.count, elapsed, duration))

    def aggregate(self, warmup):
        # Called only after the final settled memory measurement. One split per
        # cycle, no restart at the last response and no percentile averaging.
        forward, drain, combined = [], [], []
        elapsed = duration = 0.0
        first = 0
        warm = None
        for index, (split, end, seconds, wall) in enumerate(self.cycles):
            if not first <= split <= end:
                raise ValueError("overlapping phase ranges")
            values = [(self.wakes[i] - self.starts[i]) * 1000 - 5 for i in range(first, end)]
            if warmup and index == 0:
                warm = summary(values, wall)
            else:
                forward.extend(values[:split - first])
                drain.extend(values[split - first:])
                combined.extend(values)
                elapsed += seconds
                duration += wall
            first = end
        if first != self.count or not combined:
            raise ValueError("missing scheduling samples")
        offset = self.cycles[0][1] if warmup else 0
        phases = dict(warm=warm, forward=summary(forward, elapsed),
                      drain=summary(drain, duration - elapsed), combined=summary(combined, duration))
        return phases, max(self.memory[offset:first])


async def arm(patch, factory, engine, mode, enabled, paths=None, reference=None):
    live = paths is not None
    privacy = mode == "privacy"
    rules = [spec(template=t) for t in DEMO_ROUTES if t != "/health"] if live else workload(mode)
    settings = config(json.dumps(rules), "true" if enabled else "false",
                      telemetry_enabled=True, observation_capacity=8 if live else 100)
    patch.setattr(proxy, "settings", settings)
    patch.setattr(proxy, "SessionLocal", factory)
    patch.setattr(proxy, "create_writer_engine", lambda: engine)
    timings, projection, sanitization = [], [], []
    recorder = Recorder()
    sent, seen, retained = set(), set(), []
    release = asyncio.Event()
    sanitize, prepare = worker.sanitize, proxy._prepare
    active, raw = fixture(mode)
    artificial = [boundary(kind, metadata(active)) for kind in (Candidate, Sanitized)]
    sizes = []
    failures = []
    truth, outputs, markers = {}, {}, set()
    rng = random.Random(49)
    payloads = []
    if privacy:
        for index in range(200):
            data = dict(id=rng.randrange(10**13, 10**14), token=str(rng.getrandbits(128)),
                        status=rng.choice(["open", "closed"]))
            markers.update([str(data["id"]), data["token"]])
            if index % 4 == 0:
                data[rng.choice(["secret", "credential", "extra", "user_id"])] = str(rng.getrandbits(128))
                markers.add(list(data.values())[-1])
            body = json.dumps(data).encode()
            truth[body] = data["status"] if len(data) == 3 else None
            payloads.append(body)
        rng.shuffle(payloads)

    class Controlled(worker.ShieldWorker):
        async def _process(self, queued, candidate):
            if mode == "saturated":
                await release.wait()
            if mode == "delayed":
                await asyncio.sleep(0.02)
            return await super()._process(queued, candidate)

    if mode in ("saturated", "delayed"):
        patch.setattr(proxy, "ShieldWorker", Controlled)

    def timed_prepare(*args):
        start = perf_counter()
        result = prepare(*args)
        if enabled:
            if mode == "boundary":
                assert all(fits(x) for x in artificial)
            projection.append(1000 * (perf_counter() - start))
            if result and not sizes:
                sizes.append(size(result[1]))
        return result

    def timed(policy, candidate):
        start = perf_counter()
        try:
            if mode == "failure":
                raise ValueError("controlled")
            result = sanitize(policy, candidate)
        finally:
            sanitization.append(1000 * (perf_counter() - start))
        if type(result) is not Sanitized:
            failures.append(True)
        elif privacy:
            text = str((asdict(candidate), asdict(result)))
            if any(m in text for m in markers) or candidate.metadata.correlation in outputs:
                failures.append(True)
            outputs[candidate.metadata.correlation] = candidate.body, result.body
        return result

    patch.setattr(proxy, "_prepare", timed_prepare)
    patch.setattr(worker, "sanitize", timed)
    async with endpoint(live) as client:
        state = app.state
        shield, writer = state.shield, state.worker
        assert bool(shield) == enabled and writer.ready
        transport = state.transport.handle_async_request
        outbound = {}

        async def observe(request):
            uid = UUID(request.headers["x-correlation-id"])
            assert uid not in sent
            sent.add(uid)
            if live:
                assert request.method == "GET" and not request.content
                outbound[uid] = request.url.raw_path
                return await transport(request)
            assert request.method == "POST" and request.url.path == "/bookings"
            assert request.content in truth if privacy else request.content == raw
            if privacy:
                outbound[uid] = request.content
            await asyncio.sleep(0.008)
            return httpx.Response(200, headers={"etag": "fixture"}, stream=httpx.ByteStream(b"ok"))

        patch.setattr(state.transport, "handle_async_request", observe)

        async def run(indices):
            for i in indices:
                start = perf_counter()
                if live:
                    path = paths[i]
                    response = await client.get("/proxy/7" + path)
                else:
                    body = payloads[i] if privacy else raw
                    response = await client.post("/proxy/7/bookings", content=body,
                                                 headers={"content-type": "application/json"})
                timings.append((perf_counter() - start) * 1000)
                assert response.status_code == 200 and not failures
                uid = UUID(response.headers["x-correlation-id"])
                assert uid in sent and uid not in seen
                seen.add(uid)
                if live:
                    assert outbound[uid] == path.encode()
                    assert (response.content, response.headers["content-type"]) == reference[path]
                else:
                    assert response.content == b"ok" and response.headers["etag"] == "fixture"
                    if privacy:
                        assert outbound[uid] == body

        async def cycle(start, n):
            width = 1 if live or privacy else 4
            release.clear()
            monitor = asyncio.create_task(recorder.probe())
            begin, cpu = perf_counter(), process_time()
            try:
                await asyncio.gather(*(run(range(start + i, start + n, width)) for i in range(width)))
                elapsed = perf_counter() - begin
                split = recorder.count
                release.set()
                if shield:
                    await asyncio.wait_for(shield.queue.join(), 10)
                    reconcile(shield)
                consumed, duration = process_time() - cpu, perf_counter() - begin
            finally:
                monitor.cancel()
                await asyncio.gather(monitor, return_exceptions=True)
                release.set()
            if not monitor.cancelled():
                monitor.result()
            recorder.finish(split, elapsed, duration)
            await asyncio.wait_for(writer.queue.join(), 15)
            assert not failures
            await asyncio.sleep(0.05)
            gc.collect()
            return elapsed, consumed, duration

        if not privacy:
            if not (live and mode == "saturated" and enabled):
                await cycle(0, 8 if live else 20)
            for sample in (timings, projection, sanitization):
                sample.clear()
            # Saturate the live queue with independent eligible warm-up traffic.
            # A measured 48-request run cannot fill a 50-slot queue by itself.
            if live and mode == "saturated" and enabled:
                release.clear()
                await run(range(8))
                await writer.queue.join()
                assert shield.counts["outstanding"] == 8
                timings.clear()
                projection.clear()
            writer.counts.clear()
            if shield and not shield.active:
                shield.counts.clear()
            state.observations.counts.clear()
            sent.clear()
            seen.clear()
        initial = working_set_mib()
        elapsed = cpu = duration = 0
        for _ in range(1 if live or privacy else 5):
            seconds, used, wall = await cycle(8 if live else 0, 48 if live else 200)
            elapsed += seconds
            cpu += used
            duration += wall
            retained.append(working_set_mib())
        n = len(timings)
        assert n == len(sent) == len(seen) == state.observations.counts["observed"]
        w = writer.counts
        assert w["attempted"] == n == w["enqueued"] + w["dropped_full"]
        assert w["enqueued"] == w["dequeued"] == w["persisted"]
        with factory() as db:
            saved = db.scalars(select(TelemetryMetric.correlation_id).where(
                TelemetryMetric.correlation_id.in_(seen))).all()
            assert len(set(saved)) == len(saved) == w["persisted"]
        counts = shield.counts if shield else Counter()
        if shield:
            assert counts["attempted"] + counts["unsafe_input"] == n + (
                8 if live and mode == "saturated" else 0)
            assert counts["accepted"] == sum(counts[k] for k in ("success", "stale", "sanitizer_failure"))
            if mode == "saturated":
                assert counts["full"] > 0
            if mode == "failure":
                assert counts["sanitizer_failure"] == n
            if mode in ("normal", "largest", "boundary"):
                assert counts["success"] == n
        if privacy:
            assert len(outputs) == counts["success"] == 150 and counts["unsafe_input"] == 50
            for uid, body in outbound.items():
                value = truth[body]
                if value is None:
                    assert uid not in outputs
                else:
                    assert outputs[uid] == (Object((("id", Marker.REPLACE), ("status", value))),
                                            Object((("id", 1), ("status", value))))
            emit("PRIVACY", markers=len(markers), valid=len(outputs), rejected=50)
        phases, peak = recorder.aggregate(not privacy and not (live and mode == "saturated" and enabled))
        combined = phases["combined"]
        return dict(n=n, sends=len(sent), median=median(timings), p95=percentile(timings),
                    worst=max(timings), rps=n / elapsed, cpu=100 * cpu / duration,
                    cpu_ms=cpu * 1000, lag95=combined["p95"], lag99=combined["p99"],
                    lagMax=combined["maximum"], phases=phases, project95=percentile(projection), sanitize95=percentile(sanitization),
                    peak=peak, initial=initial, settled=retained, growth=retained[-1] - initial,
                    bytes=sizes, writer=dict(w), shield=dict(counts))
