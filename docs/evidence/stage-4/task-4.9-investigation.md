# Task 4.9A — Scheduling investigation

**Architecture review required.** The unchanged combined measurement reproduced the delayed-consumer lag breach in four of five diagnostic pairs. Stage 4 remains incomplete. The owner has not authorized optimization, the final acceptance repeat or Stage 5.

## Reproduction and interpretation

The original integrated experiment recorded +2.238, +2.773 and +2.715 ms before stopping. This investigation retained those observations and ran a separate five-block diagnostic comparison. No samples were pooled with earlier runs. The first three new pairs also crossed the gate. Five diagnostic blocks were collected to characterize variation, with no change to the failed decision.

Below, B/D are unchanged capture-disabled/delayed arms. O/L are the separately instrumented disabled/delayed arms. T adds equivalent serial timer waits without SHIELD and N runs normal SHIELD without an artificial wait. All values are p95 scheduling lag or differences in ms. Deltas use unrounded measurements.

| Block | B | D | D−B | O | L forward | L drain | L combined | L−O | T−O | N−O |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 3.652 | 8.954 | 5.302 | 4.775 | 3.358 | 9.828 | 8.310 | 3.535 | -0.173 | -0.938 |
| 2 | 4.627 | 7.355 | 2.728 | 4.438 | 5.578 | 5.630 | 5.630 | 1.192 | 3.222 | 0.512 |
| 3 | 3.461 | 8.735 | 5.274 | 5.901 | 5.737 | 5.408 | 5.737 | -0.164 | 2.415 | -1.223 |
| 4 | 3.398 | 4.698 | 1.299 | 3.872 | 5.073 | 5.936 | 5.213 | 1.340 | 4.636 | 0.909 |
| 5 | 4.145 | 6.851 | 2.706 | 3.469 | 3.570 | 8.975 | 7.532 | 4.064 | 1.770 | 0.756 |

- **Reproduction.** D−B reached +2 ms in 4/5 pairs. Unchanged delayed CPU utilization was lower by 2.315–19.488 points because the timed window includes waiting. This does not establish a CPU improvement. Pair four also crossed both client latency thresholds. The other four did not. No other original paired trigger recurred.
- **Window composition.** L−O crossed +2 ms in 2/5 pairs. No L forwarding-only p95 increased by 2 ms. In blocks one and five, 9 of 48 candidates finished after responses. Drain contributed 17/152 and 20/156 combined samples over 201.249 and 207.170 ms. Combined p95 rose from forwarding-only 3.358 and 3.570 to 8.310 and 7.532 ms. In blocks two through four only 1, 1 and 3 items remained. Drain contributed 2, 2 and 8 samples. The observed result depends on the proportion of slow wakes in the tail. The original records lack phase timestamps, so their exact split cannot be recovered.
- **Timer control.** T−O crossed +2 ms in 3/5 pairs. N−O did so in 0/5. The artificial serial wait and a residual queue can produce the signature without any sanitizer work. When requests arrive more slowly, the consumer can catch up before the last response. This explains why some slower forwarding runs have less combined lag. It does not isolate an operating-system cause.
- **Overlapping arrivals.** All 40 supplemental reads started with work outstanding, completed correctly and persisted. The five supplemental p95s were 23.007, 26.997, 28.707, 23.769 and 23.325 ms. Each group has eight requests, so p95 is the maximum. These trials test progress only and lack a matched supplemental disabled latency comparison.
- **CPU, validation and queues.** L forwarding CPU ranged from 74.446% to 88.210% of one core. Its drain ranged from 0 to 23.174%. Measured SHIELD waiting depth peaked at 1–9 in L. No full or stale items occurred. L preparation p95 was at most 0.359 ms, pre-queue candidate validation 0.145 ms, complete synchronous sanitizer 0.290 ms and nested output validation 0.092 ms. This sample gives no evidence of a recurring >2 ms synchronous p95 violation.
- **Persistence and GC.** Each primary L writer peaked at one waiting observation. All 48 observations completed before the forwarding boundary in each L arm. No L drain contained a recorded GC collection. During L combined windows, 2–3 collections took 1.368–4.050 ms total. Allocation counters and GC timings cannot exclude transient contention during forwarding. They give no evidence of sustained writer backlog or collection pauses driving these particular long drains.
- **Coverage.** Across both diagnostic series, 55 arms carried 2,640 measured GETs and 40 supplemental reads. All 2,680 returned the expected result and persisted with per-arm unique dispatches. Another 440 requests warmed the fixtures. Direct reference reads are separate. No forwarding failure, loss or repeat send was observed. The prior 406-test and 21-test baselines remain historical. This investigation did not rerun those suites or independently repeat the privacy, cancellation, deadline, stress or five-cycle retention gates.

## Timer resolution and observer effects

The Windows Python 3.13.1 ProactorEventLoop reported a 0.0001 ms monotonic resolution. The performance counter uses QueryPerformanceCounter and process CPU uses GetProcessTimes. The local Python asyncio/windows_events.py implementation rounds positive IO completion port waits up to integral milliseconds with math.ceil before GetQueuedCompletionStatus. Clock resolution does not promise timely wake-ups. Idle periods lack the same network and database completion events as busy periods. OS scheduling, timer coalescing, CPU power state and background activity were not traced individually.

Across 400 bare 5 ms sleeps, the five run p95 excesses ranged from 9.622 to 10.943 ms. Across 400 sleeps with working-set sampling they ranged from 10.468 to 10.920 ms. No paired increase reached 2 ms. The sampler's own p95 work ranged from 0.266 to 0.377 ms. Bare 20 ms sleep p95 excess ranged from 9.371 to 15.665 ms. Late wake-ups occurred with neither SHIELD nor the writer active. The high-resolution clock can measure these delays even when it cannot prevent them.

**Instrumentation neutrality was not established.** In the first series adding detailed instrumentation to disabled arms coincided with recurring median and p95 client differences. A separate adjacent comparison alternated original and detailed runs within each capture state, giving both a 500 ms idle probe. The original received it before endpoint setup, the detailed arm immediately before warm-up. The detailed variant changes bookkeeping, GC observation, wrappers and warm-up accounting. The controls compare these harnesses as a whole. The sequence and OS state cannot be perfectly matched.

In that second series median latency crossed the original increase criterion in 4/5 disabled and 3/5 delayed comparisons. Disabled p95 crossed in 3/5. Lag crossed in 1/5 per state. Large differences in both directions prevent attributing all variability to the probe. Treat the phase observations as explanatory evidence. The original arm remains decisive. In particular, the detailed 2/5 result cannot clear the original 4/5 recurrence.

## Decision and options for owner review

The observed window effect is real. The combined measurement correctly includes delayed drain under the existing protocol. Its limitation is attribution to active forwarding when phase durations and timer opportunities differ. No faulty percentile calculation or conclusive synchronous runtime bottleneck was established.

1. Preserve the combined gate. Before another acceptance run, review a smaller test-only recorder using preallocated timestamp storage, a single split index and offline aggregation. Keep rich allocation and validation probes in separate diagnostic runs. Validate the smaller recorder against unchanged arms with balanced order. This has low runtime impact because it affects tests alone, but short-window variability may persist.
2. Add an independent, equal-duration timer reference and a matched supplemental-arrival control in a future diagnostic. Keep existing samples and thresholds intact. Extra probes can alter wake patterns, so run calibration separately. Windows scheduler tracing would add system access and measurement overhead and would need separate review.
3. Defer worker, timer, capacity and persistence changes. Altering sleep frequency, batching or moving validation off-loop would change scheduling, cancellation or privacy assumptions without evidence identifying a runtime fix. No runtime change or final matrix repeat was performed.

## Protocol and controls

The owner accepted the historical cleanup and the functional, regression and seeded results in their controlled scope. The [original failure](task-4.9.md), [4.8 correction](task-4.8.md), [initial worker experiment](batch-2.md) and [optimized repeat](task-4.6-reevaluation.md) remain separate. This investigation changes only opt-in test code and documentation. It neither runs nor replaces the final matrix.

Five diagnostic blocks each used the same corrected MovieBookingAPI original on loopback 9001 with dependency 9101, Uvicorn proxy, fresh HTTP client per arm, PostgreSQL registry and independent eight-slot writer. The GET plan comes from the demo's read-only build_plan with seed 17. Each arm ran eight warm-ups followed by 48 serial requests. Direct references were collected before each series. IDs, dispatches, method, empty body, exact target, status, response bytes, content type and persistence were checked. SHIELD retained the test profile for all demo GET templates except health, capacity 50 plus one active, a two-second age check and unchanged validation. No user data, booking, replay or runtime change was involved.

| Code | Diagnostic condition |
|---|---|
| B | Capture disabled, original arm |
| D | Original arm with 20 ms cooperative delay before actual processing |
| O | Disabled with phase instrumentation |
| L | Actual processing with the same delay and phase instrumentation |
| N | Actual processing without injected delay |
| T | Capture off with an in-memory timing token per local dispatch. One coroutine consumes each token with the same 20 ms sleep and zero-time yield. No payload or sanitizer. The combined window waits for these tokens. |
| X | Same as L plus eight additional serial reads immediately after the original 48. Its drain column includes supplemental forwarding. Excluded from threshold comparisons. |

The group order B/D, O/L, T/N, X rotates by one group per block, reversing within pairs in even blocks. B and D invoke the original arm function directly. O, L, T, N and X use the same live endpoint and equivalent request checks with phase counters. The diagnostic uses the approved breach function without treating diagnostic completion as an acceptance pass. The 2 ms combined p95 increase, three-of-five rule and all other approved thresholds remain unchanged.

### Phase definitions

