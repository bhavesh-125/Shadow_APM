# Task 4.6 optimization and re-evaluation

The owner authorized only Task 4.6 optimization and a full repeat of the [original matrix](batch-2.md). The [approved thresholds](../../STAGE_4_SHIELD_PII_DESIGN.md) apply unchanged. The proxy remains disconnected pending review.

## Changes and privacy checks

The first run projected a candidate and independently validated it at projection, admission and consumption. Each validation walked the complete tree and serialized the entire envelope. The largest case repeated that work over 123 replacements. Bursts repeated admission and consumption even for identical safe shapes. The artificial size case incurred two additional large JSON serializations per request.

Policy compilation now prepares exact key sets, filtered field lists and flat tuples of immutable policy constants. Input still requires exact schema membership, type and structural checks. Declared schema names have already passed byte limits and normalized collision checks. Caller keys cannot supply output names. Each request gets fresh object wrappers. A tuple from the compiled rule proves its own immutable contents by identity. Reconstructed tuples take the full typed validation path. The policy holds no caller values or per-request lookup table.

Fixed POST shapes have separate compact UTF-8 candidate and output sizes computed from the policy. The gate checks the actual schema, UUID type/version, binding, media and empty query before using those sizes. Arrays, enumerations and variable shapes use measured sizes. Byte counting includes delimiters, multibyte text, escaping and marker representation. Tests compare the independent limits against JSON encoding at the exact size and one byte below, exercise reconstructed corruption and cover escaped characters. No queue capacity, Stage 3 writer, thread model or approved threshold changed.

## Local cost investigation

Minimum microseconds per call across three repeats of 300 on synthetic fixtures. This isolates code paths and excludes PostgreSQL. The full paired trials decide the gate.

| Operation | Original | Optimized |
|---|---:|---:|
| Largest projection | 552.6 | 143.5 |
| Largest candidate validation | 224.0 | 5.5 |
| Largest sanitization | 501.5 | 15.8 |
| Normal candidate validation | 19.6 | 1.9 |
| Artificial 64 KiB candidate size check, normal metadata | 220.3 | 66.0 |
| Generic size check called directly on the largest object | 121.4 | 401.0 |

The last row is a trade-off. The fixed policy gate uses its compiled size. Many small dynamic fields can still be expensive through the generic counting path. The matrix does not characterize every dynamic policy. Timings are development observations.

## Verification commands

PowerShell from D:\ShadowAPM. The microbenchmark ran before the changes, after fixed-shape compilation and after the size optimization. The retained test instance was initially stopped (status helper exit 1, pg_ctl 3). Start and identity checks succeeded for shadowapm_stage3_test, loopback port 64213, expected role, directory and binding.

```powershell
@'
from timeit import repeat
from backend.tests.shield_gate import *
from backend.app.shield.contracts import validate_candidate
for mode in ("normal", "largest", "boundary"):
    active, raw = fixture(mode)
    meta = metadata(active)
    c = project(active, meta, raw)
    artificial = boundary(Candidate, meta)
    cases = ["project(active,meta,raw)", "validate_candidate(active,c)", "sanitize(active,c)", "fits(c)", "fits(artificial)"]
    print(mode, [round(min(repeat(s, globals=globals(), number=300, repeat=3))*1e6/300,1) for s in cases])
'@ | .venv\Scripts\python.exe -B -
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py status
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py start
.venv\Scripts\python.exe -B -c "from backend.tests import stage3_cluster as c
with c.psycopg.connect(dbname=c.NAME, **c.connection_options()) as db:
    c.verify(db)
    print(c.NAME, c.connection_options()['port'])"
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short -k shield
git diff --check
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
$env:SHADOWAPM_EVALUATE = '1'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short
$env:SHADOWAPM_TEST_PG = 'stage3'
.venv\Scripts\python.exe -B -m pytest -q -s -p no:cacheprovider --tb=short backend/tests/shield_gate.py
```

Focused tests passed 128 with 239 deselections and one TestClient deprecation warning in 6.31 s. Full regression passed 367 with the existing TestClient and HTTP 422 deprecations in 72.50 s. Neither had failures or skips. No marker leakage was observed in the tested offline sinks. Existing deadline and disconnect regressions ran separately from the successful forwarding workload. No live proxy or exporter claims.

## Matched workload

