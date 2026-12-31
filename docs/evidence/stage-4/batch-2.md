# Stage 4 Batch 2 — Task 4.6 architecture review

The owner accepted the Batch 1 offline scope and approved the development criteria in [design v1.1](../../STAGE_4_SHIELD_PII_DESIGN.md). The performance gate triggered review. Task 4.6 is incomplete. Task 4.7 remains blocked. No proxy hook was installed.

## Reproduction and verification

PowerShell at D:\ShadowAPM. Retained fixture status reported no server running (helper exit 1, pg_ctl 3). Start succeeded. Identity verification confirmed shadowapm_stage3_test on 127.0.0.1 port 64213, expected role, data directory and loopback-only binding. The existing fixtures migrate fresh isolated schemas only.

```powershell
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

The first focused command had 118 passes, two failures, one fixture setup error, 239 deselections and one warning. Cancelled consumer tasks retained a traceback with the active candidate. Ending the consumer at cancellation released that reference. Imported the existing registry fixture for the isolated telemetry check. The same focused command then passed 121 with 239 deselected and one TestClient warning. Full regression passed 360 in 75.71 s with the TestClient and HTTP 422 deprecations. Neither successful suite had failures or skips. Git diff check exited 0 with line-ending notices.

## Acceptance matrix

| Criterion | Result and evidence |
|---|---|
| Independent FIFO, bounded admission and one consumer | test_fifo_and_release and test_bad_capacity verified one held active item, 50 waiting, newest of 52 dropped, accepted order, explicit yield and weak-reference release. Capacity is a constructor setting from 1 to 50. |
| Source privacy and final output | The worker validates candidates before queue insertion. The Batch 1 sanitizer validates the candidate again and independently validates output. Tests inspect queued fields and sanitized values via a test-only wrapper. Invalid data and injected insertion errors have fixed counters. No observed leaks in tested sinks. |
| Age and policy | test_expiry_or_policy_change accepts exactly 2 s and expires 2.001 s. Replacing the compiled policy invalidates an old route identity. Producers must use the active compiled route object. |
| Cancellation, shutdown and exit | test_shutdown verifies immediate waiting discards, graceful active completion, cooperative one-second cancellation, unexpected consumer cancellation, no outstanding references and separate unresolved counts. No hard preemption or memory erasure guarantee. |
| Counters and isolation | test_failures_and_telemetry verifies safe rejection, failure and unavailability. Three original observations persisted during injected failures and exit. Reconciliation requires attempts = accepted + full + submission failures and accepted = terminal outcomes + outstanding. |
| Forwarding and privacy limits | Existing Stage 3 deadline, disconnect, cancellation and uncertain-write suites passed. The paired runs exercise successful local forwarding under a 10 s deadline. Disconnect and timeout injection under simultaneous SHIELD stress were not separately measured. No Task 4.7 submission timing, retained parse or integration claims. Task 4.8 exporter checks remain pending. |

## Method

The explicitly invoked shield_gate.py experiment runs the Stage 3 forwarder with four concurrent in-process clients and an 8 ms synthetic HTTPX transport. Each arm uses 20 warm-ups then five cycles of 200 synthetic POSTs, one dispatch and one observation per request. The active arm runs offline candidate preparation before forwarding on the same loop. The disabled arm sends identical bodies. Order alternates by pair. This isolates shared-loop contention without modifying the router. Client elapsed time includes request preparation, offline work and forwarding, excluding the registry, sockets and demo. The existing telemetry writer uses isolated PostgreSQL in both arms.

A repeating 5 ms sleep measures excess wake delay. The probe samples working set. CPU is process CPU time divided by wall time through SHIELD drain, expressed as percent of one core. Throughput excludes drain and settling. Each cycle waits for telemetry drain, settles 50 ms, collects garbage and checks candidate weak references. Sampled peaks may miss short spikes. Working set includes instrumentation, Python allocator retention and the writer. Growth alone cannot establish a candidate leak. Five individual paired values show variability. Differences use enabled minus disabled. Thresholds use unrounded samples.

- Normal uses a single integer replacement. Largest uses the 64 KiB body ceiling, 128 nodes, four sections, 123 replacements and 64-byte contact field names. This is a high-complexity valid stress fixture, not a proof of the mathematical maximum encoding.
- Boundary projects a valid 64 KiB body and times two additional exact 65536-byte artificial envelope size checks. Artificial padding never enters the queue. Projection timing includes these checks. Sanitization uses valid candidates.
- Saturated adds a burst of 52 submissions of the same safe candidate every fifth request on one client. This is an offline capacity stressor. Paused holds one active item cooperatively through each cycle and releases it for drain. Failure raises a controlled sanitizer exception. Failure timing measures the exception path.
- Synchronous projection includes metadata creation and candidate validation. Submission includes the admission check. Sanitization includes the independent privacy gate. Cooperative pauses are excluded from synchronous cost. Processing totals include sanitizer calls and queue wait is reported separately.

## Decision and limitations

The measurement harness completed in 208.77 s with one pytest pass, one TestClient warning and no skips. Its assertions check execution and reconciliation. The separate approved architecture decision **failed** on CPU in the largest valid (5/5), artificial boundary (4/5) and saturated (3/5) conditions. Only one pair also crossed the median latency trigger. No other recurring threshold was reached. Stop before integration. Review the cost of repeated validation, encoding and burst admission alongside telemetry contention. The trials do not establish a single root cause.

All 60,000 measured calls succeeded. Total dispatches and observations matched including warm-ups. No deadline miss or severe forwarding stall was observed. Worst enabled client duration was 25.336 ms. Largest observed enabled p95 lag was 4.848 ms, p99 13.628 ms and single lag 19.389 ms. The largest five-cycle growth was 0.40 MiB enabled. Each settled cycle had zero surviving candidate weak references. This does not prove zeroization. CPU varied across trials. Lower p95 values in several enabled trials do not establish a speedup because client scheduling and telemetry drops differed.

Across measured enabled runs, 42,750 attempts produced 38,069 acceptances, 4,681 drop-new outcomes, 33,069 successful sanitizations and 5,000 injected failures. Zero outstanding after drain. Largest-valid telemetry persisted 3,958/5,000 versus 5,000/5,000 disabled. The saturated disabled baseline separately dropped 34 events. Independent queue ownership cannot prevent CPU contention. The paused workload's 3,725 SHIELD drops reflect explicit waiting, distinct from synchronous cost.

```powershell
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py stop
.venv\Scripts\python.exe -B -c "from backend.app.database import SessionLocal
from sqlalchemy import text
with SessionLocal() as session:
    session.execute(text('SET TRANSACTION READ ONLY'))
    print(session.execute(text('SELECT current_database(), version_num FROM alembic_version')).one())"