- Idle measures a requested 500 ms before warm-up in the detailed harness. Warm spans the eight warm-up reads through SHIELD join. After each cycle telemetry drains, then 50 ms settling and explicit collection occur outside the measured window.
- Forward begins immediately before scheduling the request coroutine and ends when its final response checks return to the caller. Drain continues through SHIELD queue join and reconciliation. The combined series is the original continuous 5 ms probe across both intervals. Percentiles use all completed sleeps together. A boundary-crossing sleep belongs to its wake phase. A pending sleep at monitor cancellation produces no completed observation, following the original behavior. No completed outliers were trimmed.
- Tail records remaining writer join after the original window, including monitor handoff. A fresh probe there often has insufficient time to wake. Zero samples means unmeasured lag. A short drain with two wakes makes p95 equal to the larger one. Reported duration uses monotonic performance counters. Median uses the middle value or middle-pair mean. p95 and p99 use nearest rank. CPU uses process time divided by wall time, including the proxy, client, probes and local writer thread, excluding database and demo processes. Short phases can register zero CPU or noisy percentages due to accounting granularity.
- Samples measure elapsed sleep minus 5 ms, including scheduling and resumption. Each probe then samples memory using the existing Windows working-set helper. Its ctypes class construction and process query consume time outside the just-completed sleep, extending the next start interval. Detailed collection additionally records depths and timestamps, wraps synchronous calls and observes GC callbacks. Net allocated blocks include retained timing arrays and test dictionaries. They cannot identify allocation sites or prove a leak.
- The existing writer awaits a bounded queue, then dispatches one synchronous persistence call at a time to its existing executor. Queue wait is recorded at dequeue. Write time is measured in that worker and posted on completion. Neither measure isolates executor submission-to-start or callback lag. The consumer serially awaits its injected delay, checks age and validates and sanitizes synchronously, then yields with sleep(0). Delay is outside the synchronous cost timer. All checks remain active.

## Execution and preservation