Same six modes, four concurrent clients, 8 ms mock transport, actual Stage 3 forwarder and isolated PostgreSQL telemetry. Per arm, 20 warm-ups precede five cycles of 200 calls. Each pair alternates order from the previous one. Client timing includes preparation, SHIELD work when enabled and forwarding. CPU measures process time as a percentage of one core through SHIELD drain. It includes writer activity during that window. Telemetry drain, 50 ms settling and garbage collection precede retained memory sampling and weak-reference checks. Peaks are sampled. Lag measures excess delay of a 5 ms periodic sleep. See the original matrix for the exact burst, pause and synthetic boundary definitions.

The only harness changes record the writer's existing peak depth, cumulative wait and persistence time, resetting its peak after warm-up. These are process-level observations. The original matrix has no comparable writer timing breakdown. A change in delivery alone cannot establish causality.

## Decision

**The repeated development matrix passed.** The harness completed in 205.18 s with one pass, one TestClient warning, zero failures and zero skips. The CPU threshold occurred once each in saturation and paused conditions. No workload reached three of five for any criterion. The original failure remains recorded. All 60,000 measured calls succeeded with matching total sends and observation counts including warm-ups. The worst enabled client duration was 30.632 ms. The largest enabled lag p95, p99 and maximum were 4.946, 13.062 and 20.250 ms. There was no observed material forwarding stall. The threshold uses paired p95 increase. Maximum enabled growth was 0.21 MiB with no live candidate references at cycle checks.

| Condition | Original median CPU delta, points | Repeat | Original CPU triggers | Repeat |
|---|---:|---:|---:|---:|
| Largest valid | 24.29 | 0.66 | 5/5 | 0/5 |
| Artificial boundary | 18.56 | 6.72 | 4/5 | 0/5 |
| Saturated | 18.83 | 6.96 | 3/5 | 1/5 |

For the largest valid condition the median across five projection p95 measurements fell from 1.104 to 0.355 ms, submission from 0.314 to 0.029 ms and sanitization from 0.672 to 0.037 ms. Reduced synchronous work is consistent with less contention with the writer. The experiment cannot attribute the original losses to one cause. CPU and database scheduling vary across runs.

All 30,000 observations per arm persisted. Largest-valid enabled delivery improved from 3,958 to 5,000 of 5,000. Queue pressure remains measurable. Largest-valid peak depth reached 69 of 100 and median trial mean wait rose from 19.93 ms disabled to 53.46 ms enabled. Artificial boundary peaked at 80 with median trial mean wait of 102.06 ms enabled. These counters describe writer backlog, separate from SHIELD's intentional drop-new behavior.

SHIELD recorded 42,750 attempts, 38,072 accepted, 953 saturation drops and 3,725 paused drops. Accepted items reconciled to 33,072 successes and 5,000 injected failures with zero outstanding. No changes to admission capacity or telemetry persistence. These results are specific to the controlled development conditions.

## Additional deadline and disconnect checks

After stopping the fixture, an offline mock transport check exercised the existing send/disconnect race alongside continuous largest-valid projection and consumption. Five 80 ms deadline cases completed in 81.37, 81.05, 81.06, 80.97 and 81.36 ms. Five disconnects signalled after 25 ms completed in 26.95, 26.91, 26.50, 26.67 and 26.54 ms. Each case dispatched once, closed the operation and flagged an uncertain POST. All assertions passed with one TestClient import warning. No proxy hook was needed. The read-only revision query returned shadowapm and c728c4191c0a.

```powershell
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py stop
@'
from types import SimpleNamespace
from backend.tests.shield_gate import *
from backend.app.routers.proxy import _send, ClientDisconnect, PolicyError

async def check(disconnect):
    active, raw = fixture("largest")
    service = worker.ShieldWorker(Configuration("enabled", (active,)))
    started = asyncio.Event()
    closed = asyncio.Event()
    sends = 0

    async def send(request):
        nonlocal sends
        sends += 1
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            closed.set()

    async def receive():
        await started.wait()
        if not disconnect:
            await asyncio.Event().wait()
        await asyncio.sleep(0.025)
        return {"type": "http.disconnect"}

    async def pressure():
        while not closed.is_set():
            service.submit(project(active, metadata(active), raw))
            await asyncio.sleep(0)

    state = SimpleNamespace(transport=httpx.MockTransport(send), upstream_deadline=0.08)
    request = SimpleNamespace(app=SimpleNamespace(state=state), receive=receive)
    target = ValidatedRequest(7, "/bookings", "/bookings", {}, "POST", raw)
    attempt = Attempt(Observations(), target, uuid4())
    outbound = httpx.Request("POST", "http://127.0.0.1:9001/bookings", content=raw)
    task = asyncio.create_task(pressure())
    start = perf_counter()
    try:
        await _send(request, outbound, attempt)
        raise AssertionError()
    except ClientDisconnect:
        assert disconnect and attempt.observations.latest.error_type == "cancelled"
    except PolicyError as error:
        assert not disconnect and error.status == 504
        assert attempt.observations.latest.error_type == "overall_timeout"
    finally:
        elapsed = perf_counter() - start
        await task
        await service.queue.join()
        await service.stop()
    assert closed.is_set() and sends == 1 and attempt.write_uncertain
    assert service.counts["success"] > 0 and elapsed < 1
    reconcile(service)
    return round(1000 * elapsed, 2)

async def main():
    for mode in (False, True):
        print("disconnect" if mode else "deadline", [await check(mode) for _ in range(5)])

asyncio.run(main())
'@ | .venv\Scripts\python.exe -B -
.venv\Scripts\python.exe -B -c "from backend.app.database import SessionLocal
from sqlalchemy import text
with SessionLocal() as session:
    session.execute(text('SET TRANSACTION READ ONLY'))
    print(session.execute(text('SELECT current_database(), version_num FROM alembic_version')).one())"
git diff --check
git diff --cached --stat
git status --short --branch --untracked-files=all
```