git diff --check
git diff --cached --stat
git status --short --branch --untracked-files=all
```

The retained instance stopped successfully. The read-only primary query returned shadowapm and c728c4191c0a. No demo source changes, primary migrations or payload persistence. Values below are rounded. All numbers describe this controlled Windows development run.

## Review triggers reached out of five

| Load | Lag | Projection | Sanitization | Median | p95 | CPU | Peak | Retained | CPU delta range (points) | Telemetry drops off / on |
|---|---|---|---|---|---|---|---|---|---|---|
| normal | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4.72 to 9.47 | 0 / 0 |
| largest | 0 | 0 | 0 | 1 | 0 | 5 | 0 | 0 | 16.29 to 28.86 | 0 / 1042 |
| boundary | 0 | 0 | 0 | 0 | 0 | 4 | 0 | 0 | 9.14 to 24.94 | 0 / 0 |
| saturated | 0 | 0 | 0 | 0 | 0 | 3 | 0 | 0 | 9.38 to 29.02 | 34 / 0 |
| paused | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.92 to 15.94 | 0 / 0 |
| failure | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0.73 to 19.18 | 0 / 0 |

## Client latency in ms and throughput

| Pair | Median off | On | Δ ms | Δ % | p95 off | On | Δ ms | Δ % | Worst off | On | Req/s off | On |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| normal 1 | 9.296 | 9.5 | 0.204 | 2.195 | 15.355 | 10.644 | -4.711 | -30.679 | 20.758 | 22.459 | 398.616 | 414.632 |
| normal 2 | 9.307 | 9.504 | 0.197 | 2.118 | 16.457 | 10.74 | -5.717 | -34.739 | 24.219 | 19.828 | 385.752 | 412.589 |
| normal 3 | 9.242 | 9.45 | 0.208 | 2.252 | 15.841 | 10.679 | -5.162 | -32.587 | 20.425 | 17.352 | 398.694 | 414.945 |
| normal 4 | 9.289 | 9.397 | 0.109 | 1.171 | 15.427 | 10.374 | -5.053 | -32.753 | 24.156 | 15.173 | 400.28 | 421.473 |
| normal 5 | 9.304 | 9.362 | 0.057 | 0.614 | 14.842 | 10.556 | -4.286 | -28.88 | 22.425 | 16.992 | 401.344 | 419.006 |
| largest 1 | 9.277 | 10.213 | 0.937 | 10.095 | 15.099 | 11.904 | -3.195 | -21.159 | 23.086 | 18.328 | 391.676 | 379.917 |
| largest 2 | 9.313 | 10.223 | 0.91 | 9.776 | 15.642 | 11.82 | -3.822 | -24.434 | 27.54 | 22.275 | 390.14 | 378.608 |
| largest 3 | 9.234 | 10.142 | 0.909 | 9.843 | 15.607 | 11.749 | -3.858 | -24.719 | 22.725 | 24.098 | 400.363 | 379.535 |
| largest 4 | 9.291 | 10.547 | 1.256 | 13.519 | 17.329 | 14.198 | -3.132 | -18.07 | 25.087 | 17.462 | 378.95 | 360.497 |
| largest 5 | 9.326 | 10.235 | 0.909 | 9.747 | 16.516 | 12.161 | -4.356 | -26.372 | 25.099 | 22.394 | 381.251 | 377.355 |
| boundary 1 | 9.328 | 10.141 | 0.813 | 8.715 | 16.01 | 11.351 | -4.658 | -29.097 | 23.413 | 20.758 | 390.848 | 387.466 |
| boundary 2 | 9.312 | 10.132 | 0.82 | 8.802 | 17.233 | 11.551 | -5.681 | -32.969 | 24.68 | 25.336 | 378.846 | 384.555 |
| boundary 3 | 9.32 | 10.172 | 0.852 | 9.138 | 17.414 | 11.441 | -5.972 | -34.296 | 23.4 | 18.98 | 383.362 | 384.141 |
| boundary 4 | 9.226 | 10.123 | 0.897 | 9.728 | 16.929 | 11.544 | -5.385 | -31.81 | 23.332 | 23.181 | 384.402 | 384.129 |
| boundary 5 | 9.342 | 10.185 | 0.842 | 9.017 | 20.276 | 11.541 | -8.735 | -43.08 | 24.073 | 20.767 | 363.038 | 384.321 |
| saturated 1 | 9.327 | 9.559 | 0.232 | 2.484 | 18.129 | 11.312 | -6.817 | -37.603 | 24.458 | 23.982 | 384.447 | 405.166 |
| saturated 2 | 9.278 | 9.951 | 0.673 | 7.254 | 10.958 | 12.444 | 1.486 | 13.561 | 19.114 | 24.068 | 418.878 | 389.198 |
| saturated 3 | 9.331 | 9.565 | 0.234 | 2.513 | 11.34 | 11.45 | 0.11 | 0.972 | 18.918 | 17.315 | 416.937 | 408.071 |
| saturated 4 | 9.205 | 9.52 | 0.315 | 3.421 | 15.155 | 11.381 | -3.773 | -24.898 | 25.028 | 14.349 | 398.782 | 408.897 |
| saturated 5 | 9.557 | 9.565 | 0.008 | 0.088 | 20.83 | 11.541 | -9.289 | -44.595 | 24.143 | 19.523 | 350.333 | 404.067 |
| paused 1 | 9.296 | 9.332 | 0.037 | 0.393 | 16.753 | 14.534 | -2.22 | -13.249 | 24.767 | 24.343 | 385.468 | 401.815 |
| paused 2 | 9.318 | 9.364 | 0.046 | 0.491 | 17.605 | 16.2 | -1.405 | -7.981 | 24.729 | 23.051 | 378.329 | 392.855 |
| paused 3 | 9.244 | 9.465 | 0.221 | 2.391 | 17.469 | 15.396 | -2.073 | -11.865 | 23.221 | 24.241 | 388.964 | 392.379 |
| paused 4 | 9.257 | 9.297 | 0.04 | 0.431 | 17.457 | 12.071 | -5.386 | -30.851 | 23.212 | 19.893 | 384.672 | 411.068 |
| paused 5 | 9.265 | 9.515 | 0.25 | 2.701 | 16.202 | 15.306 | -0.896 | -5.528 | 22.819 | 24.692 | 384.169 | 392.924 |
| failure 1 | 9.359 | 9.344 | -0.015 | -0.161 | 18.005 | 12.51 | -5.495 | -30.52 | 24.77 | 25.136 | 378.183 | 407.306 |
| failure 2 | 9.328 | 9.289 | -0.039 | -0.419 | 16.898 | 11.787 | -5.11 | -30.243 | 22.969 | 23.068 | 378.953 | 409.189 |
| failure 3 | 9.271 | 9.371 | 0.1 | 1.078 | 16.798 | 10.531 | -6.266 | -37.305 | 28.292 | 22.608 | 382.584 | 416.067 |
| failure 4 | 9.201 | 9.416 | 0.216 | 2.344 | 16.325 | 13.623 | -2.702 | -16.552 | 24.64 | 25.234 | 395.877 | 402.151 |
| failure 5 | 9.269 | 9.393 | 0.124 | 1.342 | 18.753 | 11.238 | -7.514 | -40.071 | 26.03 | 25.249 | 373.38 | 408.225 |

## Scheduling lag and synchronous phase p95 in ms

| Pair | Lag p95 off | On | Lag p99 off | On | Max off | On | Projection | Submit | Sanitize |
|---|---|---|---|---|---|---|---|---|---|
| normal 1 | 5.463 | 2.23 | 8.019 | 4.518 | 10.794 | 10.806 | 0.173 | 0.077 | 0.108 |
| normal 2 | 5.164 | 2.235 | 11.432 | 5.461 | 14.266 | 14.235 | 0.173 | 0.077 | 0.116 |
| normal 3 | 4.712 | 2.268 | 9.62 | 6.861 | 12.4 | 11.834 | 0.173 | 0.077 | 0.104 |
| normal 4 | 3.861 | 2.057 | 13.517 | 3.341 | 15.528 | 5.245 | 0.172 | 0.075 | 0.073 |
| normal 5 | 2.868 | 2.099 | 10.638 | 3.987 | 13.685 | 9.444 | 0.174 | 0.076 | 0.113 |
| largest 1 | 4.515 | 3.059 | 9.142 | 7.15 | 14.519 | 10.056 | 1.051 | 0.311 | 0.665 |
| largest 2 | 4.432 | 3.176 | 13.798 | 7.047 | 19.299 | 14.036 | 1.111 | 0.299 | 0.639 |
| largest 3 | 4.053 | 3.069 | 10.993 | 9.159 | 12.392 | 15.815 | 1.076 | 0.314 | 0.672 |
| largest 4 | 5.831 | 4.848 | 13.026 | 7.171 | 14.799 | 8.319 | 1.184 | 0.419 | 0.866 |
| largest 5 | 5.306 | 3.408 | 13.777 | 7.758 | 14.126 | 14.069 | 1.104 | 0.362 | 0.696 |
| boundary 1 | 4.655 | 2.566 | 12.206 | 5.761 | 14.242 | 15.091 | 1.113 | 0.052 | 0.069 |
| boundary 2 | 6.002 | 2.599 | 12.464 | 4.572 | 18.432 | 19.389 | 1.141 | 0.053 | 0.07 |
| boundary 3 | 5.596 | 2.819 | 13.082 | 3.928 | 13.926 | 12.881 | 1.126 | 0.053 | 0.077 |
| boundary 4 | 5.754 | 2.829 | 14.054 | 7.198 | 14.827 | 13.547 | 1.115 | 0.057 | 0.08 |
| boundary 5 | 9.446 | 2.811 | 13.756 | 3.738 | 14.749 | 14.486 | 1.167 | 0.059 | 0.072 |
| saturated 1 | 5.785 | 2.436 | 13.143 | 4.359 | 15.536 | 15.416 | 0.17 | 0.047 | 0.066 |
| saturated 2 | 2.633 | 3.252 | 4.115 | 4.353 | 12.529 | 15.093 | 0.16 | 0.055 | 0.092 |
| saturated 3 | 2.459 | 2.325 | 4.353 | 4.377 | 12.718 | 8.319 | 0.171 | 0.055 | 0.065 |
| saturated 4 | 4.137 | 2.654 | 8.39 | 3.858 | 12.809 | 5.387 | 0.17 | 0.054 | 0.065 |
| saturated 5 | 9.815 | 2.468 | 14 | 7.435 | 15.679 | 11.321 | 0.173 | 0.055 | 0.067 |
| paused 1 | 6.155 | 2.534 | 12.492 | 12.636 | 16.454 | 15.582 | 0.172 | 0.069 | 0.061 |
| paused 2 | 6.817 | 4.42 | 13.523 | 13.628 | 16.439 | 14.919 | 0.172 | 0.069 | 0.065 |
| paused 3 | 5.533 | 3.469 | 10.608 | 12.573 | 13.833 | 15.773 | 0.173 | 0.07 | 0.057 |
| paused 4 | 6.323 | 2.582 | 12.123 | 7.821 | 12.865 | 11.676 | 0.173 | 0.07 | 0.062 |
| paused 5 | 5.447 | 4.039 | 13.313 | 12.695 | 14.676 | 15.896 | 0.174 | 0.07 | 0.071 |
| failure 1 | 6.563 | 2.519 | 13.183 | 8.293 | 15.842 | 15.041 | 0.173 | 0.076 | 0.002 |
| failure 2 | 6.329 | 2.276 | 12.105 | 9.113 | 13.774 | 10.997 | 0.173 | 0.077 | 0.002 |
| failure 3 | 5.778 | 2.026 | 12.627 | 7.455 | 19.363 | 11.788 | 0.173 | 0.077 | 0.002 |
| failure 4 | 4.729 | 2.659 | 12.903 | 11.215 | 14.93 | 15.421 | 0.173 | 0.076 | 0.001 |
| failure 5 | 7.044 | 2.588 | 13.905 | 11.862 | 16.498 | 17.26 | 0.174 | 0.077 | 0.002 |

## CPU percent and working set in MiB

| Pair | CPU off | On | Δ points | Peak off | On | Growth off | On | Settled off over five cycles | Settled on over five cycles |
|---|---|---|---|---|---|---|---|---|---|
| normal 1 | 69.134 | 73.853 | 4.719 | 101 | 101.41 | 0.17 | 0.36 | 100.94, 100.96, 100.98, 101, 101 | 101.3, 101.3, 101.33, 101.37, 101.41 |
| normal 2 | 62.081 | 71.556 | 9.475 | 101.61 | 101.42 | 0 | 0.01 | 101.61, 101.61, 101.61, 101.61, 101.61 | 101.41, 101.41, 101.41, 101.41, 101.42 |
| normal 3 | 64.164 | 72.613 | 8.449 | 101.61 | 101.62 | 0 | 0.01 | 101.61, 101.61, 101.61, 101.61, 101.61 | 101.61, 101.61, 101.62, 101.62, 101.62 |
| normal 4 | 68.798 | 73.755 | 4.957 | 101.63 | 101.63 | 0 | 0 | 101.63, 101.63, 101.63, 101.63, 101.63 | 101.63, 101.63, 101.63, 101.63, 101.63 |
| normal 5 | 70.235 | 77.252 | 7.017 | 101.63 | 101.63 | 0 | 0 | 101.63, 101.63, 101.63, 101.63, 101.63 | 101.63, 101.63, 101.63, 101.63, 101.63 |
| largest 1 | 70.379 | 86.666 | 16.287 | 101.71 | 102.11 | 0 | 0.4 | 101.71, 101.71, 101.71, 101.71, 101.71 | 101.79, 101.8, 101.86, 102.11, 102.11 |
| largest 2 | 64.616 | 86.959 | 22.342 | 102.19 | 102.19 | 0 | 0.02 | 102.19, 102.19, 102.19, 102.19, 102.19 | 102.17, 102.17, 102.17, 102.17, 102.19 |
| largest 3 | 68.812 | 93.102 | 24.29 | 102.32 | 102.32 | 0 | 0 | 102.32, 102.32, 102.32, 102.32, 102.32 | 102.32, 102.32, 102.32, 102.32, 102.32 |
| largest 4 | 56.842 | 85.616 | 28.774 | 102.25 | 102.32 | 0 | -0.07 | 102.25, 102.25, 102.25, 102.25, 102.25 | 102.32, 102.25, 102.25, 102.25, 102.25 |
| largest 5 | 60.166 | 89.03 | 28.864 | 102.25 | 102.25 | 0 | 0 | 102.25, 102.25, 102.25, 102.25, 102.25 | 102.25, 102.25, 102.25, 102.25, 102.25 |
| boundary 1 | 61.07 | 80.518 | 19.448 | 102.25 | 102.32 | 0 | 0 | 102.25, 102.25, 102.25, 102.25, 102.25 | 102.32, 102.32, 102.32, 102.32, 102.32 |
| boundary 2 | 60.378 | 85.321 | 24.942 | 102.32 | 102.32 | 0 | 0 | 102.32, 102.32, 102.32, 102.32, 102.32 | 102.32, 102.32, 102.32, 102.32, 102.32 |
| boundary 3 | 67.687 | 76.826 | 9.139 | 102.38 | 102.38 | 0 | 0 | 102.38, 102.38, 102.38, 102.38, 102.38 | 102.38, 102.38, 102.38, 102.38, 102.38 |
| boundary 4 | 61.264 | 79.824 | 18.561 | 102.38 | 102.38 | 0 | 0 | 102.38, 102.38, 102.38, 102.38, 102.38 | 102.38, 102.38, 102.38, 102.38, 102.38 |
| boundary 5 | 58.426 | 76.862 | 18.436 | 102.38 | 102.38 | 0 | -0.01 | 102.38, 102.38, 102.38, 102.38, 102.38 | 102.37, 102.37, 102.37, 102.37, 102.37 |
| saturated 1 | 61.872 | 75.966 | 14.094 | 102.37 | 102.52 | -0.01 | 0.16 | 102.37, 102.37, 102.37, 102.37, 102.36 | 102.36, 102.38, 102.4, 102.46, 102.52 |
| saturated 2 | 65.449 | 86.958 | 21.509 | 102.59 | 102.53 | -0.01 | 0.01 | 102.59, 102.59, 102.59, 102.59, 102.58 | 102.52, 102.52, 102.53, 102.53, 102.53 |
| saturated 3 | 68.403 | 77.785 | 9.383 | 102.58 | 102.59 | 0 | 0 | 102.58, 102.58, 102.58, 102.58, 102.58 | 102.59, 102.59, 102.59, 102.59, 102.59 |
| saturated 4 | 62.309 | 81.138 | 18.828 | 102.61 | 102.61 | 0 | -0.04 | 102.61, 102.61, 102.61, 102.61, 102.61 | 102.61, 102.61, 102.61, 102.61, 102.57 |
| saturated 5 | 49.265 | 78.285 | 29.02 | 102.61 | 102.61 | 0 | 0 | 102.61, 102.61, 102.61, 102.61, 102.61 | 102.61, 102.61, 102.61, 102.61, 102.61 |
| paused 1 | 62.036 | 62.96 | 0.924 | 102.61 | 102.59 | -0.02 | 0 | 102.61, 102.61, 102.59, 102.59, 102.59 | 102.59, 102.59, 102.59, 102.59, 102.59 |
| paused 2 | 56.158 | 63.998 | 7.84 | 102.25 | 102.52 | -0.63 | -0.27 | 102.25, 101.97, 101.73, 101.73, 101.62 | 102.52, 102.5, 102.5, 102.44, 102.25 |
| paused 3 | 55.913 | 71.852 | 15.938 | 101.62 | 101.55 | -0.07 | -0.88 | 101.6, 101.6, 101.6, 101.55, 101.55 | 101.35, 100.98, 100.98, 100.82, 100.67 |
| paused 4 | 64.913 | 73.973 | 9.06 | 100.54 | 100.67 | -0.07 | -0.13 | 100.54, 100.54, 100.53, 100.47, 100.47 | 100.67, 100.54, 100.54, 100.54, 100.54 |
| paused 5 | 61.227 | 66.439 | 5.213 | 100.47 | 99.34 | -0.58 | -2.36 | 100.41, 100.22, 100.22, 99.89, 99.89 | 99.34, 98.52, 98.52, 97.57, 96.98 |
| failure 1 | 67.363 | 68.094 | 0.731 | 96.98 | 95.14 | -1.84 | -0.01 | 96.5, 96.5, 95.14, 95.14, 95.14 | 95.14, 95.14, 95.13, 95.13, 95.13 |
| failure 2 | 64.54 | 69.048 | 4.508 | 95.04 | 95.13 | -0.17 | -0.09 | 95.04, 94.89, 94.88, 94.88, 94.87 | 95.12, 95.12, 95.12, 95.1, 95.04 |
| failure 3 | 65.756 | 70.859 | 5.103 | 94.87 | 94.83 | -0.04 | -0.13 | 94.86, 94.86, 94.83, 94.83, 94.83 | 94.8, 94.76, 94.76, 94.7, 94.7 |
| failure 4 | 60.618 | 79.799 | 19.181 | 94.27 | 94.52 | -0.31 | -0.25 | 94.27, 94.25, 94.15, 94.15, 93.96 | 94.52, 94.41, 94.41, 94.37, 94.27 |
| failure 5 | 63.008 | 69.524 | 6.516 | 93.96 | 93.94 | -0.02 | 0 | 93.95, 93.95, 93.94, 93.94, 93.94 | 93.94, 93.94, 93.94, 93.94, 93.94 |

## SHIELD and telemetry outcomes

| Pair | Bytes | Attempts | Accepted | Full | Peak depth | Success | Failure | Outstanding | Total wait ms | Total processing ms | Persisted off | On |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| normal 1 | 234 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 368.421 | 61.623 | 1000 | 1000 |
| normal 2 | 234 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 395.753 | 63.002 | 1000 | 1000 |
| normal 3 | 234 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 341.764 | 60.298 | 1000 | 1000 |
| normal 4 | 234 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 366.612 | 58.653 | 1000 | 1000 |
| normal 5 | 234 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 329.601 | 61.221 | 1000 | 1000 |
| largest 1 | 11056 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 227.6 | 552.616 | 1000 | 813 |
| largest 2 | 11056 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 213.295 | 554.071 | 1000 | 798 |
| largest 3 | 11056 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 210.914 | 554.156 | 1000 | 801 |
| largest 4 | 11056 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 427.881 | 589.46 | 1000 | 741 |
| largest 5 | 11056 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 236.225 | 560.109 | 1000 | 805 |
| boundary 1 | 234 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 312.065 | 58.46 | 1000 | 1000 |
| boundary 2 | 234 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 320.943 | 59.369 | 1000 | 1000 |
| boundary 3 | 234 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 333.631 | 59.722 | 1000 | 1000 |
| boundary 4 | 234 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 322.308 | 59.721 | 1000 | 1000 |
| boundary 5 | 234 | 1000 | 1000 | 0 | 4 | 1000 | 0 | 0 | 335.53 | 59.528 | 1000 | 1000 |
| saturated 1 | 234 | 3550 | 3365 | 185 | 50 | 3365 | 0 | 0 | 9083.054 | 181.107 | 1000 | 1000 |
| saturated 2 | 234 | 3550 | 3341 | 209 | 50 | 3341 | 0 | 0 | 11134.525 | 218.849 | 1000 | 1000 |
| saturated 3 | 234 | 3550 | 3366 | 184 | 50 | 3366 | 0 | 0 | 8986.843 | 180.702 | 1000 | 1000 |
| saturated 4 | 234 | 3550 | 3356 | 194 | 50 | 3356 | 0 | 0 | 9080.892 | 180.549 | 1000 | 1000 |
| saturated 5 | 234 | 3550 | 3366 | 184 | 50 | 3366 | 0 | 0 | 9215.187 | 181.408 | 966 | 1000 |
| paused 1 | 234 | 1000 | 255 | 745 | 50 | 255 | 0 | 0 | 110506.492 | 13.219 | 1000 | 1000 |
| paused 2 | 234 | 1000 | 255 | 745 | 50 | 255 | 0 | 0 | 114946.471 | 13.688 | 1000 | 1000 |
| paused 3 | 234 | 1000 | 255 | 745 | 50 | 255 | 0 | 0 | 114347.143 | 13.206 | 1000 | 1000 |
| paused 4 | 234 | 1000 | 255 | 745 | 50 | 255 | 0 | 0 | 110000.684 | 13.4 | 1000 | 1000 |
| paused 5 | 234 | 1000 | 255 | 745 | 50 | 255 | 0 | 0 | 114203.478 | 13.529 | 1000 | 1000 |
| failure 1 | 234 | 1000 | 1000 | 0 | 4 | 0 | 1000 | 0 | 319.199 | 2.241 | 1000 | 1000 |
| failure 2 | 234 | 1000 | 1000 | 0 | 4 | 0 | 1000 | 0 | 313.219 | 2.242 | 1000 | 1000 |
| failure 3 | 234 | 1000 | 1000 | 0 | 4 | 0 | 1000 | 0 | 277.617 | 2.235 | 1000 | 1000 |
| failure 4 | 234 | 1000 | 1000 | 0 | 4 | 0 | 1000 | 0 | 329.223 | 2.204 | 1000 | 1000 |
| failure 5 | 234 | 1000 | 1000 | 0 | 4 | 0 | 1000 | 0 | 343.722 | 2.221 | 1000 | 1000 |
