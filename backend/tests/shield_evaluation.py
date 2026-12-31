"""Opt-in Task 4.9 integrated trials. Emit only aggregate measurements.

PYTEST_DONT_REWRITE
"""
import asyncio
from collections import Counter
from contextlib import asynccontextmanager
from dataclasses import asdict
import gc
import json
import os
from pathlib import Path
import random
from statistics import median
import subprocess
from time import perf_counter, process_time
from uuid import UUID

import httpx
from sqlalchemy import select
import uvicorn

from backend.app.main import app
from backend.app.models import TelemetryMetric
from backend.app.proxy.profiles import DEMO_ROUTES
from backend.app.routers import proxy
from backend.app.shield import worker
from backend.app.shield.contracts import Candidate, Sanitized, Marker, Object, LIMIT, fits
from backend.tests.shield_gate import boundary, fixture, percentile, size
from backend.tests.test_observation_worker import registry
from backend.tests.test_proxy_live import DEMO, ORIGIN
from backend.tests.test_shield_json import INTEGER, REMOVE, metadata
from backend.tests.test_shield_policy import booking, config, spec
from backend.tests.test_shield_worker import reconcile
from backend.tests.test_stage3_evaluation import working_set_mib


def emit(label, **values):
    print(label, json.dumps(values), flush=True)


def workload(mode):
    if mode == "largest":
        fields = {}
        for group, count in zip("abcd", (32, 32, 32, 27)):
            fields[group] = {"object": {
                f"contact_{i:02d}".ljust(64, "x"): {"replace": "email"} for i in range(count)
            }}
    elif mode == "privacy":
        fields = {"id": INTEGER, "token": REMOVE, "status": {"allow": ["open", "closed"]}}
    else:
        fields = {"id": INTEGER}
    return [booking(fields)]


@asynccontextmanager
async def endpoint(live):
    if not live:
        async with proxy.lifespan(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                         base_url="http://local") as client:
                yield client
        return
    server = uvicorn.Server(uvicorn.Config(
        app, host="127.0.0.1", port=0, log_config=None, proxy_headers=False, access_log=False
    ))
    task = asyncio.create_task(server.serve())
    try:
        async with asyncio.timeout(15):
            while not server.started:
                assert not task.done()
                await asyncio.sleep(0.05)
        port = server.servers[0].sockets[0].getsockname()[1]
        async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}", trust_env=False) as client:
            yield client
    finally:
        server.should_exit = True
        await task


async def arm(patch, factory, engine, mode, enabled, paths=None, reference=None):
    live = paths is not None
    privacy = mode == "privacy"
    rules = [spec(template=t) for t in DEMO_ROUTES if t != "/health"] if live else workload(mode)
    settings = config(json.dumps(rules), "true" if enabled else "false",
                      telemetry_enabled=True, observation_capacity=8 if live else 100)
    patch.setattr(proxy, "settings", settings)
    patch.setattr(proxy, "SessionLocal", factory)
    patch.setattr(proxy, "create_writer_engine", lambda: engine)
    timings, lag, projection, sanitization, memory = [], [], [], [], []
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

        async def probe():
            while True:
                start = perf_counter()
                await asyncio.sleep(0.005)
                lag.append((perf_counter() - start) * 1000 - 5)
                memory.append(working_set_mib())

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
            monitor = asyncio.create_task(probe())
            begin, cpu = perf_counter(), process_time()
            try:
                await asyncio.gather(*(run(range(start + i, start + n, width)) for i in range(width)))
                elapsed = perf_counter() - begin
                release.set()
                if shield:
                    await asyncio.wait_for(shield.queue.join(), 10)
                    reconcile(shield)
                consumed, duration = process_time() - cpu, perf_counter() - begin
            finally:
                monitor.cancel()
                await asyncio.gather(monitor, return_exceptions=True)
                release.set()
            await asyncio.wait_for(writer.queue.join(), 15)
            assert not failures
            await asyncio.sleep(0.05)
            gc.collect()
            return elapsed, consumed, duration

        if not privacy:
            if not (live and mode == "saturated" and enabled):
                await cycle(0, 8 if live else 20)
            for sample in (timings, lag, projection, sanitization, memory):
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
        return dict(n=n, sends=len(sent), median=median(timings), p95=percentile(timings),
                    worst=max(timings), rps=n / elapsed, cpu=100 * cpu / duration,
                    cpu_ms=cpu * 1000, lag95=percentile(lag), lag99=percentile(lag, 99),
                    lagMax=max(lag), project95=percentile(projection), sanitize95=percentile(sanitization),
                    peak=max(memory), initial=initial, settled=retained, growth=retained[-1] - initial,
                    bytes=sizes, writer=dict(w), shield=dict(counts))