The isolated server stopped successfully. Review pending before Task 4.7. The following tables use rounded values for presentation and unrounded data for decisions.

## Review triggers reached out of five

| Load | Lag | Projection | Sanitization | Median | p95 | CPU | Peak | Retained | CPU delta range (points) | Telemetry drops off / on |
|---|---|---|---|---|---|---|---|---|---|---|
| normal | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | -3.42 to 13.85 | 0 / 0 |
| largest | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | -4.07 to 12.30 | 0 / 0 |
| boundary | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2.20 to 14.32 | 0 / 0 |
| saturated | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 1.10 to 19.00 | 0 / 0 |
| paused | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.76 to 16.35 | 0 / 0 |
| failure | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | -1.77 to 8.55 | 0 / 0 |

## Client latency in ms and throughput

| Pair | Median off | On | Δ ms | Δ % | p95 off | On | Δ ms | Δ % | Worst off | On | Req/s off | On |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| normal 1 | 9.362 | 9.34 | -0.022 | -0.231 | 15.921 | 13.314 | -2.607 | -16.373 | 23.892 | 22.255 | 387.831 | 407.083 |
| normal 2 | 9.331 | 9.422 | 0.091 | 0.97 | 15.867 | 12.662 | -3.205 | -20.201 | 18.797 | 24.55 | 401.828 | 404.754 |
| normal 3 | 9.565 | 9.44 | -0.125 | -1.302 | 11.587 | 11.001 | -0.586 | -5.06 | 25.049 | 22.565 | 407.151 | 413.346 |
| normal 4 | 9.733 | 9.432 | -0.301 | -3.095 | 11.654 | 11.01 | -0.645 | -5.532 | 24.889 | 20.964 | 398.896 | 410.846 |
| normal 5 | 9.081 | 9.185 | 0.104 | 1.147 | 10.805 | 10.537 | -0.268 | -2.478 | 21.058 | 21.43 | 424.294 | 421.016 |
| largest 1 | 9.122 | 9.491 | 0.369 | 4.046 | 10.834 | 11.013 | 0.179 | 1.649 | 20.674 | 14.825 | 419.551 | 412.475 |
| largest 2 | 8.962 | 9.726 | 0.764 | 8.528 | 10.29 | 11.51 | 1.22 | 11.858 | 20.999 | 13.284 | 429.731 | 402.253 |
| largest 3 | 9.291 | 9.541 | 0.25 | 2.691 | 10.942 | 10.997 | 0.056 | 0.508 | 25.134 | 23.45 | 415.474 | 408.238 |
| largest 4 | 9.467 | 9.715 | 0.248 | 2.621 | 11.306 | 11.092 | -0.213 | -1.887 | 18.796 | 19.645 | 411.02 | 403.084 |
| largest 5 | 9.433 | 9.813 | 0.38 | 4.032 | 11.342 | 11.66 | 0.317 | 2.798 | 18.073 | 19.959 | 413.15 | 397.091 |
| boundary 1 | 9.332 | 10.089 | 0.757 | 8.113 | 11.035 | 11.628 | 0.593 | 5.37 | 25.816 | 14.992 | 416.34 | 390.599 |
| boundary 2 | 9.598 | 9.749 | 0.151 | 1.574 | 11.15 | 11.47 | 0.32 | 2.871 | 13.906 | 15.878 | 410.854 | 399.637 |
| boundary 3 | 9.404 | 10.041 | 0.637 | 6.774 | 11.429 | 11.564 | 0.135 | 1.178 | 21.87 | 23.187 | 411.713 | 391.425 |
| boundary 4 | 9.598 | 9.899 | 0.301 | 3.133 | 12.436 | 11.669 | -0.768 | -6.172 | 22.676 | 24.392 | 400.3 | 390.508 |
| boundary 5 | 9.235 | 9.64 | 0.405 | 4.39 | 15.075 | 10.942 | -4.133 | -27.418 | 25.629 | 14.868 | 399.531 | 406.642 |
| saturated 1 | 9.257 | 9.33 | 0.073 | 0.791 | 15.909 | 12.413 | -3.497 | -21.979 | 23.87 | 22.938 | 397.925 | 409.556 |
| saturated 2 | 9.417 | 9.326 | -0.091 | -0.963 | 16.201 | 13.092 | -3.109 | -19.189 | 23.594 | 24.226 | 386.008 | 406.164 |
| saturated 3 | 9.197 | 9.404 | 0.207 | 2.245 | 17.165 | 10.697 | -6.468 | -37.684 | 22.838 | 20.305 | 386.278 | 412.385 |
| saturated 4 | 9.271 | 9.4 | 0.129 | 1.393 | 16.071 | 11.562 | -4.509 | -28.055 | 23.228 | 22.56 | 396.268 | 406.312 |
| saturated 5 | 9.235 | 9.349 | 0.114 | 1.234 | 14.402 | 11.336 | -3.066 | -21.288 | 22.569 | 25.348 | 400.14 | 408.45 |
| paused 1 | 9.271 | 9.364 | 0.093 | 1.006 | 15.536 | 16.156 | 0.62 | 3.993 | 24.232 | 24.024 | 392.172 | 393.078 |
| paused 2 | 9.319 | 9.447 | 0.128 | 1.377 | 17.282 | 14.919 | -2.363 | -13.675 | 25.579 | 25.64 | 381.375 | 400.084 |
| paused 3 | 9.258 | 9.573 | 0.314 | 3.393 | 14.806 | 14.54 | -0.266 | -1.797 | 22.669 | 22.853 | 401.936 | 396.056 |
| paused 4 | 9.372 | 9.359 | -0.013 | -0.139 | 16.226 | 15.786 | -0.439 | -2.707 | 24.744 | 24.656 | 387.971 | 402.46 |
| paused 5 | 9.277 | 9.307 | 0.029 | 0.314 | 14.545 | 15.588 | 1.043 | 7.171 | 24.93 | 22.718 | 395.967 | 403.952 |
| failure 1 | 9.193 | 9.304 | 0.111 | 1.204 | 16.02 | 13.943 | -2.077 | -12.964 | 23.318 | 30.632 | 399.397 | 400.891 |
| failure 2 | 9.224 | 9.353 | 0.129 | 1.4 | 16.38 | 10.951 | -5.429 | -33.144 | 26.129 | 26.096 | 380.94 | 411.98 |
| failure 3 | 9.295 | 9.333 | 0.038 | 0.408 | 17.338 | 10.971 | -6.367 | -36.722 | 29.896 | 23.011 | 386.192 | 411.817 |
| failure 4 | 9.28 | 9.291 | 0.012 | 0.126 | 15.146 | 10.663 | -4.483 | -29.597 | 23.821 | 22.189 | 398.187 | 416.577 |
| failure 5 | 9.222 | 9.45 | 0.228 | 2.468 | 15.686 | 15.407 | -0.279 | -1.776 | 24.687 | 23.445 | 396.474 | 397.029 |