Source tree digests for backend/app and demo app, common and deps, and both installed distribution lists matched the [Task 4.9 environment](task-4.9.md#environment-and-reproducibility). All four existing demo endpoints returned healthy identities. No application source, .env, dependency, primary database, migration or service configuration changes. PostgreSQL 16.13 was identity-checked at 127.0.0.1 port 64213 with the retained shadowapm_stage3_test database before testing and before successful shutdown. Per-test schemas came from the existing fixtures.

PowerShell from the ShadowAPM root. Initial status reported stopped (pg_ctl 3, helper exit 1). The first invocation by file occurred before the adjacent comparison was added and collected only test_scheduling. Select backend/tests/shield_scheduling.py::test_scheduling to reproduce that series alone now.

```powershell
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py status
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py start
.venv\Scripts\python.exe -B -c "from backend.tests import stage3_cluster as c
with c.psycopg.connect(dbname=c.NAME, **c.connection_options()) as db:
    c.verify(db)
    print(c.NAME, c.connection_options()['port'],db.info.server_version)"
foreach($portNumber in 9001,9101,9002,9102){Invoke-RestMethod "http://127.0.0.1:$portNumber/health"}
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no -s backend/tests/shield_scheduling.py
.venv\Scripts\python.exe -B -m backend.tests.shield_timer_probe
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no -s backend/tests/shield_scheduling.py::test_instrumentation
.venv\Scripts\python.exe -B -c "from backend.tests import stage3_cluster as c
with c.psycopg.connect(dbname=c.NAME, **c.connection_options()) as db:
    c.verify(db)
    print(c.NAME, c.connection_options()['port'],db.info.server_version)"
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py stop
git diff --check
git diff --cached --stat
git status --short --branch --untracked-files=all
```

The [scheduling test](../../../backend/tests/shield_scheduling.py) passed its functional and accounting assertions in 109.23 s and the separate adjacent check passed in 65.44 s, one test each, zero skips or failures. The [timer calibration](../../../backend/tests/shield_timer_probe.py) exited 0 with 1,200 observations. All three commands emitted the existing TestClient deprecation warning. Diagnostic assertions protect delivery and correctness while reporting all threshold flags separately. They do not turn the performance failure into an acceptance pass.

The following appendices preserve execution order and the per-phase measurements. A prefix A marks the second series. Original arms expose the original aggregate metrics only. No synthetic phase values were assigned to them.

### Timer calibration

Each row contains 80 consecutive sleeps with no requests or worker activity. Requested intervals, lag and sampler work are in ms. Only the RSS variant calls the original working-set function. The 20 ms variant measures isolated sleep behavior without the competing 5 ms probe. These diagnostic controls do not change the host clock.

| Trial | Target | RSS | Duration | CPU % | Median | p95 | p99 | Max | Work p95 | Net blocks |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 5 | no | 930.161 | 1.680 | 7.929 | 9.991 | 11.592 | 11.592 | 0.002 | 198 |
| 1 | 5 | yes | 923.263 | 1.692 | 7.518 | 10.476 | 15.392 | 15.392 | 0.361 | 2178 |
| 1 | 20 | no | 2040.726 | 0.000 | 4.706 | 13.350 | 16.197 | 16.197 | 0.002 | 184 |
| 2 | 20 | no | 2013.182 | 0.776 | 5.385 | 11.498 | 17.270 | 17.270 | 0.002 | 184 |
| 2 | 5 | yes | 937.804 | 1.666 | 7.551 | 10.537 | 18.699 | 18.699 | 0.340 | 2180 |
| 2 | 5 | no | 969.064 | 4.837 | 7.979 | 10.483 | 11.739 | 11.739 | 0.002 | 184 |
| 3 | 5 | no | 966.616 | 3.233 | 8.048 | 10.943 | 12.344 | 12.344 | 0.002 | 184 |
| 3 | 5 | yes | 1012.075 | 3.088 | 8.169 | 10.468 | 11.844 | 11.844 | 0.266 | 2178 |
| 3 | 20 | no | 2066.081 | 1.513 | 6.121 | 15.665 | 16.705 | 16.705 | 0.002 | 184 |
| 4 | 20 | no | 1922.692 | 0.000 | 1.843 | 9.371 | 16.419 | 16.419 | 0.002 | 184 |
| 4 | 5 | yes | 1000.726 | 3.123 | 7.886 | 10.681 | 13.321 | 13.321 | 0.377 | 2161 |
| 4 | 5 | no | 882.378 | 3.542 | 7.493 | 9.765 | 15.089 | 15.089 | 0.002 | 184 |
| 5 | 5 | no | 901.026 | 1.734 | 7.725 | 9.622 | 10.960 | 10.960 | 0.002 | 184 |
| 5 | 5 | yes | 1024.670 | 3.050 | 8.047 | 10.920 | 11.889 | 11.889 | 0.310 | 2176 |
| 5 | 20 | no | 1981.334 | 2.366 | 4.899 | 12.173 | 14.691 | 14.691 | 0.002 | 184 |

## All individual measurements

Time values are in milliseconds. CPU is percent of one logical core. Rows within each block follow execution order. A dash means no sample or inapplicable. B and D use the original unmodified arm. O, L, N, T and X include phase diagnostics.

| Run | Client median | p95 | Worst | Lag p95 | CPU % | Peak MiB | SHIELD peak | Writer peak | DB wait | Write | Rows |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1B | 16.994 | 23.470 | 24.331 | 3.652 | 77.562 | 107.880 | 0 | 1 | 31.798 | 195.676 | 48 |
| 1D | 17.505 | 23.936 | 24.430 | 8.954 | 58.075 | 108.060 | 9 | 1 | 33.706 | 217.645 | 48 |
| 1O | 22.556 | 32.872 | 42.219 | 4.775 | 84.034 | 108.090 | 0 | 1 | 41.146 | 280.564 | 48 |
| 1L | 17.707 | 23.656 | 25.233 | 8.310 | 62.288 | 108.150 | 8 | 1 | 34.666 | 218.785 | 48 |
| 1T | 29.302 | 40.053 | 41.904 | 4.602 | 82.089 | 108.200 | 0 | 1 | 55.081 | 343.101 | 48 |
| 1N | 17.721 | 24.144 | 31.006 | 3.838 | 81.795 | 108.200 | 1 | 1 | 34.526 | 220.140 | 48 |
| 1X | 21.638 | 34.342 | 38.802 | 5.579 | 77.559 | 108.220 | 3 | 1 | 44.669 | 319.092 | 56 |
| 2L | 31.021 | 42.865 | 50.704 | 5.630 | 75.613 | 108.240 | 1 | 1 | 56.864 | 343.246 | 48 |
| 2O | 21.228 | 27.574 | 29.725 | 4.438 | 76.819 | 108.240 | 0 | 1 | 39.300 | 249.746 | 48 |
| 2N | 22.349 | 28.317 | 28.873 | 4.950 | 76.709 | 108.250 | 1 | 1 | 37.710 | 265.676 | 48 |
| 2T | 16.765 | 23.089 | 24.112 | 7.660 | 72.785 | 108.250 | 0 | 1 | 32.530 | 198.453 | 48 |
| 2X | 18.666 | 26.462 | 33.692 | 7.694 | 66.782 | 108.270 | 6 | 1 | 41.128 | 252.219 | 56 |
| 2D | 20.763 | 23.781 | 26.333 | 7.355 | 63.666 | 108.460 | 6 | 1 | 34.558 | 226.815 | 48 |
| 2B | 24.472 | 33.036 | 33.230 | 4.627 | 80.859 | 110.300 | 0 | 1 | 43.189 | 254.338 | 48 |
| 3T | 16.860 | 23.611 | 23.959 | 8.316 | 66.604 | 110.300 | 0 | 1 | 31.493 | 210.094 | 48 |
| 3N | 21.670 | 28.823 | 29.945 | 4.679 | 80.533 | 110.300 | 1 | 1 | 40.312 | 252.721 | 48 |
| 3X | 22.040 | 31.520 | 139.277 | 6.359 | 75.321 | 110.310 | 1 | 1 | 47.141 | 318.599 | 56 |
| 3B | 16.756 | 23.229 | 24.245 | 3.461 | 73.928 | 110.310 | 0 | 1 | 32.851 | 200.437 | 48 |
| 3D | 16.994 | 23.678 | 26.374 | 8.735 | 64.937 | 110.240 | 8 | 1 | 32.685 | 209.476 | 48 |
| 3O | 25.578 | 34.755 | 35.825 | 5.901 | 83.595 | 110.240 | 0 | 1 | 48.701 | 276.330 | 48 |
| 3L | 21.192 | 30.065 | 30.269 | 5.737 | 86.898 | 110.240 | 1 | 1 | 37.960 | 282.479 | 48 |
| 4X | 30.175 | 42.666 | 44.870 | 6.353 | 78.219 | 110.240 | 2 | 1 | 57.712 | 361.450 | 56 |
| 4D | 27.124 | 37.949 | 40.776 | 4.698 | 70.002 | 110.240 | 2 | 1 | 52.835 | 303.520 | 48 |
| 4B | 16.873 | 22.607 | 23.172 | 3.398 | 72.316 | 110.240 | 0 | 1 | 32.221 | 204.668 | 48 |
| 4L | 21.179 | 43.355 | 46.143 | 5.213 | 78.281 | 110.240 | 3 | 1 | 39.724 | 265.005 | 48 |
| 4O | 22.142 | 29.788 | 31.286 | 3.872 | 78.302 | 110.240 | 0 | 1 | 37.097 | 264.199 | 48 |
| 4N | 22.449 | 28.199 | 33.428 | 4.781 | 73.090 | 110.240 | 1 | 1 | 39.336 | 259.354 | 48 |
| 4T | 16.868 | 22.497 | 23.970 | 8.509 | 58.577 | 110.240 | 0 | 1 | 31.003 | 198.815 | 48 |
| 5B | 20.601 | 28.024 | 30.388 | 4.145 | 80.598 | 110.240 | 0 | 1 | 36.691 | 237.638 | 48 |
| 5D | 21.124 | 24.646 | 27.959 | 6.851 | 69.833 | 110.240 | 5 | 1 | 37.671 | 234.882 | 48 |
| 5O | 17.408 | 23.811 | 26.148 | 3.469 | 81.903 | 110.240 | 0 | 1 | 32.466 | 214.156 | 48 |
| 5L | 17.408 | 23.549 | 25.054 | 7.532 | 64.315 | 110.240 | 9 | 1 | 32.936 | 200.264 | 48 |
| 5T | 21.519 | 28.683 | 31.108 | 5.239 | 73.237 | 110.240 | 0 | 1 | 38.332 | 247.323 | 48 |
| 5N | 21.932 | 28.223 | 30.108 | 4.224 | 81.018 | 110.240 | 1 | 1 | 40.526 | 242.751 | 48 |
| 5X | 18.279 | 24.569 | 24.867 | 7.748 | 65.827 | 108.000 | 9 | 1 | 39.344 | 245.608 | 56 |

### Paired differences and threshold flags

Second arm minus first. All comparisons use the original breach function. Instrumentation checks compare O against B and L against D. These flags describe sensitivity and do not constitute final acceptance decisions. Each pair has one settled sample so no five-cycle retained-memory decision is possible.

| Pair | Lag p95 Δ | CPU points Δ | Median Δ | Client p95 Δ | Flags |
|---|---|---|---|---|---|
| 1B → 1D | 5.302 | -19.488 | 0.511 | 0.466 | lag |
| 1O → 1L | 3.535 | -21.746 | -4.849 | -9.216 | lag |
| 1O → 1N | -0.938 | -2.239 | -4.835 | -8.728 | none |
| 1O → 1T | -0.173 | -1.945 | 6.746 | 7.181 | median, p95 |
| 1B → 1O | 1.124 | 6.472 | 5.562 | 9.402 | median, p95 |
| 1D → 1L | -0.644 | 4.213 | 0.202 | -0.279 | none |
| 2B → 2D | 2.728 | -17.193 | -3.709 | -9.255 | lag |
| 2O → 2L | 1.192 | -1.206 | 9.793 | 15.292 | median, p95 |
| 2O → 2N | 0.512 | -0.110 | 1.121 | 0.743 | none |
| 2O → 2T | 3.222 | -4.034 | -4.463 | -4.485 | lag |
| 2B → 2O | -0.189 | -4.040 | -3.244 | -5.463 | none |
| 2D → 2L | -1.725 | 11.947 | 10.258 | 19.084 | median, p95 |
| 3B → 3D | 5.274 | -8.991 | 0.238 | 0.449 | lag |
| 3O → 3L | -0.164 | 3.303 | -4.386 | -4.690 | none |
| 3O → 3N | -1.223 | -3.062 | -3.908 | -5.932 | none |
| 3O → 3T | 2.415 | -16.991 | -8.718 | -11.143 | lag |
| 3B → 3O | 2.441 | 9.667 | 8.823 | 11.525 | lag, median, p95 |
| 3D → 3L | -2.997 | 21.961 | 4.198 | 6.387 | median, p95, cpu |
| 4B → 4D | 1.299 | -2.315 | 10.251 | 15.342 | median, p95 |
| 4O → 4L | 1.340 | -0.021 | -0.962 | 13.567 | p95 |
| 4O → 4N | 0.909 | -5.211 | 0.308 | -1.589 | none |
| 4O → 4T | 4.636 | -19.725 | -5.273 | -7.291 | lag |
| 4B → 4O | 0.474 | 5.985 | 5.269 | 7.181 | median, p95 |
| 4D → 4L | 0.515 | 8.279 | -5.945 | 5.406 | none |
| 5B → 5D | 2.706 | -10.765 | 0.524 | -3.379 | lag |
| 5O → 5L | 4.064 | -17.589 | 0.001 | -0.262 | lag |
| 5O → 5N | 0.756 | -0.885 | 4.524 | 4.412 | median, p95 |
| 5O → 5T | 1.770 | -8.666 | 4.112 | 4.872 | median, p95 |
| 5B → 5O | -0.677 | 1.305 | -3.193 | -4.214 | none |
| 5D → 5L | 0.681 | -5.519 | -3.716 | -1.097 | none |

### Synchronous work and wake-ups

Times are p95 except wake frequency. Preparation includes candidate validation during projection. Admission measures the independent pre-queue check. Consumer candidate and output checks are nested in sanitization. Sleep excess measures actual wait minus 20 ms. Hz counts completed waits per combined second, including any periods with no backlog. Extra backlog counts supplemental requests launched with unfinished candidates.

| Run | Prepare | Admission | Sanitize | Candidate | Output | Wait excess median | Wait excess p95 | Hz | Extra backlog | Extra client p95 |
|---|---|---|---|---|---|---|---|---|---|---|
| 1O | 0.008 | — | 0.000 | — | — | — | — | 0.000 | — | — |
| 1L | 0.186 | 0.066 | 0.285 | 0.161 | 0.086 | 1.802 | 6.901 | 43.488 | — | — |
| 1T | 0.010 | — | 0.000 | — | — | 1.556 | 3.735 | 32.330 | — | — |
| 1N | 0.234 | 0.070 | 0.160 | 0.110 | 0.043 | — | — | 0.000 | — | — |
| 1X | 0.215 | 0.067 | 0.289 | 0.183 | 0.077 | 1.525 | 6.980 | 42.117 | 8 | 23.007 |
| 2L | 0.358 | 0.144 | 0.289 | 0.176 | 0.092 | 2.364 | 4.337 | 31.819 | — | — |
| 2O | 0.009 | — | 0.000 | — | — | — | — | 0.000 | — | — |
| 2N | 0.238 | 0.093 | 0.166 | 0.113 | 0.041 | — | — | 0.000 | — | — |
| 2T | 0.006 | — | 0.000 | — | — | 1.630 | 6.583 | 43.842 | — | — |
| 2X | 0.194 | 0.066 | 0.225 | 0.129 | 0.070 | 1.689 | 10.548 | 42.740 | 8 | 26.997 |
| 3T | 0.006 | — | 0.000 | — | — | 1.609 | 8.612 | 42.627 | — | — |
| 3N | 0.194 | 0.050 | 0.164 | 0.103 | 0.039 | — | — | 0.000 | — | — |
| 3X | 0.243 | 0.067 | 0.211 | 0.138 | 0.057 | 1.591 | 4.446 | 38.564 | 8 | 28.707 |
| 3O | 0.009 | — | 0.000 | — | — | — | — | 0.000 | — | — |
| 3L | 0.216 | 0.068 | 0.221 | 0.142 | 0.056 | 1.999 | 5.287 | 43.057 | — | — |
| 4X | 0.277 | 0.163 | 0.279 | 0.163 | 0.083 | 1.608 | 3.940 | 35.042 | 8 | 23.769 |
| 4L | 0.302 | 0.094 | 0.203 | 0.140 | 0.056 | 1.769 | 5.604 | 39.423 | — | — |
| 4O | 0.008 | — | 0.000 | — | — | — | — | 0.000 | — | — |
| 4N | 0.217 | 0.077 | 0.168 | 0.107 | 0.039 | — | — | 0.000 | — | — |
| 4T | 0.006 | — | 0.000 | — | — | 1.829 | 7.762 | 42.845 | — | — |
| 5O | 0.007 | — | 0.000 | — | — | — | — | 0.000 | — | — |
| 5L | 0.191 | 0.079 | 0.253 | 0.121 | 0.064 | 1.611 | 6.665 | 43.905 | — | — |
| 5T | 0.008 | — | 0.000 | — | — | 1.634 | 4.777 | 43.266 | — | — |
| 5N | 0.271 | 0.085 | 0.220 | 0.146 | 0.058 | — | — | 0.000 | — | — |
| 5X | 0.212 | 0.118 | 0.220 | 0.143 | 0.058 | 1.763 | 6.931 | 42.895 | 8 | 23.325 |

### Detailed phases

S/W gives sampled peak waiting depth for SHIELD and writer including boundaries, followed by end depths. The previous arm table uses exact submission peaks. A/C gives accepted and successfully processed candidates. Wakes counts 20 ms sleeps completed. DB gives completed writes, cumulative queue wait and cumulative persistence duration. Metrics accrue when counters advance and can span a boundary. GC gives collections and elapsed ms, followed by probe sleeps intersecting a GC interval. Blocks gives net CPython allocated block count change including the harness. Probe gives p95 sampler work immediately after wake.

#### Diagnostic block 1

| Run | Phase | Duration | n | Median | p95 | p99 | Max | CPU % | S/W peak→end | A/C | Wakes | DB count / wait / write | GC / ms / samples | Blocks | Probe |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1O | idle | 511.231 | 41 | 8.211 | 9.672 | 15.030 | 15.030 | 3.056 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 935 | 0.325 |
| 1O | warm | 212.957 | 28 | 2.219 | 5.027 | 6.915 | 6.915 | 95.383 | 0/4→0/0 | 0/0 | 0 | 8 / 245.981 / 149.305 | 1 / 2.085 / 1 | 962 | 0.254 |
| 1O | forward | 1152.730 | 155 | 1.981 | 4.775 | 6.973 | 7.395 | 84.040 | 0/1→0/0 | 0/0 | 0 | 48 / 41.146 / 280.564 | 2 / 1.949 / 2 | 4413 | 0.226 |
| 1O | drain | 0.079 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 2 | 0.000 |
| 1O | combined | 1152.809 | 155 | 1.981 | 4.775 | 6.973 | 7.395 | 84.034 | 0/1→0/0 | 0/0 | 0 | 48 / 41.146 / 280.564 | 2 / 1.949 / 2 | 4415 | 0.226 |
| 1O | tail | 0.191 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 10 | 0.000 |
| 1L | idle | 505.172 | 44 | 8.018 | 8.949 | 9.229 | 9.229 | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 1030 | 0.267 |
| 1L | warm | 215.160 | 28 | 2.307 | 4.552 | 8.405 | 8.405 | 94.406 | 1/4→0/0 | 8/8 | 8 | 8 / 234.342 / 141.836 | 1 / 0.938 / 1 | 1141 | 0.240 |
| 1L | forward | 902.501 | 135 | 1.255 | 3.358 | 4.669 | 8.290 | 74.446 | 8/0→8/0 | 48/39 | 39 | 48 / 34.666 / 218.785 | 2 / 1.368 / 2 | 4960 | 0.176 |
| 1L | drain | 201.249 | 17 | 8.204 | 9.828 | 9.828 | 9.828 | 7.764 | 8/0→0/0 | 0/9 | 9 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 221 | 0.357 |
| 1L | combined | 1103.750 | 152 | 1.398 | 8.310 | 9.135 | 9.828 | 62.288 | 8/0→0/0 | 48/48 | 48 | 48 / 34.666 / 218.785 | 2 / 1.368 / 2 | 5181 | 0.225 |
| 1L | tail | 0.264 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 20 | 0.000 |
| 1T | idle | 509.950 | 44 | 7.576 | 9.214 | 15.745 | 15.745 | 3.064 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 1002 | 0.299 |
| 1T | warm | 263.166 | 33 | 2.616 | 6.518 | 10.158 | 10.158 | 71.248 | 0/4→0/0 | 0/0 | 8 | 8 / 282.551 / 173.369 | 1 / 0.867 / 1 | 1126 | 0.232 |
| 1T | forward | 1478.722 | 194 | 2.235 | 4.602 | 8.728 | 12.283 | 82.419 | 0/1→0/0 | 0/0 | 47 | 48 / 55.081 / 343.101 | 2 / 2.206 / 2 | 5792 | 0.224 |
| 1T | drain | 5.945 | 1 | 3.655 | 3.655 | 3.655 | 3.655 | 0.000 | 0/0→0/0 | 0/0 | 1 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 9 | 0.210 |
| 1T | combined | 1484.667 | 195 | 2.244 | 4.602 | 8.728 | 12.283 | 82.089 | 0/1→0/0 | 0/0 | 48 | 48 / 55.081 / 343.101 | 2 / 2.206 / 2 | 5801 | 0.224 |
| 1T | tail | 0.434 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 21 | 0.000 |
| 1N | idle | 500.661 | 43 | 7.870 | 9.581 | 10.604 | 10.604 | 3.121 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 981 | 0.283 |
| 1N | warm | 187.703 | 25 | 2.209 | 3.884 | 3.884 | 3.884 | 91.567 | 0/4→0/0 | 8/8 | 0 | 8 / 239.920 / 134.668 | 1 / 0.861 / 1 | 1145 | 0.169 |
| 1N | forward | 935.931 | 136 | 1.338 | 3.838 | 6.958 | 8.896 | 81.804 | 0/1→0/0 | 48/48 | 0 | 48 / 34.526 / 220.140 | 2 / 1.457 / 2 | 4628 | 0.146 |
| 1N | drain | 0.096 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 3 | 0.000 |
| 1N | combined | 936.027 | 136 | 1.338 | 3.838 | 6.958 | 8.896 | 81.795 | 0/1→0/0 | 48/48 | 0 | 48 / 34.526 / 220.140 | 2 / 1.457 / 2 | 4631 | 0.146 |
| 1N | tail | 0.120 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 13 | 0.000 |
| 1X | idle | 512.225 | 38 | 7.780 | 11.262 | 11.709 | 11.709 | 6.101 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 863 | 0.337 |
| 1X | warm | 280.689 | 33 | 3.046 | 6.184 | 6.397 | 6.397 | 72.367 | 0/7→0/7 | 8/8 | 8 | 0 / 1.750 / 0.000 | 1 / 1.243 / 0 | 1455 | 0.255 |
| 1X | forward | 1116.835 | 152 | 1.706 | 4.932 | 7.683 | 10.966 | 81.144 | 1/1→1/0 | 48/46 | 46 | 48 / 39.551 / 283.857 | 2 / 1.745 / 2 | 5284 | 0.199 |
| 1X | drain | 212.800 | 29 | 1.368 | 8.674 | 8.883 | 8.883 | 58.741 | 3/0→0/0 | 8/10 | 10 | 8 / 5.118 / 35.235 | 1 / 1.441 / 1 | -991 | 0.285 |
| 1X | combined | 1329.635 | 181 | 1.674 | 5.579 | 8.883 | 10.966 | 77.559 | 3/1→0/0 | 56/56 | 56 | 56 / 44.669 / 319.092 | 3 / 3.186 / 3 | 4293 | 0.203 |
| 1X | tail | 0.345 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 17 | 0.000 |

#### Diagnostic block 2

| Run | Phase | Duration | n | Median | p95 | p99 | Max | CPU % | S/W peak→end | A/C | Wakes | DB count / wait / write | GC / ms / samples | Blocks | Probe |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2L | idle | 507.169 | 38 | 8.408 | 11.127 | 11.449 | 11.449 | 12.323 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 828 | 0.355 |
| 2L | warm | 248.773 | 31 | 2.842 | 6.155 | 6.350 | 6.350 | 81.651 | 0/4→0/0 | 8/8 | 8 | 8 / 266.409 / 171.522 | 1 / 1.210 / 1 | 1197 | 0.289 |
| 2L | forward | 1497.215 | 185 | 2.576 | 5.578 | 10.311 | 10.611 | 76.183 | 1/1→0/0 | 48/47 | 47 | 48 / 56.864 / 343.246 | 3 / 4.050 / 3 | 3674 | 0.291 |
| 2L | drain | 11.295 | 2 | 2.940 | 5.630 | 5.630 | 5.630 | 0.000 | 0/0→0/0 | 0/1 | 1 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 21 | 0.223 |
| 2L | combined | 1508.511 | 187 | 2.576 | 5.630 | 10.311 | 10.611 | 75.613 | 1/1→0/0 | 48/48 | 48 | 48 / 56.864 / 343.246 | 3 / 4.050 / 3 | 3695 | 0.291 |
| 2L | tail | 0.340 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 22 | 0.000 |
| 2O | idle | 505.713 | 41 | 7.220 | 10.828 | 22.407 | 22.407 | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 944 | 0.327 |
| 2O | warm | 216.084 | 27 | 2.419 | 5.959 | 9.344 | 9.344 | 86.772 | 0/4→0/0 | 0/0 | 0 | 8 / 279.042 / 156.534 | 1 / 1.182 / 1 | 900 | 0.201 |
| 2O | forward | 1037.281 | 146 | 1.624 | 4.438 | 7.086 | 8.182 | 76.823 | 0/1→0/0 | 0/0 | 0 | 48 / 39.300 / 249.746 | 2 / 1.338 / 2 | 4055 | 0.209 |
| 2O | drain | 0.062 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 2 | 0.000 |
| 2O | combined | 1037.343 | 146 | 1.624 | 4.438 | 7.086 | 8.182 | 76.819 | 0/1→0/0 | 0/0 | 0 | 48 / 39.300 / 249.746 | 2 / 1.338 / 2 | 4057 | 0.209 |
| 2O | tail | 0.124 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 12 | 0.000 |
| 2N | idle | 508.269 | 39 | 8.146 | 11.140 | 11.297 | 11.297 | 3.074 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 887 | 0.422 |
| 2N | warm | 244.344 | 30 | 2.537 | 6.548 | 9.924 | 9.924 | 89.525 | 0/4→0/0 | 8/8 | 0 | 8 / 286.393 / 179.389 | 1 / 0.896 / 1 | 1233 | 0.267 |
| 2N | forward | 1079.472 | 147 | 2.089 | 4.950 | 5.930 | 7.795 | 76.716 | 1/1→0/0 | 48/48 | 0 | 48 / 37.710 / 265.676 | 2 / 1.526 / 2 | 4876 | 0.182 |
| 2N | drain | 0.098 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 6 | 0.000 |
| 2N | combined | 1079.570 | 147 | 2.089 | 4.950 | 5.930 | 7.795 | 76.709 | 1/1→0/0 | 48/48 | 0 | 48 / 37.710 / 265.676 | 2 / 1.526 / 2 | 4882 | 0.182 |
| 2N | tail | 0.125 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 14 | 0.000 |
| 2T | idle | 512.455 | 47 | 5.130 | 11.114 | 11.234 | 11.234 | 3.049 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 1096 | 0.213 |
| 2T | warm | 194.517 | 27 | 1.739 | 5.511 | 6.263 | 6.263 | 64.262 | 0/4→0/0 | 0/0 | 8 | 8 / 252.305 / 136.652 | 1 / 0.898 / 1 | 951 | 0.149 |
| 2T | forward | 863.695 | 130 | 1.225 | 3.700 | 7.487 | 7.660 | 92.263 | 0/1→0/0 | 0/0 | 38 | 48 / 32.530 / 198.453 | 2 / 1.349 / 2 | 3641 | 0.131 |
| 2T | drain | 231.136 | 21 | 5.461 | 9.669 | 9.717 | 9.717 | 0.000 | 0/0→0/0 | 0/0 | 10 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 362 | 0.181 |
| 2T | combined | 1094.831 | 151 | 1.450 | 7.660 | 9.669 | 9.717 | 72.785 | 0/1→0/0 | 0/0 | 48 | 48 / 32.530 / 198.453 | 2 / 1.349 / 2 | 4003 | 0.176 |
| 2T | tail | 0.339 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 22 | 0.000 |
| 2X | idle | 501.173 | 44 | 8.228 | 9.257 | 10.994 | 10.994 | 9.353 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 1017 | 0.209 |
| 2X | warm | 200.139 | 27 | 2.096 | 5.256 | 9.810 | 9.810 | 78.071 | 1/3→0/0 | 8/8 | 8 | 8 / 228.159 / 131.660 | 1 / 0.753 / 1 | 1182 | 0.184 |
| 2X | forward | 968.544 | 144 | 1.182 | 3.647 | 6.372 | 8.272 | 75.823 | 6/1→5/0 | 48/42 | 42 | 48 / 35.343 / 212.339 | 2 / 1.458 / 2 | 5135 | 0.131 |
| 2X | drain | 341.699 | 37 | 2.506 | 10.799 | 11.494 | 11.494 | 41.155 | 6/0→0/0 | 8/14 | 14 | 8 / 5.785 / 39.880 | 1 / 0.897 / 1 | -908 | 0.245 |
| 2X | combined | 1310.243 | 181 | 1.317 | 7.694 | 10.799 | 11.494 | 66.782 | 6/1→0/0 | 56/56 | 56 | 56 / 41.128 / 252.219 | 3 / 2.355 / 3 | 4227 | 0.148 |
| 2X | tail | 0.248 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 22 | 0.000 |

#### Diagnostic block 3

| Run | Phase | Duration | n | Median | p95 | p99 | Max | CPU % | S/W peak→end | A/C | Wakes | DB count / wait / write | GC / ms / samples | Blocks | Probe |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 3T | idle | 505.094 | 46 | 5.524 | 10.144 | 13.976 | 13.976 | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 1012 | 0.191 |
| 3T | warm | 305.443 | 28 | 1.220 | 9.809 | 107.826 | 107.826 | 46.040 | 0/4→0/0 | 0/0 | 8 | 8 / 244.963 / 125.744 | 1 / 0.987 / 1 | 942 | 0.166 |
| 3T | forward | 878.430 | 132 | 1.085 | 3.722 | 8.024 | 8.281 | 85.380 | 0/0→0/0 | 0/0 | 39 | 48 / 31.493 / 210.094 | 2 / 1.761 / 2 | 3743 | 0.133 |
| 3T | drain | 247.624 | 20 | 7.579 | 10.618 | 10.841 | 10.841 | 0.000 | 0/0→0/0 | 0/0 | 9 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 318 | 0.262 |
| 3T | combined | 1126.054 | 152 | 1.392 | 8.316 | 10.618 | 10.841 | 66.604 | 0/0→0/0 | 0/0 | 48 | 48 / 31.493 / 210.094 | 2 / 1.761 / 2 | 4061 | 0.238 |
| 3T | tail | 0.354 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 21 | 0.000 |
| 3N | idle | 512.482 | 40 | 7.408 | 10.724 | 11.019 | 11.019 | 6.098 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 906 | 0.429 |
| 3N | warm | 231.183 | 29 | 2.397 | 5.198 | 5.466 | 5.466 | 67.587 | 0/3→0/0 | 8/8 | 0 | 8 / 260.024 / 169.384 | 1 / 1.141 / 1 | 1207 | 0.229 |
| 3N | forward | 1105.786 | 148 | 1.998 | 4.679 | 5.914 | 6.267 | 80.542 | 0/1→0/0 | 48/48 | 0 | 48 / 40.312 / 252.721 | 2 / 1.500 / 2 | 4806 | 0.201 |
| 3N | drain | 0.124 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 2 | 0.000 |
| 3N | combined | 1105.910 | 148 | 1.998 | 4.679 | 5.914 | 6.267 | 80.533 | 0/1→0/0 | 48/48 | 0 | 48 / 40.312 / 252.721 | 2 / 1.500 / 2 | 4808 | 0.201 |
| 3N | tail | 0.128 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 10 | 0.000 |
| 3X | idle | 508.203 | 40 | 7.925 | 10.114 | 10.816 | 10.816 | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 941 | 0.385 |
| 3X | warm | 249.294 | 31 | 1.706 | 7.334 | 13.932 | 13.932 | 81.480 | 0/4→0/0 | 8/8 | 8 | 8 / 263.029 / 164.918 | 1 / 1.261 / 1 | 1250 | 0.238 |
| 3X | forward | 1248.124 | 165 | 1.994 | 6.587 | 10.871 | 10.879 | 75.113 | 1/1→0/0 | 48/47 | 47 | 48 / 40.819 / 274.569 | 2 / 1.696 / 2 | 5559 | 0.224 |
| 3X | drain | 204.000 | 28 | 1.906 | 5.032 | 5.892 | 5.892 | 76.593 | 1/0→0/0 | 8/9 | 9 | 8 / 6.323 / 44.031 | 1 / 0.891 / 1 | -1068 | 0.186 |
| 3X | combined | 1452.124 | 193 | 1.970 | 6.359 | 10.871 | 10.879 | 75.321 | 1/1→0/0 | 56/56 | 56 | 56 / 47.141 / 318.599 | 3 / 2.586 / 3 | 4491 | 0.224 |
| 3X | tail | 0.177 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 21 | 0.000 |
| 3O | idle | 510.614 | 45 | 5.471 | 10.481 | 12.730 | 12.730 | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 1022 | 0.272 |
| 3O | warm | 159.445 | 23 | 1.252 | 4.626 | 7.829 | 7.829 | 97.996 | 0/3→0/0 | 0/0 | 0 | 8 / 204.497 / 114.215 | 1 / 0.764 / 1 | 933 | 0.140 |
| 3O | forward | 1158.759 | 156 | 2.087 | 5.901 | 9.033 | 9.695 | 83.602 | 0/1→0/0 | 0/0 | 0 | 48 / 48.701 / 276.330 | 2 / 1.562 / 2 | 4557 | 0.192 |
| 3O | drain | 0.098 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 2 | 0.000 |
| 3O | combined | 1158.857 | 156 | 2.087 | 5.901 | 9.033 | 9.695 | 83.595 | 0/1→0/0 | 0/0 | 0 | 48 / 48.701 / 276.330 | 2 / 1.562 / 2 | 4559 | 0.192 |
| 3O | tail | 0.203 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 9 | 0.000 |
| 3L | idle | 504.816 | 39 | 7.780 | 14.096 | 21.310 | 21.310 | 3.095 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 896 | 0.355 |
| 3L | warm | 242.414 | 30 | 2.730 | 6.101 | 7.901 | 7.901 | 103.129 | 1/4→0/0 | 8/8 | 8 | 8 / 262.510 / 165.432 | 1 / 1.470 / 1 | 1253 | 0.321 |
| 3L | forward | 1098.229 | 149 | 1.836 | 5.737 | 7.727 | 8.102 | 88.210 | 1/1→0/0 | 48/47 | 47 | 48 / 37.960 / 282.479 | 2 / 2.759 / 2 | 4868 | 0.173 |
| 3L | drain | 16.585 | 2 | 4.831 | 5.408 | 5.408 | 5.408 | 0.000 | 0/0→0/0 | 0/1 | 1 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 32 | 0.235 |
| 3L | combined | 1114.814 | 151 | 1.845 | 5.737 | 7.727 | 8.102 | 86.898 | 1/1→0/0 | 48/48 | 48 | 48 / 37.960 / 282.479 | 2 / 2.759 / 2 | 4900 | 0.175 |
| 3L | tail | 0.212 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 20 | 0.000 |

#### Diagnostic block 4

| Run | Phase | Duration | n | Median | p95 | p99 | Max | CPU % | S/W peak→end | A/C | Wakes | DB count / wait / write | GC / ms / samples | Blocks | Probe |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4X | idle | 502.003 | 39 | 7.666 | 10.885 | 11.394 | 11.394 | 3.113 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 860 | 0.318 |
| 4X | warm | 257.458 | 33 | 2.142 | 5.860 | 11.365 | 11.365 | 66.759 | 0/3→0/0 | 8/8 | 8 | 8 / 279.314 / 174.973 | 1 / 2.468 / 1 | 1178 | 0.243 |
| 4X | forward | 1395.184 | 180 | 2.174 | 5.677 | 8.286 | 8.467 | 79.515 | 1/1→1/0 | 48/46 | 46 | 47 / 52.187 / 315.752 | 3 / 3.181 / 2 | 3736 | 0.248 |
| 4X | drain | 202.893 | 29 | 1.086 | 7.337 | 8.718 | 8.718 | 69.310 | 2/0→0/0 | 8/10 | 10 | 9 / 5.525 / 45.698 | 0 / 0.000 / 0 | 1240 | 0.209 |
| 4X | combined | 1598.077 | 209 | 1.994 | 6.353 | 8.286 | 8.718 | 78.219 | 2/1→0/0 | 56/56 | 56 | 56 / 57.712 / 361.450 | 3 / 3.181 / 2 | 4976 | 0.239 |
| 4X | tail | 0.496 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 20 | 0.000 |
| 4L | idle | 512.955 | 38 | 8.258 | 11.115 | 12.054 | 12.054 | 3.046 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 855 | 0.488 |
| 4L | warm | 225.401 | 28 | 2.518 | 6.287 | 7.185 | 7.185 | 76.253 | 1/3→0/0 | 8/8 | 8 | 8 / 256.486 / 155.567 | 1 / 0.977 / 0 | 1248 | 0.423 |
| 4L | forward | 1150.147 | 157 | 1.815 | 5.073 | 8.712 | 12.331 | 81.511 | 2/1→2/0 | 48/45 | 45 | 48 / 39.724 / 265.005 | 2 / 1.984 / 2 | 5004 | 0.227 |
| 4L | drain | 67.425 | 8 | 3.675 | 5.936 | 5.936 | 5.936 | 23.174 | 2/0→0/0 | 0/3 | 3 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 105 | 0.190 |
| 4L | combined | 1217.571 | 165 | 1.829 | 5.213 | 8.712 | 12.331 | 78.281 | 2/1→0/0 | 48/48 | 48 | 48 / 39.724 / 265.005 | 2 / 1.984 / 2 | 5109 | 0.226 |
| 4L | tail | 0.186 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 18 | 0.000 |
| 4O | idle | 502.895 | 42 | 6.835 | 10.691 | 12.491 | 12.491 | 3.107 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 977 | 0.486 |
| 4O | warm | 227.633 | 28 | 2.182 | 5.476 | 13.659 | 13.659 | 75.505 | 0/3→0/0 | 0/0 | 0 | 8 / 288.427 / 161.471 | 1 / 1.770 / 1 | 1081 | 0.301 |
| 4O | forward | 1037.572 | 149 | 1.463 | 3.872 | 5.308 | 5.358 | 78.308 | 0/1→0/0 | 0/0 | 0 | 48 / 37.097 / 264.199 | 2 / 1.843 / 2 | 4057 | 0.186 |
| 4O | drain | 0.080 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 4 | 0.000 |
| 4O | combined | 1037.652 | 149 | 1.463 | 3.872 | 5.308 | 5.358 | 78.302 | 0/1→0/0 | 0/0 | 0 | 48 / 37.097 / 264.199 | 2 / 1.843 / 2 | 4061 | 0.186 |
| 4O | tail | 0.124 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 14 | 0.000 |
| 4N | idle | 512.057 | 40 | 7.988 | 10.690 | 15.453 | 15.453 | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 898 | 0.346 |
| 4N | warm | 206.472 | 27 | 1.934 | 4.643 | 5.112 | 5.112 | 83.244 | 0/3→0/0 | 8/8 | 0 | 8 / 253.577 / 150.343 | 1 / 1.000 / 1 | 1128 | 0.202 |
| 4N | forward | 1068.698 | 145 | 1.917 | 4.781 | 7.679 | 7.967 | 73.103 | 0/1→0/0 | 48/48 | 0 | 48 / 39.336 / 259.354 | 2 / 1.405 / 2 | 4995 | 0.187 |
| 4N | drain | 0.185 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 3 | 0.000 |
| 4N | combined | 1068.883 | 145 | 1.917 | 4.781 | 7.679 | 7.967 | 73.090 | 0/1→0/0 | 48/48 | 0 | 48 / 39.336 / 259.354 | 2 / 1.405 / 2 | 4998 | 0.187 |
| 4N | tail | 0.159 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 13 | 0.000 |
| 4T | idle | 502.468 | 45 | 6.545 | 11.300 | 11.446 | 11.446 | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 1059 | 0.297 |
| 4T | warm | 196.503 | 27 | 1.589 | 6.265 | 8.192 | 8.192 | 79.515 | 0/4→0/0 | 0/0 | 8 | 8 / 214.203 / 120.485 | 1 / 0.896 / 1 | 947 | 0.192 |
| 4T | forward | 858.727 | 129 | 1.301 | 3.376 | 6.397 | 7.217 | 76.421 | 0/1→0/0 | 0/0 | 38 | 48 / 31.003 / 198.815 | 2 / 1.642 / 2 | 3694 | 0.124 |
| 4T | drain | 261.590 | 20 | 7.733 | 10.754 | 10.884 | 10.884 | 0.000 | 0/0→0/0 | 0/0 | 10 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 391 | 0.406 |
| 4T | combined | 1120.317 | 149 | 1.534 | 8.509 | 10.754 | 10.884 | 58.577 | 0/1→0/0 | 0/0 | 48 | 48 / 31.003 / 198.815 | 2 / 1.642 / 2 | 4085 | 0.263 |
| 4T | tail | 0.378 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 22 | 0.000 |

#### Diagnostic block 5

| Run | Phase | Duration | n | Median | p95 | p99 | Max | CPU % | S/W peak→end | A/C | Wakes | DB count / wait / write | GC / ms / samples | Blocks | Probe |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5O | idle | 515.467 | 45 | 5.360 | 10.714 | 11.012 | 11.012 | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 1048 | 0.229 |
| 5O | warm | 202.324 | 27 | 1.925 | 7.657 | 8.228 | 8.228 | 100.396 | 0/3→0/0 | 0/0 | 0 | 8 / 220.713 / 139.365 | 1 / 1.211 / 1 | 831 | 0.162 |
| 5O | forward | 896.579 | 134 | 1.183 | 3.469 | 7.429 | 7.919 | 81.909 | 0/1→0/0 | 0/0 | 0 | 48 / 32.466 / 214.156 | 2 / 1.380 / 2 | 3884 | 0.145 |
| 5O | drain | 0.056 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 2 | 0.000 |
| 5O | combined | 896.636 | 134 | 1.183 | 3.469 | 7.429 | 7.919 | 81.903 | 0/1→0/0 | 0/0 | 0 | 48 / 32.466 / 214.156 | 2 / 1.380 / 2 | 3886 | 0.145 |
| 5O | tail | 0.133 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 12 | 0.000 |
| 5L | idle | 510.366 | 46 | 5.479 | 10.901 | 11.482 | 11.482 | 3.062 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 1079 | 0.209 |
| 5L | warm | 190.531 | 26 | 1.582 | 5.599 | 8.752 | 8.752 | 82.008 | 1/4→0/0 | 8/8 | 8 | 8 / 238.604 / 123.925 | 1 / 0.850 / 1 | 1019 | 0.139 |
| 5L | forward | 886.085 | 136 | 0.984 | 3.570 | 4.403 | 7.532 | 79.352 | 9/1→8/0 | 48/39 | 39 | 48 / 32.936 / 200.264 | 2 / 1.871 / 2 | 4666 | 0.155 |
| 5L | drain | 207.174 | 20 | 6.079 | 8.975 | 10.220 | 10.220 | 0.000 | 8/0→0/0 | 0/9 | 9 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 393 | 0.308 |
| 5L | combined | 1093.259 | 156 | 1.134 | 7.532 | 8.975 | 10.220 | 64.315 | 9/1→0/0 | 48/48 | 48 | 48 / 32.936 / 200.264 | 2 / 1.871 / 2 | 5059 | 0.227 |
| 5L | tail | 0.158 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 19 | 0.000 |
| 5T | idle | 500.875 | 43 | 6.627 | 10.727 | 11.030 | 11.030 | 6.239 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 977 | 0.332 |
| 5T | warm | 218.274 | 29 | 2.175 | 4.458 | 4.575 | 4.575 | 93.060 | 0/4→0/0 | 0/0 | 8 | 8 / 266.973 / 152.527 | 1 / 1.412 / 1 | 1019 | 0.184 |
| 5T | forward | 1007.901 | 142 | 1.531 | 4.564 | 6.526 | 7.756 | 80.613 | 0/1→0/0 | 0/0 | 43 | 48 / 38.332 / 247.323 | 2 / 1.612 / 2 | 4472 | 0.191 |
| 5T | drain | 101.506 | 10 | 4.769 | 11.292 | 11.292 | 11.292 | 0.000 | 0/0→0/0 | 0/0 | 5 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 123 | 0.180 |
| 5T | combined | 1109.407 | 152 | 1.696 | 5.239 | 8.889 | 11.292 | 73.237 | 0/1→0/0 | 0/0 | 48 | 48 / 38.332 / 247.323 | 2 / 1.612 / 2 | 4595 | 0.191 |
| 5T | tail | 0.271 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 21 | 0.000 |
| 5N | idle | 502.469 | 42 | 6.964 | 10.319 | 10.963 | 10.963 | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 962 | 0.273 |
| 5N | warm | 220.205 | 27 | 2.703 | 5.078 | 6.571 | 6.571 | 99.339 | 1/4→0/0 | 8/8 | 0 | 8 / 286.964 / 164.015 | 1 / 1.172 / 1 | 1156 | 0.237 |
| 5N | forward | 1041.344 | 143 | 1.979 | 4.224 | 8.387 | 8.896 | 81.025 | 0/1→0/0 | 48/48 | 0 | 48 / 40.526 / 242.751 | 2 / 1.594 / 2 | 4886 | 0.169 |
| 5N | drain | 0.091 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 2 | 0.000 |
| 5N | combined | 1041.435 | 143 | 1.979 | 4.224 | 8.387 | 8.896 | 81.018 | 0/1→0/0 | 48/48 | 0 | 48 / 40.526 / 242.751 | 2 / 1.594 / 2 | 4888 | 0.169 |
| 5N | tail | 0.120 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 11 | 0.000 |
| 5X | idle | 513.250 | 45 | 5.680 | 10.620 | 11.056 | 11.056 | 6.089 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 1045 | 0.223 |
| 5X | warm | 208.958 | 29 | 1.845 | 5.842 | 5.996 | 5.996 | 82.253 | 1/4→0/0 | 8/8 | 8 | 8 / 269.554 / 140.506 | 1 / 1.230 / 1 | 1123 | 0.156 |
| 5X | forward | 930.848 | 138 | 1.245 | 3.901 | 4.268 | 4.836 | 78.893 | 7/1→7/0 | 48/40 | 40 | 48 / 33.786 / 213.838 | 2 / 1.538 / 2 | 4682 | 0.191 |
| 5X | drain | 374.661 | 38 | 2.914 | 18.318 | 22.489 | 22.489 | 33.363 | 8/0→0/0 | 8/16 | 16 | 8 / 5.559 / 31.770 | 1 / 0.731 / 1 | -732 | 0.333 |
| 5X | combined | 1305.509 | 176 | 1.428 | 7.748 | 18.318 | 22.489 | 65.827 | 8/1→0/0 | 56/56 | 56 | 56 / 39.344 / 245.608 | 3 / 2.269 / 3 | 3950 | 0.208 |
| 5X | tail | 0.402 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 20 | 0.000 |

## Adjacent instrumentation check measurements

Time values are in milliseconds. CPU is percent of one logical core. Rows within each block follow execution order. A dash means no sample or inapplicable. B and D use the original unmodified arm. O, L, N, T and X include phase diagnostics.

| Run | Client median | p95 | Worst | Lag p95 | CPU % | Peak MiB | SHIELD peak | Writer peak | DB wait | Write | Rows |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A1B | 17.467 | 23.930 | 25.103 | 3.660 | 87.690 | 107.650 | 0 | 1 | 34.261 | 203.033 | 48 |
| A1O | 21.728 | 29.768 | 30.418 | 5.130 | 77.290 | 107.750 | 0 | 1 | 40.391 | 234.654 | 48 |
| A1L | 22.839 | 29.769 | 30.816 | 5.107 | 87.032 | 107.860 | 2 | 1 | 46.147 | 250.590 | 48 |
| A1D | 17.653 | 28.836 | 29.696 | 7.129 | 69.464 | 108.020 | 8 | 1 | 35.745 | 208.980 | 48 |
| A2D | 17.371 | 23.884 | 34.656 | 8.521 | 56.878 | 108.130 | 8 | 1 | 32.817 | 195.284 | 48 |
| A2L | 22.449 | 31.427 | 33.330 | 5.561 | 74.025 | 108.140 | 1 | 1 | 44.791 | 267.572 | 48 |
| A2O | 17.535 | 23.903 | 23.997 | 3.771 | 75.304 | 108.160 | 0 | 1 | 36.361 | 211.169 | 48 |
| A2B | 17.170 | 22.754 | 28.463 | 3.436 | 80.718 | 108.160 | 0 | 1 | 35.426 | 216.771 | 48 |
| A3B | 18.458 | 34.965 | 37.432 | 4.446 | 83.752 | 108.180 | 0 | 1 | 40.964 | 247.441 | 48 |
| A3O | 22.415 | 30.375 | 39.416 | 5.521 | 74.950 | 108.180 | 0 | 1 | 43.871 | 272.009 | 48 |
| A3L | 18.510 | 24.044 | 24.457 | 8.452 | 69.436 | 108.210 | 6 | 1 | 34.353 | 215.991 | 48 |
| A3D | 25.317 | 36.545 | 38.174 | 5.401 | 76.683 | 108.210 | 3 | 1 | 44.815 | 259.039 | 48 |
| A4D | 27.403 | 39.847 | 57.458 | 5.815 | 78.905 | 108.220 | 2 | 1 | 55.569 | 305.319 | 48 |
| A4L | 18.236 | 23.955 | 24.115 | 7.617 | 66.590 | 110.050 | 6 | 1 | 35.669 | 224.854 | 48 |
| A4O | 21.996 | 28.961 | 33.472 | 4.008 | 66.011 | 110.050 | 0 | 1 | 40.893 | 245.905 | 48 |
| A4B | 19.583 | 24.312 | 28.057 | 4.441 | 75.557 | 110.050 | 0 | 1 | 37.504 | 228.060 | 48 |
| A5B | 16.930 | 22.864 | 24.504 | 3.702 | 83.340 | 110.050 | 0 | 1 | 32.541 | 196.395 | 48 |
| A5O | 30.299 | 40.822 | 48.879 | 6.345 | 77.270 | 110.050 | 0 | 1 | 58.427 | 342.256 | 48 |
| A5L | 25.914 | 36.412 | 40.441 | 5.893 | 81.462 | 110.010 | 1 | 1 | 47.463 | 302.185 | 48 |
| A5D | 20.795 | 24.313 | 28.863 | 5.762 | 69.646 | 110.010 | 5 | 1 | 38.226 | 223.665 | 48 |

### Paired differences and threshold flags

Second arm minus first. All comparisons use the original breach function. Instrumentation checks compare O against B and L against D. These flags describe sensitivity and do not constitute final acceptance decisions. Each pair has one settled sample so no five-cycle retained-memory decision is possible.

| Pair | Lag p95 Δ | CPU points Δ | Median Δ | Client p95 Δ | Flags |
|---|---|---|---|---|---|
| A1B → A1O | 1.470 | -10.401 | 4.261 | 5.837 | median, p95 |
| A1D → A1L | -2.022 | 17.568 | 5.187 | 0.933 | median, cpu |
| A2D → A2L | -2.959 | 17.147 | 5.079 | 7.543 | median, p95, cpu |
| A2B → A2O | 0.334 | -5.414 | 0.365 | 1.149 | none |
| A3B → A3O | 1.075 | -8.801 | 3.957 | -4.590 | median |
| A3D → A3L | 3.051 | -7.247 | -6.808 | -12.500 | lag |
| A4D → A4L | 1.802 | -12.315 | -9.167 | -15.892 | none |
| A4B → A4O | -0.433 | -9.546 | 2.412 | 4.649 | median, p95 |
| A5B → A5O | 2.643 | -6.069 | 13.370 | 17.958 | lag, median, p95 |
| A5D → A5L | 0.131 | 11.817 | 5.119 | 12.099 | median, p95 |

### Synchronous work and wake-ups

Times are p95 except wake frequency. Preparation includes candidate validation during projection. Admission measures the independent pre-queue check. Consumer candidate and output checks are nested in sanitization. Sleep excess measures actual wait minus 20 ms. Hz counts completed waits per combined second, including any periods with no backlog. Extra backlog counts supplemental requests launched with unfinished candidates.

| Run | Prepare | Admission | Sanitize | Candidate | Output | Wait excess median | Wait excess p95 | Hz | Extra backlog | Extra client p95 |
|---|---|---|---|---|---|---|---|---|---|---|
| A1O | 0.009 | — | 0.000 | — | — | — | — | 0.000 | — | — |
| A1L | 0.273 | 0.071 | 0.201 | 0.131 | 0.053 | 1.972 | 3.446 | 41.775 | — | — |
| A2L | 0.294 | 0.064 | 0.216 | 0.124 | 0.057 | 1.847 | 5.178 | 41.346 | — | — |
| A2O | 0.006 | — | 0.000 | — | — | — | — | 0.000 | — | — |
| A3O | 0.010 | — | 0.000 | — | — | — | — | 0.000 | — | — |
| A3L | 0.255 | 0.079 | 0.251 | 0.159 | 0.082 | 1.515 | 7.580 | 43.532 | — | — |
| A4L | 0.237 | 0.052 | 0.242 | 0.158 | 0.066 | 1.625 | 6.665 | 43.524 | — | — |
| A4O | 0.008 | — | 0.000 | — | — | — | — | 0.000 | — | — |
| A5O | 0.011 | — | 0.000 | — | — | — | — | 0.000 | — | — |
| A5L | 0.237 | 0.083 | 0.345 | 0.175 | 0.126 | 1.850 | 5.184 | 36.802 | — | — |

### Detailed phases

S/W gives sampled peak waiting depth for SHIELD and writer including boundaries, followed by end depths. The previous arm table uses exact submission peaks. A/C gives accepted and successfully processed candidates. Wakes counts 20 ms sleeps completed. DB gives completed writes, cumulative queue wait and cumulative persistence duration. Metrics accrue when counters advance and can span a boundary. GC gives collections and elapsed ms, followed by probe sleeps intersecting a GC interval. Blocks gives net CPython allocated block count change including the harness. Probe gives p95 sampler work immediately after wake.

#### Adjacent block 1

| Run | Phase | Duration | n | Median | p95 | p99 | Max | CPU % | S/W peak→end | A/C | Wakes | DB count / wait / write | GC / ms / samples | Blocks | Probe |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A1O | idle | 508.546 | 40 | 8.069 | 10.994 | 15.059 | 15.059 | 6.145 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 913 | 0.256 |
| A1O | warm | 231.893 | 28 | 2.764 | 6.434 | 9.975 | 9.975 | 94.332 | 0/3→0/0 | 0/0 | 0 | 8 / 248.600 / 157.705 | 1 / 1.084 / 1 | 1107 | 0.287 |
| A1O | forward | 1030.952 | 143 | 1.660 | 5.130 | 9.146 | 9.369 | 77.295 | 0/1→0/0 | 0/0 | 0 | 48 / 40.391 / 234.654 | 2 / 1.672 / 2 | 4469 | 0.180 |
| A1O | drain | 0.072 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 4 | 0.000 |
| A1O | combined | 1031.023 | 143 | 1.660 | 5.130 | 9.146 | 9.369 | 77.290 | 0/1→0/0 | 0/0 | 0 | 48 / 40.391 / 234.654 | 2 / 1.672 / 2 | 4473 | 0.180 |
| A1O | tail | 0.125 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 14 | 0.000 |
| A1L | idle | 509.986 | 40 | 8.557 | 10.796 | 11.369 | 11.369 | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 908 | 0.290 |
| A1L | warm | 236.391 | 31 | 2.181 | 5.787 | 8.246 | 8.246 | 85.928 | 1/4→0/0 | 8/8 | 8 | 8 / 282.343 / 160.468 | 1 / 1.322 / 1 | 1159 | 0.234 |
| A1L | forward | 1108.185 | 149 | 2.014 | 4.547 | 7.001 | 7.512 | 90.238 | 2/1→1/0 | 48/46 | 46 | 48 / 46.147 / 250.590 | 2 / 1.566 / 2 | 5449 | 0.208 |
| A1L | drain | 40.815 | 4 | 5.591 | 8.001 | 8.001 | 8.001 | 0.000 | 1/0→0/0 | 0/2 | 2 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | -77 | 0.216 |
| A1L | combined | 1149.000 | 153 | 2.063 | 5.107 | 7.512 | 8.001 | 87.032 | 2/1→0/0 | 48/48 | 48 | 48 / 46.147 / 250.590 | 2 / 1.566 / 2 | 5372 | 0.216 |
| A1L | tail | 0.205 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 18 | 0.000 |

#### Adjacent block 2

| Run | Phase | Duration | n | Median | p95 | p99 | Max | CPU % | S/W peak→end | A/C | Wakes | DB count / wait / write | GC / ms / samples | Blocks | Probe |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A2L | idle | 503.187 | 41 | 8.126 | 9.143 | 15.595 | 15.595 | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 920 | 0.419 |
| A2L | warm | 256.879 | 30 | 3.271 | 6.682 | 7.626 | 7.626 | 79.074 | 1/4→0/0 | 8/8 | 8 | 8 / 267.288 / 168.287 | 1 / 1.524 / 1 | 1246 | 0.277 |
| A2L | forward | 1125.170 | 154 | 1.762 | 4.296 | 6.890 | 7.904 | 74.989 | 1/1→1/0 | 48/46 | 46 | 48 / 44.791 / 267.572 | 2 / 1.800 / 2 | 5062 | 0.181 |
| A2L | drain | 35.758 | 4 | 4.488 | 7.519 | 7.519 | 7.519 | 43.696 | 1/0→0/0 | 0/2 | 2 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 71 | 0.180 |
| A2L | combined | 1160.928 | 158 | 1.790 | 5.561 | 7.519 | 7.904 | 74.025 | 1/1→0/0 | 48/48 | 48 | 48 / 44.791 / 267.572 | 2 / 1.800 / 2 | 5133 | 0.181 |
| A2L | tail | 0.149 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 22 | 0.000 |
| A2O | idle | 501.099 | 42 | 8.486 | 10.016 | 10.438 | 10.438 | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 964 | 0.199 |
| A2O | warm | 168.729 | 24 | 1.338 | 4.041 | 4.750 | 4.750 | 101.864 | 0/4→0/0 | 0/0 | 0 | 8 / 213.307 / 122.257 | 1 / 0.889 / 1 | 907 | 0.162 |
| A2O | forward | 892.145 | 134 | 1.125 | 3.771 | 4.641 | 7.567 | 75.310 | 0/0→0/0 | 0/0 | 0 | 48 / 36.361 / 211.169 | 2 / 1.371 / 2 | 3707 | 0.171 |
| A2O | drain | 0.075 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 2 | 0.000 |
| A2O | combined | 892.220 | 134 | 1.125 | 3.771 | 4.641 | 7.567 | 75.304 | 0/0→0/0 | 0/0 | 0 | 48 / 36.361 / 211.169 | 2 / 1.371 / 2 | 3709 | 0.171 |
| A2O | tail | 0.291 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 11 | 0.000 |

#### Adjacent block 3

| Run | Phase | Duration | n | Median | p95 | p99 | Max | CPU % | S/W peak→end | A/C | Wakes | DB count / wait / write | GC / ms / samples | Blocks | Probe |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A3O | idle | 505.620 | 40 | 7.857 | 10.574 | 15.375 | 15.375 | 6.181 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 904 | 0.369 |
| A3O | warm | 237.667 | 31 | 1.664 | 4.706 | 5.841 | 5.841 | 92.041 | 0/3→0/0 | 0/0 | 0 | 8 / 268.355 / 170.571 | 1 / 1.558 / 1 | 999 | 0.314 |
| A3O | forward | 1146.527 | 155 | 1.852 | 5.521 | 7.321 | 9.607 | 74.955 | 0/1→0/0 | 0/0 | 0 | 48 / 43.871 / 272.009 | 2 / 1.876 / 2 | 4713 | 0.196 |
| A3O | drain | 0.068 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 2 | 0.000 |
| A3O | combined | 1146.596 | 155 | 1.852 | 5.521 | 7.321 | 9.607 | 74.950 | 0/1→0/0 | 0/0 | 0 | 48 / 43.871 / 272.009 | 2 / 1.876 / 2 | 4715 | 0.196 |
| A3O | tail | 0.128 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 11 | 0.000 |
| A3L | idle | 502.958 | 43 | 7.155 | 9.918 | 12.934 | 12.934 | 3.107 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 992 | 0.292 |
| A3L | warm | 243.151 | 31 | 2.595 | 5.009 | 5.856 | 5.856 | 77.112 | 1/3→0/0 | 8/8 | 8 | 8 / 227.562 / 158.916 | 1 / 1.292 / 1 | 1118 | 0.234 |
| A3L | forward | 933.076 | 139 | 1.254 | 3.657 | 6.952 | 7.573 | 82.054 | 6/1→6/0 | 48/41 | 41 | 48 / 34.353 / 215.991 | 2 / 1.175 / 2 | 5199 | 0.163 |
| A3L | drain | 169.566 | 15 | 8.452 | 9.192 | 9.192 | 9.192 | 0.000 | 6/0→0/0 | 0/7 | 7 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 329 | 0.185 |
| A3L | combined | 1102.642 | 154 | 1.312 | 8.452 | 8.953 | 9.192 | 69.436 | 6/1→0/0 | 48/48 | 48 | 48 / 34.353 / 215.991 | 2 / 1.175 / 2 | 5528 | 0.178 |
| A3L | tail | 0.184 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 20 | 0.000 |

#### Adjacent block 4

| Run | Phase | Duration | n | Median | p95 | p99 | Max | CPU % | S/W peak→end | A/C | Wakes | DB count / wait / write | GC / ms / samples | Blocks | Probe |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A4L | idle | 505.910 | 43 | 8.157 | 9.115 | 10.346 | 10.346 | 3.088 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 981 | 0.262 |
| A4L | warm | 229.198 | 29 | 2.254 | 7.782 | 12.855 | 12.855 | 68.172 | 1/4→0/0 | 8/8 | 8 | 8 / 267.346 / 153.520 | 1 / 1.014 / 1 | 1093 | 0.213 |
| A4L | forward | 947.143 | 140 | 1.095 | 3.741 | 6.025 | 9.078 | 77.536 | 6/0→6/0 | 48/42 | 42 | 48 / 35.669 / 224.854 | 2 / 1.149 / 2 | 5163 | 0.154 |
| A4L | drain | 155.694 | 13 | 7.617 | 10.783 | 10.783 | 10.783 | 0.000 | 6/0→0/0 | 0/6 | 6 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 202 | 0.189 |
| A4L | combined | 1102.837 | 153 | 1.302 | 7.617 | 10.162 | 10.783 | 66.590 | 6/0→0/0 | 48/48 | 48 | 48 / 35.669 / 224.854 | 2 / 1.149 / 2 | 5365 | 0.181 |
| A4L | tail | 0.281 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 18 | 0.000 |
| A4O | idle | 502.319 | 42 | 7.800 | 9.506 | 10.814 | 10.814 | 3.111 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 965 | 0.387 |
| A4O | warm | 227.889 | 29 | 2.350 | 5.928 | 9.587 | 9.587 | 89.133 | 0/4→0/0 | 0/0 | 0 | 8 / 266.038 / 164.876 | 1 / 1.432 / 1 | 1078 | 0.234 |
| A4O | forward | 1041.419 | 147 | 1.710 | 4.008 | 6.125 | 6.644 | 66.016 | 0/1→0/0 | 0/0 | 0 | 48 / 40.893 / 245.905 | 2 / 2.163 / 2 | 3971 | 0.181 |
| A4O | drain | 0.071 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 2 | 0.000 |
| A4O | combined | 1041.489 | 147 | 1.710 | 4.008 | 6.125 | 6.644 | 66.011 | 0/1→0/0 | 0/0 | 0 | 48 / 40.893 / 245.905 | 2 / 2.163 / 2 | 3973 | 0.181 |
| A4O | tail | 0.181 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 12 | 0.000 |

#### Adjacent block 5

| Run | Phase | Duration | n | Median | p95 | p99 | Max | CPU % | S/W peak→end | A/C | Wakes | DB count / wait / write | GC / ms / samples | Blocks | Probe |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A5O | idle | 511.091 | 42 | 7.412 | 10.254 | 10.871 | 10.871 | 3.057 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 955 | 0.303 |
| A5O | warm | 238.065 | 31 | 2.263 | 5.362 | 6.302 | 6.302 | 65.633 | 0/4→0/0 | 0/0 | 0 | 8 / 266.400 / 171.416 | 1 / 1.725 / 1 | 995 | 0.251 |
| A5O | forward | 1496.289 | 191 | 2.363 | 6.345 | 8.617 | 11.496 | 77.274 | 0/1→0/0 | 0/0 | 0 | 48 / 58.427 / 342.256 | 2 / 2.217 / 2 | 5540 | 0.250 |
| A5O | drain | 0.080 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 2 | 0.000 |
| A5O | combined | 1496.370 | 191 | 2.363 | 6.345 | 8.617 | 11.496 | 77.270 | 0/1→0/0 | 0/0 | 0 | 48 / 58.427 / 342.256 | 2 / 2.217 / 2 | 5542 | 0.250 |
| A5O | tail | 0.128 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 13 | 0.000 |
| A5L | idle | 508.874 | 44 | 7.882 | 9.016 | 9.330 | 9.330 | 3.071 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 1019 | 0.342 |
| A5L | warm | 270.781 | 32 | 3.156 | 10.988 | 11.258 | 11.258 | 80.785 | 0/3→0/0 | 8/8 | 8 | 8 / 287.837 / 178.400 | 1 / 0.911 / 1 | 1103 | 0.307 |
| A5L | forward | 1297.996 | 169 | 2.207 | 5.893 | 7.297 | 8.275 | 81.857 | 1/1→0/0 | 48/47 | 47 | 48 / 47.463 / 302.185 | 2 / 2.102 / 2 | 5578 | 0.217 |
| A5L | drain | 6.287 | 1 | 4.996 | 4.996 | 4.996 | 4.996 | 0.000 | 0/0→0/0 | 0/1 | 1 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 12 | 0.188 |
| A5L | combined | 1304.283 | 170 | 2.211 | 5.893 | 7.297 | 8.275 | 81.462 | 1/1→0/0 | 48/48 | 48 | 48 / 47.463 / 302.185 | 2 / 2.102 / 2 | 5590 | 0.217 |
| A5L | tail | 0.300 | 0 | — | — | — | — | 0.000 | 0/0→0/0 | 0/0 | 0 | 0 / 0.000 / 0.000 | 0 / 0.000 / 0 | 19 | 0.000 |