def breaches(off, on):
    def delta(k):
        return on[k] - off[k]

    def latency(k, absolute, fraction):
        return delta(k) >= absolute and delta(k) >= fraction * off[k]

    metrics = dict(lag=delta("lag95") >= 2, projection=on["project95"] > 2,
                   sanitizer=on["sanitize95"] > 2, median=latency("median", 1, .1),
                   p95=latency("p95", 2, .15), cpu=delta("cpu") >= 15,
                   peak=delta("peak") >= 32, retained=len(on["settled"]) == 5 and on["growth"] > 5,
                   loss=(on["writer"].get("dropped_full", 0) -
                         off["writer"].get("dropped_full", 0)) * 100 > on["n"])
    return [k for k, exceeded in metrics.items() if exceeded]


def test_integrated(registry, writer_engine, monkeypatch):
    async def measure(mode, enabled, **kwargs):
        with monkeypatch.context() as patch:
            row = await arm(patch, registry, writer_engine, mode, enabled, **kwargs)
        emit("ARM", trial=number, mode=mode, enabled=enabled, live=bool(kwargs), **row)
        if kwargs and mode in ("off", "normal") or mode == "privacy":
            assert not row["writer"].get("dropped_full")
        return row

    async def run():
        nonlocal number
        if selected == "privacy":
            await measure("privacy", True)
            return
        modes = ["off", "normal", "delayed", "saturated", "failure"]
        totals = {m: Counter() for m in modes + ["largest", "boundary"]}
        if selected == "get":
            demo = Path(DEMO)
            plan = json.loads(subprocess.check_output([
                demo / ".venv/Scripts/python.exe", "-B", "-c",
                "import json; from scripts.traffic import build_plan; "
                "print(json.dumps(build_plan(17,56,read_only=True)))",
            ], cwd=demo))
            assert len(plan) == 56 and all(method == "GET" for method, _ in plan)
            paths = [path for _, path in plan]
            reference = {}
            async with httpx.AsyncClient(trust_env=False) as client:
                for path in sorted(set(paths)):
                    response = await client.get(ORIGIN + path)
                    assert response.status_code == 200
                    reference[path] = response.content, response.headers["content-type"]
        for number in range(1, 6):
            if selected == "get":
                rows = {}
                offset = number - 1
                for mode in modes[offset:] + modes[:offset]:
                    rows[mode] = await measure(mode, mode != "off", paths=paths, reference=reference)
                pairs = [(m, rows["off"], rows[m]) for m in modes[1:]]
            else:
                pairs = []
                for mode in ("normal", "largest", "boundary", "saturated", "delayed", "failure"):
                    rows = {}
                    for enabled in ([False, True] if number % 2 else [True, False]):
                        rows[enabled] = await measure(mode, enabled)
                    pairs.append((mode, rows[False], rows[True]))
            for mode, off, on in pairs:
                hits = breaches(off, on)
                totals[mode].update(hits)
                emit("GATE", mode=mode, trial=number, hits=hits, totals=dict(totals[mode]))
            assert all(max(t.values(), default=0) < 3 for t in totals.values())

    number = 0
    selected = os.environ["SHIELD_TRIAL"]
    assert selected in ("privacy", "get", "stress")
    asyncio.run(run())