## Scheduling lag and synchronous phase p95 in ms

| Pair | Lag p95 off | On | Lag p99 off | On | Max off | On | Projection | Submit | Sanitize |
|---|---|---|---|---|---|---|---|---|---|
| normal 1 | 5.198 | 2.626 | 11.48 | 11.259 | 14.75 | 12.671 | 0.092 | 0.025 | 0.022 |
| normal 2 | 3.136 | 2.702 | 7.354 | 8.65 | 12.27 | 15.416 | 0.092 | 0.025 | 0.019 |
| normal 3 | 2.607 | 2.483 | 6.048 | 5.533 | 12.563 | 14.677 | 0.081 | 0.022 | 0.017 |
| normal 4 | 3.087 | 2.462 | 8.184 | 13.062 | 18.229 | 15.033 | 0.077 | 0.021 | 0.016 |
| normal 5 | 2.219 | 2.11 | 10.676 | 9.156 | 15.075 | 15.357 | 0.07 | 0.018 | 0.016 |
| largest 1 | 2.721 | 2.354 | 10.979 | 3.884 | 14.289 | 9.124 | 0.315 | 0.029 | 0.037 |
| largest 2 | 2.015 | 2.667 | 11.53 | 4.86 | 15.083 | 7.233 | 0.406 | 0.037 | 0.044 |
| largest 3 | 2.412 | 2.355 | 11.933 | 2.768 | 13.434 | 15.846 | 0.304 | 0.024 | 0.036 |
| largest 4 | 3.018 | 2.39 | 6.141 | 5.575 | 12.645 | 13.165 | 0.355 | 0.026 | 0.037 |
| largest 5 | 2.939 | 2.729 | 3.723 | 5.548 | 12.05 | 13.697 | 0.432 | 0.037 | 0.042 |
| boundary 1 | 2.409 | 3.017 | 3.37 | 4.629 | 14.709 | 6.521 | 0.541 | 0.031 | 0.02 |
| boundary 2 | 2.904 | 2.492 | 4.067 | 5.054 | 5.581 | 10.217 | 0.645 | 0.031 | 0.019 |
| boundary 3 | 2.836 | 2.897 | 4.914 | 5.889 | 11.644 | 13.583 | 0.534 | 0.03 | 0.019 |
| boundary 4 | 3.168 | 2.822 | 11.387 | 4.576 | 12.675 | 14.43 | 0.573 | 0.035 | 0.021 |
| boundary 5 | 3.771 | 2.345 | 10.721 | 4.853 | 16.559 | 6.048 | 0.668 | 0.028 | 0.016 |
| saturated 1 | 4.439 | 2.178 | 11.83 | 10.187 | 14.861 | 13.797 | 0.091 | 0.014 | 0.012 |
| saturated 2 | 5.81 | 2.599 | 12.446 | 11.729 | 13.827 | 15.643 | 0.091 | 0.016 | 0.014 |
| saturated 3 | 6.478 | 2.269 | 12.988 | 8.028 | 14.556 | 13.929 | 0.09 | 0.014 | 0.011 |
| saturated 4 | 5.548 | 2.272 | 10.198 | 11.343 | 11.507 | 13.684 | 0.092 | 0.016 | 0.012 |
| saturated 5 | 3.654 | 2.315 | 10.654 | 9.477 | 13.581 | 17.151 | 0.091 | 0.016 | 0.012 |
| paused 1 | 4.687 | 4.946 | 11.11 | 11.928 | 15.44 | 14.234 | 0.091 | 0.02 | 0.017 |
| paused 2 | 6.316 | 2.865 | 13.414 | 11.532 | 15.861 | 13.374 | 0.092 | 0.02 | 0.009 |
| paused 3 | 3.728 | 3.282 | 8.754 | 10.101 | 16.972 | 14.491 | 0.091 | 0.02 | 0.016 |
| paused 4 | 4.909 | 2.678 | 13.574 | 11.442 | 14.861 | 15.034 | 0.091 | 0.02 | 0.008 |
| paused 5 | 3.695 | 2.887 | 14.12 | 10.288 | 16.584 | 12.718 | 0.091 | 0.02 | 0.008 |
| failure 1 | 4.484 | 3.474 | 11.704 | 7.776 | 14.071 | 20.25 | 0.091 | 0.025 | 0.002 |
| failure 2 | 5.582 | 2.253 | 12.249 | 10.99 | 16.753 | 17.922 | 0.091 | 0.025 | 0.002 |
| failure 3 | 6.088 | 2.207 | 14.747 | 6.728 | 20.872 | 13.67 | 0.092 | 0.025 | 0.002 |
| failure 4 | 4.467 | 2.157 | 11.196 | 3.873 | 12.445 | 14.203 | 0.092 | 0.026 | 0.002 |
| failure 5 | 5.317 | 3.686 | 11.173 | 11.95 | 13.974 | 15.032 | 0.092 | 0.025 | 0.002 |

## CPU percent and working set in MiB

| Pair | CPU off | On | Δ points | Peak off | On | Growth off | On | Settled off over five cycles | Settled on over five cycles |
|---|---|---|---|---|---|---|---|---|---|
| normal 1 | 61.204 | 75.053 | 13.849 | 101 | 101.35 | 0.19 | 0.21 | 100.92, 100.94, 100.95, 100.97, 101.01 | 101.2, 101.21, 101.23, 101.28, 101.35 |
| normal 2 | 74.086 | 74.623 | 0.537 | 100.7 | 101.41 | 0.01 | -0.72 | 100.69, 100.69, 100.69, 100.7, 100.7 | 101.41, 101.41, 100.68, 100.68, 100.69 |
| normal 3 | 72.523 | 69.104 | -3.419 | 100.7 | 100.7 | 0 | 0 | 100.7, 100.7, 100.7, 100.7, 100.7 | 100.7, 100.7, 100.7, 100.7, 100.7 |
| normal 4 | 74.169 | 73.821 | -0.348 | 100.7 | 100.7 | 0 | 0 | 100.7, 100.7, 100.7, 100.7, 100.7 | 100.7, 100.7, 100.7, 100.7, 100.7 |
| normal 5 | 70.936 | 69.728 | -1.208 | 100.71 | 100.71 | 0.01 | 0 | 100.7, 100.71, 100.71, 100.71, 100.71 | 100.71, 100.71, 100.71, 100.71, 100.71 |
| largest 1 | 72.765 | 85.07 | 12.305 | 100.82 | 100.94 | 0 | 0.12 | 100.82, 100.82, 100.82, 100.82, 100.82 | 100.89, 100.89, 100.9, 100.91, 100.94 |
| largest 2 | 67.816 | 77.933 | 10.116 | 101.06 | 101 | 0 | 0.05 | 101.06, 101.06, 101.06, 101.06, 101.06 | 100.95, 100.95, 100.95, 100.98, 101 |
| largest 3 | 72.058 | 72.715 | 0.656 | 101.12 | 101.13 | 0 | 0.01 | 101.12, 101.12, 101.12, 101.12, 101.12 | 101.12, 101.13, 101.13, 101.13, 101.13 |
| largest 4 | 80.277 | 76.205 | -4.072 | 101.07 | 101.13 | 0 | -0.06 | 101.07, 101.07, 101.07, 101.07, 101.07 | 101.13, 101.13, 101.13, 101.13, 101.07 |
| largest 5 | 76.819 | 75.072 | -1.748 | 101.07 | 101.07 | 0 | 0 | 101.07, 101.07, 101.07, 101.07, 101.07 | 101.07, 101.07, 101.07, 101.07, 101.07 |
| boundary 1 | 74.16 | 76.896 | 2.736 | 101.07 | 101.07 | 0 | 0 | 101.07, 101.07, 101.07, 101.07, 101.07 | 101.07, 101.07, 101.07, 101.07, 101.07 |
| boundary 2 | 79.602 | 81.798 | 2.196 | 101.07 | 101.07 | 0 | 0 | 101.07, 101.07, 101.07, 101.07, 101.07 | 101.07, 101.07, 101.07, 101.07, 101.07 |
| boundary 3 | 74.622 | 81.34 | 6.718 | 101.07 | 101.07 | 0 | 0 | 101.07, 101.07, 101.07, 101.07, 101.07 | 101.07, 101.07, 101.07, 101.07, 101.07 |
| boundary 4 | 63.172 | 77.488 | 14.317 | 101.07 | 101.07 | -6.64 | 0 | 101.07, 101.07, 101.07, 101.07, 94.43 | 101.07, 101.07, 101.07, 101.07, 101.07 |
| boundary 5 | 65.548 | 76.243 | 10.696 | 94.43 | 94.43 | 0 | 0 | 94.43, 94.43, 94.43, 94.43, 94.43 | 94.43, 94.43, 94.43, 94.43, 94.43 |
| saturated 1 | 59.067 | 78.069 | 19.003 | 94.43 | 94.55 | 0 | 0.12 | 94.43, 94.43, 94.43, 94.43, 94.43 | 94.43, 94.46, 94.51, 94.55, 94.55 |
| saturated 2 | 60.313 | 67.269 | 6.956 | 94.67 | 94.67 | 0 | 0.05 | 94.67, 94.67, 94.67, 94.67, 94.67 | 94.62, 94.62, 94.64, 94.67, 94.67 |
| saturated 3 | 63.977 | 65.078 | 1.101 | 94.93 | 94.93 | 0.16 | 0 | 94.77, 94.77, 94.93, 94.93, 94.93 | 94.93, 94.93, 94.93, 94.93, 94.93 |
| saturated 4 | 65.012 | 66.658 | 1.646 | 95 | 94.98 | 0 | 0.01 | 95, 95, 95, 95, 95 | 94.97, 94.97, 94.98, 94.98, 94.98 |
| saturated 5 | 70.649 | 78.497 | 7.848 | 95 | 95 | 0 | 0 | 95, 95, 95, 95, 95 | 95, 95, 95, 95, 95 |
| paused 1 | 61.889 | 67.978 | 6.089 | 95 | 95 | 0 | 0 | 95, 95, 95, 95, 95 | 95, 95, 95, 95, 95 |
| paused 2 | 56.014 | 72.366 | 16.352 | 95 | 95 | 0 | 0 | 95, 95, 95, 95, 95 | 95, 95, 95, 95, 95 |
| paused 3 | 64.058 | 64.814 | 0.756 | 95 | 95 | 0 | 0 | 95, 95, 95, 95, 95 | 95, 95, 95, 95, 95 |
| paused 4 | 66.682 | 72.164 | 5.482 | 95 | 95 | 0 | 0 | 95, 95, 95, 95, 95 | 95, 95, 95, 95, 95 |
| paused 5 | 59.395 | 74.307 | 14.912 | 95 | 95 | 0 | 0 | 95, 95, 95, 95, 95 | 95, 95, 95, 95, 95 |
| failure 1 | 65.526 | 68.901 | 3.375 | 95 | 95 | 0 | 0 | 95, 95, 95, 95, 95 | 95, 95, 95, 95, 95 |
| failure 2 | 68.45 | 66.945 | -1.505 | 95 | 95 | 0 | 0 | 95, 95, 95, 95, 95 | 95, 95, 95, 95, 95 |
| failure 3 | 60.946 | 69.492 | 8.546 | 95.01 | 95.01 | 0 | 0 | 95.01, 95.01, 95.01, 95.01, 95.01 | 95.01, 95.01, 95.01, 95.01, 95.01 |
| failure 4 | 65.327 | 65.739 | 0.412 | 95.01 | 95.01 | 0 | 0 | 95.01, 95.01, 95.01, 95.01, 95.01 | 95.01, 95.01, 95.01, 95.01, 95.01 |
| failure 5 | 63.807 | 62.034 | -1.773 | 95.01 | 94.88 | -0.13 | 0 | 95.01, 95.01, 95.01, 94.9, 94.88 | 94.88, 94.88, 94.88, 94.88, 94.88 |

## SHIELD and telemetry outcomes

| Pair | Bytes | Attempts | Accepted | Full | Peak depth | Success | Failure | Outstanding | Total wait ms | Total processing ms | Persisted off | On |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| normal 1 | 234 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 311.601 | 11.489 | 1000 | 1000 |
| normal 2 | 234 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 365.494 | 11.26 | 1000 | 1000 |
| normal 3 | 234 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 362.774 | 13.089 | 1000 | 1000 |
| normal 4 | 234 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 339.57 | 12.639 | 1000 | 1000 |
| normal 5 | 234 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 276.278 | 12.883 | 1000 | 1000 |
| largest 1 | 11056 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 354.854 | 28.818 | 1000 | 1000 |
| largest 2 | 11056 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 420.93 | 29.95 | 1000 | 1000 |
| largest 3 | 11056 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 396.59 | 28.144 | 1000 | 1000 |
| largest 4 | 11056 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 446.878 | 28.771 | 1000 | 1000 |
| largest 5 | 11056 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 443.965 | 29.363 | 1000 | 1000 |
| boundary 1 | 234 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 469.643 | 14.296 | 1000 | 1000 |
| boundary 2 | 234 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 373.864 | 13.969 | 1000 | 1000 |
| boundary 3 | 234 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 503.191 | 13.939 | 1000 | 1000 |
| boundary 4 | 234 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 408.237 | 14.498 | 1000 | 1000 |
| boundary 5 | 234 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 322.977 | 11.213 | 1000 | 1000 |
| saturated 1 | 234 | 3550 | 3356 | 194 | 50 | 3356 | 0 | 0 | 3404.974 | 29.01 | 1000 | 1000 |
| saturated 2 | 234 | 3550 | 3368 | 182 | 50 | 3368 | 0 | 0 | 3885.447 | 30.351 | 1000 | 1000 |
| saturated 3 | 234 | 3550 | 3357 | 193 | 50 | 3357 | 0 | 0 | 3772.447 | 28.875 | 1000 | 1000 |
| saturated 4 | 234 | 3550 | 3357 | 193 | 50 | 3357 | 0 | 0 | 3772.655 | 29.423 | 1000 | 1000 |
| saturated 5 | 234 | 3550 | 3359 | 191 | 50 | 3359 | 0 | 0 | 3783.226 | 29.595 | 1000 | 1000 |
| paused 1 | 234 | 1000 | 255 | 745 | 50 | 255 | 0 | 0 | 114448.365 | 2.462 | 1000 | 1000 |
| paused 2 | 234 | 1000 | 255 | 745 | 50 | 255 | 0 | 0 | 111219.72 | 2.071 | 1000 | 1000 |
| paused 3 | 234 | 1000 | 255 | 745 | 50 | 255 | 0 | 0 | 112743.443 | 2.484 | 1000 | 1000 |
| paused 4 | 234 | 1000 | 255 | 745 | 50 | 255 | 0 | 0 | 111442.705 | 2.073 | 1000 | 1000 |
| paused 5 | 234 | 1000 | 255 | 745 | 50 | 255 | 0 | 0 | 110193.492 | 2.08 | 1000 | 1000 |
| failure 1 | 234 | 1000 | 1000 | 0 | 4 | 0 | 1000 | 0 | 330.276 | 2.119 | 1000 | 1000 |
| failure 2 | 234 | 1000 | 1000 | 0 | 4 | 0 | 1000 | 0 | 309.596 | 2.16 | 1000 | 1000 |
| failure 3 | 234 | 1000 | 1000 | 0 | 4 | 0 | 1000 | 0 | 271.635 | 2.303 | 1000 | 1000 |
| failure 4 | 234 | 1000 | 1000 | 0 | 4 | 0 | 1000 | 0 | 264.676 | 2.307 | 1000 | 1000 |
| failure 5 | 234 | 1000 | 1000 | 0 | 4 | 0 | 1000 | 0 | 344.18 | 2.116 | 1000 | 1000 |

## Telemetry writer measurements

Mean wait and persistence duration in ms per persisted observation. Full-queue drops never entered the writer.

| Pair | Peak off | On | Wait off | On | Persistence off | On |
|---|---:|---:|---:|---:|---:|---:|
| normal 1 | 5 | 9 | 3.623 | 6.790 | 1.713 | 1.749 |
| normal 2 | 37 | 21 | 12.978 | 12.823 | 1.832 | 1.821 |
| normal 3 | 46 | 48 | 44.744 | 44.069 | 2.223 | 2.077 |
| normal 4 | 71 | 27 | 87.050 | 24.779 | 2.532 | 1.978 |
| normal 5 | 13 | 18 | 11.211 | 17.073 | 1.871 | 1.861 |
| largest 1 | 41 | 44 | 19.930 | 53.458 | 1.967 | 2.005 |
| largest 2 | 17 | 69 | 8.650 | 82.971 | 1.860 | 2.240 |
| largest 3 | 22 | 44 | 19.744 | 43.844 | 1.997 | 2.014 |
| largest 4 | 54 | 33 | 57.511 | 39.030 | 2.349 | 1.963 |
| largest 5 | 61 | 64 | 64.970 | 74.711 | 2.349 | 2.246 |
| boundary 1 | 44 | 70 | 46.651 | 104.630 | 2.199 | 2.372 |
| boundary 2 | 59 | 65 | 72.025 | 88.087 | 2.484 | 2.233 |
| boundary 3 | 62 | 73 | 58.741 | 102.056 | 2.357 | 2.381 |
| boundary 4 | 72 | 80 | 42.235 | 108.233 | 2.219 | 2.372 |
| boundary 5 | 31 | 45 | 14.357 | 45.765 | 1.850 | 1.898 |
| saturated 1 | 10 | 10 | 4.714 | 7.118 | 1.750 | 1.759 |
| saturated 2 | 6 | 9 | 4.113 | 7.983 | 1.730 | 1.754 |
| saturated 3 | 8 | 8 | 3.972 | 6.677 | 1.721 | 1.770 |
| saturated 4 | 12 | 20 | 6.260 | 10.765 | 1.777 | 1.790 |
| saturated 5 | 8 | 17 | 4.559 | 9.313 | 1.747 | 1.768 |
| paused 1 | 5 | 6 | 3.667 | 4.237 | 1.716 | 1.719 |
| paused 2 | 7 | 16 | 4.190 | 8.044 | 1.722 | 1.803 |
| paused 3 | 5 | 31 | 3.590 | 19.333 | 1.733 | 1.926 |
| paused 4 | 6 | 13 | 4.342 | 7.398 | 1.757 | 1.766 |
| paused 5 | 47 | 17 | 17.114 | 7.827 | 1.914 | 1.781 |
| failure 1 | 5 | 15 | 4.349 | 5.709 | 1.755 | 1.749 |
| failure 2 | 6 | 22 | 3.817 | 14.061 | 1.725 | 1.861 |
| failure 3 | 6 | 11 | 4.016 | 6.949 | 1.745 | 1.769 |
| failure 4 | 31 | 14 | 10.189 | 10.625 | 1.793 | 1.799 |
| failure 5 | 5 | 9 | 4.042 | 5.611 | 1.739 | 1.761 |
