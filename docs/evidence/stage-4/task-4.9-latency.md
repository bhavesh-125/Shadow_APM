# Task 4.9D — Targeted latency attribution

**Architecture review remains open.** The unchanged delayed GET arm reproduced the combined scheduling breach in 4/5 pairs. Failure stress crossed the client median threshold in 3/5. Client p95 crossed in 2/5 pairs for each condition, compared with 3/5 each in 4.9C. This diagnostic series does not supersede the full evaluation. No thresholds were relaxed or results pooled. No runtime or architecture changes.

## Findings for review

**Delayed GET.** Reference combined lag increases were 4.369, 2.315, 4.640, 5.032 and 1.553 ms. The diagnostic probe itself coincided with material differences. For the same delayed condition the instrumented arm exceeded the uninstrumented client p95 and median criteria in 4/5 comparisons each. Only 2/5 diagnostic delayed-versus-disabled combined lag increases crossed threshold. Use the reference for the gate. The probes localize elapsed time in their own arms and cannot reconstruct the earlier slow requests.

- Among instrumented runs, the slowest three reads per trial averaged 36.603 ms delayed versus 29.198 ms disabled. Of the 7.405 ms difference, 4.872 ms fell between local submission return and the start of response buffering, 0.925 ms in forwarding cleanup and 0.922 ms at client edges. Direct preparation and submission added 0.151 ms. The transport difference ranged from −6.191 to +10.187 ms across blocks. This window includes upstream service, sockets and local resumption. It cannot uniquely identify a demo or network bottleneck.
- 225/240 delayed completions occurred after their own client response. A candidate completing later cannot add its entire service time directly to that response. Overlap with subsequent traffic is possible. Post-response drain lasted 27.248–147.500 ms with only 3–15 completed sleeps per block. Drain p95 ranged from 8.453 to 15.672 ms and equals the maximum at those sample counts. The combined series includes those samples. This is consistent with the earlier timer-only finding. Post-response drain cannot explain the entire client p95 discrepancy.

**Injected sanitizer failure stress.** Reference median increases in blocks 1, 4 and 5 were 4.725 ms (17.98%), 5.722 ms (23.29%) and 2.620 ms (11.67%). The largest relative shift occurred with elevated combined lag and writer depth, but the fifth median breach occurred with lower lag. No single queue or timer metric consistently tracked client latency.

- All 5,000 instrumented failure completions occurred inside the corresponding mock transport interval. Base processing through exception accounting took 28.8–36.8 µs p95 per block. These intervals overlap the awaited 8 ms mock delay. The failure path did not exhibit a recurring client or scheduling increase relative to instrumented normal capture. Normal capture is the closest available control for the injection itself.
- The slowest 50 requests per trial averaged 43.061 ms with failure, 40.901 ms disabled and 43.892 ms with normal capture. The fault-minus-disabled tail difference included 0.963 ms in registry waits and work, 0.849 ms at client edges and 0.140 ms in direct preparation and submission. In block three, the only instrumented failure-versus-disabled p95 breach, 7.350 ms of a 9.633 ms mean tail difference was in the registry interval. Worker entry added 2.617 ms, synchronous read 1.831 ms and resumption 2.902 ms. This specific shift did not recur consistently. Across all measured requests the instrumented mean difference was only +0.329 ms. A mean does not resolve the separate reference median finding.
- In 4,983/5,000 instrumented failure requests the writer began the corresponding database operation after client return. Other requests' writes can still contend for scheduling and database resources. The depth and writer wait measurements are observational. They do not establish writer causality.

**Recommended decision.** Keep the existing release block and deployment default. No isolated synchronous sanitizer cost justifies changing the worker or privacy checks. If further work is approved, prioritize an independent server-side timing comparison with the existing safe trace linkage for GETs, and a low-probe registry worker handoff comparison for stress. Match request positions and host conditions and retain the same combined gate. More in-process timing hooks risk further observer effects. Moving processing across an isolation boundary would need a separate privacy and lifecycle review. Neither option was implemented.

## Verification

All 1,200 measured GETs and 25,000 measured POSTs succeeded with one dispatch and one persisted observation per measured request. The 700 warm-ups and direct reference reads are excluded. No observed measured loss, duplicate send, response mismatch or unaccounted candidate. The post-run cross-check independently evaluated all 50 comparison flag sets, verified phase sample totals, combined lag identity, component sums and delivery counters. The isolated cluster was identity-verified twice and stopped. The application and demo source digests and installed distributions matched 4.9C. No primary database work, environment-file edits or new infrastructure. The previous full regression results and privacy evidence remain historical. This batch ran only the targeted diagnostic.

PowerShell from the repository root with the existing virtual environment and host fixture. Both original health responses identified the expected healthy instance.

```powershell
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py start
.venv\Scripts\python.exe -B -c "from backend.tests import stage3_cluster as c
with c.psycopg.connect(dbname=c.NAME, **c.connection_options()) as db:
    c.verify(db)
    print(c.NAME, c.connection_options()['port'],db.info.server_version)"
foreach($portNumber in 9001,9101){Invoke-RestMethod "http://127.0.0.1:$portNumber/health"}
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no -s backend/tests/shield_latency.py
.venv\Scripts\python.exe -B -c "from backend.tests import stage3_cluster as c
with c.psycopg.connect(dbname=c.NAME, **c.connection_options()) as db:
    c.verify(db)
    print(c.NAME, c.connection_options()['port'],db.info.server_version)"
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py stop
git diff --check
git diff --cached --stat
git status --short --branch --untracked-files=all
```

One diagnostic test passed in 294.51 s, no failures or skips, one existing TestClient deprecation. The cluster was shadowapm_stage3_test, port 64213, PostgreSQL 16.13. The 50 arm rows and 50 paired comparisons are diagnostic evidence, not a repeat of the final matrix.

## Scope and method

The [4.9C performance decision](task-4.9-final.md) remains in force. This is a targeted attribution study. The two original conditions were repeated alongside instrumented controls. No application, policy, validation, queue, operating system timer, transport implementation or deployment changes were made. The [diagnostic module](../../../backend/tests/shield_latency.py) wraps calls only in the test process and restores them after each instrumented arm.

Each condition has five blocks. Each block contains an adjacent uninstrumented pair, an adjacent instrumented pair and a normal-capture control. Group order rotates and the order inside both pairs reverses on even trials. There is one more forward ordering than reverse ordering. Conditions are run sequentially, GET first. No trial is omitted.

| CSV name | Capture | Measurement |
|---|---|---|
| base | Disabled | Unchanged original arm |
| reference | Delayed GET or injected failure | Unchanged original arm |
| off | Disabled | Split recorder with request timing |
| fault | Delayed GET or injected failure | Split recorder with request timing |
| normal | Enabled, normal sanitization | Split recorder with request timing |

- GET uses the existing corrected original MovieBookingAPI on ports 9001/9101, real Uvicorn proxy, read-only seed 17, one client, eight warm-ups and 48 measured requests per arm. The test inserts a cooperative 20 ms delay before processing each item in delayed arms.
- Concurrent JSON uses the integrated ASGI proxy with four clients, 20 warm-ups and five cycles of 200 requests per arm. The mock upstream awaits 8 ms and returns the usual fixed response. Failure arms raise the existing synthetic exception in place of sanitization. No bookings or replays occur. The registry and persistent writer use real isolated PostgreSQL in every arm. Writer queue capacities are eight for GET and 100 for stress. SHIELD keeps its single consumer and 50 waiting slots.
- The primary comparison uses the untouched arm in [shield_evaluation.py](../../../backend/tests/shield_evaluation.py). Both harnesses retain the complete 5 ms probe window through SHIELD drain, with the original telemetry-only drain afterward. The diagnostic version uses [the accepted recorder](../../../backend/tests/shield_measurement.py). The original flag function evaluates the full combined series. Phase data never substitute for that result.
- The ≥2 ms lag, >2 ms synchronous preparation or sanitization, median ≥10% and ≥1 ms, p95 ≥15% and ≥2 ms, CPU ≥15 points, peak ≥32 MiB, five-cycle growth >5 MiB and additional stress telemetry loss >1 percentage point thresholds are unchanged. Recurrence means at least three of five. Matched nonsaturated delivery requires zero losses. A successful diagnostic test indicates intact assertions and accounting. It cannot clear a failed performance decision.

## Matching and timing definitions

One ephemeral numeric record per request is joined using the generated correlation UUID, including across out-of-order stress completions. The request context flows through the existing AnyIO registry worker and forwarding task. The single SHIELD consumer is matched separately by the candidate correlation. No identifier, raw path, body, token, span or per-request trace is written to evidence. Warm-ups are excluded by completed cycle. Each stage uses the same monotonic clock. The test checks complete, ordered boundaries and additive totals.

The [per-arm CSV](task-4.9-latency.csv) contains all timing series and the following three decompositions. All times are in ms except consumer service fields explicitly marked µs. CPU is percent of one core and working set is MiB.

- **ranked** is the single request at nearest-rank p95 of the wrapped client durations, rank 46 of 48 or 950 of 1,000. The harness's client p95 uses a slightly wider interval. Its rank can differ. Only that original harness statistic feeds the gate.
- **tail** is the average of each stage for the slowest three GETs or 50 POSTs in each arm. **mean** covers all measured requests. The paired summaries average five differences of per-arm means. Adjacent comparisons use the same plan but can select different requests into each tail. These additive components are elapsed intervals, not exclusive CPU or sums of unrelated percentiles.
- **ingress** runs from client invocation through the start of validation. **validation** ends at registry lookup. **dispatch_db**, **read_db** and **resume_db** separate entry into the registration worker, synchronous lookup including session overhead, and return to the event loop. These do not isolate database server execution.
- **binding** covers authorization and outbound construction before capture preparation. **prepare** is the full preparation hook. **dispatch** covers scheduling up to Attempt.start. **submit** includes starting the attempt and, if enabled, the one synchronous offer. Together prepare and submit approximate direct capture work. Disabled arms include the no-op checks.
- **transport** ends on entry to response buffering. It includes transport setup, waiting for response headers and local scheduling. For mock requests this includes the 8 ms timer. It does not isolate remote service time. **buffer** ends at attempt completion entry. **observation** covers synchronous finish and telemetry submission. **cleanup** covers the rest of forwarding through return from the send coroutine, including response close and disconnect-task cancellation. **egress** runs through client return.
- **late** counts candidate completions after the corresponding response. **in_transport** counts completions inside the transport interval. **wait95** spans submission return to base processing, including the injected wait. **process95_us** and **process_max_us** run from base processing through terminal accounting, including exception handling. These durations overlap other intervals and are never added to client latency.
- **writer95** is enqueue through writer-thread entry, including callback scheduling. **writer_after** counts writes beginning after the corresponding client return. **depth** and **tail_depth** are mean waiting depths at submission. Writer work can overlap other requests. Its duration is not added to the client timeline. Empty fields denote unavailable measurements.

## Delayed GET results

| Comparison | Lag | Median | Client p95 | Prepare | Sanitize | CPU | Peak | Retained | Stress loss |
|---|---|---|---|---|---|---|---|---|---|
| reference minus base | 4 | 2 | 2 | 0 | 0 | 0 | 0 | — | — |
| fault minus off | 2 | 4 | 3 | 0 | 0 | 0 | 0 | — | — |
| fault minus normal | 1 | 3 | 4 | 0 | 0 | 0 | 0 | — | — |
| off minus base | 1 | 2 | 2 | 0 | 0 | 0 | 0 | — | — |
| fault minus reference | 0 | 4 | 4 | 0 | 0 | 2 | 0 | — | — |

Counts above are trial breaches out of five. Paired differences below use unrounded client p95 and combined lag. The first two differences use the uninstrumented reference. The last three are diagnostic.

| Block | Reference p95 Δ | Reference lag Δ | Fault vs off p95 Δ | Fault vs off lag Δ | Fault vs normal p95 Δ |
|---|---|---|---|---|---|
| 1 | 1.977 | 4.369 | 12.848 | 2.688 | 0.063 |
| 2 | 15.657 | 2.315 | -8.242 | -1.108 | 5.721 |
| 3 | 5.011 | 4.640 | 2.938 | 2.082 | 13.632 |
| 4 | 2.643 | 5.032 | 11.057 | 1.361 | 10.493 |
| 5 | -14.406 | 1.553 | 9.572 | 1.102 | 14.798 |

### Tail means by stage

Rows are five-block averages. Client edges combine ingress and egress. Registry combines dispatch, synchronous read and resumption. Direct combines preparation and submission. Other covers validation, binding, dispatch to Attempt.start, response buffering and observation.

| Arm | Total | Client edges | Registry | Transport | Direct | Cleanup | Other |
|---|---|---|---|---|---|---|---|
| off | 29.198 | 7.991 | 3.749 | 11.123 | 0.015 | 4.530 | 1.791 |
| normal | 26.774 | 6.583 | 2.975 | 11.961 | 0.120 | 3.580 | 1.555 |
| fault | 36.603 | 8.913 | 4.061 | 15.995 | 0.166 | 5.455 | 2.013 |
| fault minus off | 7.405 | 0.922 | 0.312 | 4.872 | 0.151 | 0.925 | 0.222 |
| fault minus normal | 9.829 | 2.330 | 1.087 | 4.034 | 0.046 | 1.875 | 0.458 |

### Individual arms in execution order

| Block | Arm | Client median | p95 | Combined lag p95 | Forward lag p95 | Drain lag p95 | CPU % | Writer peak | Saved |
|---|---|---|---|---|---|---|---|---|---|
| 1 | base | 17.365 | 23.824 | 3.603 | — | — | 74.503 | 1 | 48 |
| 1 | reference | 17.932 | 25.800 | 7.972 | — | — | 67.436 | 1 | 48 |
| 1 | off | 17.129 | 23.927 | 3.966 | 3.966 | — | 73.181 | 1 | 48 |
| 1 | fault | 25.373 | 36.775 | 6.654 | 5.220 | 8.453 | 78.553 | 1 | 48 |
| 1 | normal | 27.038 | 36.712 | 6.713 | 6.713 | — | 77.738 | 1 | 48 |
| 2 | fault | 17.925 | 29.512 | 5.264 | 4.362 | 8.560 | 70.262 | 1 | 48 |
| 2 | off | 27.094 | 37.754 | 6.371 | 6.371 | — | 85.211 | 1 | 48 |
| 2 | normal | 17.553 | 23.791 | 3.876 | 3.876 | — | 94.022 | 1 | 48 |
| 2 | reference | 20.450 | 41.291 | 6.002 | — | — | 86.001 | 1 | 48 |
| 2 | base | 17.404 | 25.634 | 3.686 | — | — | 87.609 | 1 | 48 |
| 3 | normal | 12.653 | 17.867 | 3.602 | 3.602 | — | 76.668 | 1 | 48 |
| 3 | base | 11.843 | 15.583 | 3.795 | — | — | 84.762 | 1 | 48 |
| 3 | reference | 14.870 | 20.594 | 8.435 | — | — | 54.697 | 1 | 48 |
| 3 | off | 18.134 | 28.560 | 4.677 | 4.677 | — | 83.612 | 1 | 48 |
| 3 | fault | 23.666 | 31.499 | 6.759 | 4.886 | 15.672 | 76.102 | 1 | 48 |
| 4 | reference | 17.436 | 25.574 | 8.718 | — | — | 57.484 | 1 | 48 |
| 4 | base | 19.663 | 22.931 | 3.686 | — | — | 84.533 | 1 | 48 |
| 4 | fault | 20.346 | 34.982 | 5.629 | 5.272 | 9.828 | 79.737 | 1 | 48 |
| 4 | off | 17.322 | 23.926 | 4.267 | 4.267 | — | 80.745 | 1 | 48 |
| 4 | normal | 17.640 | 24.489 | 4.070 | 4.070 | — | 84.348 | 1 | 48 |
| 5 | off | 17.336 | 28.133 | 4.096 | 4.096 | — | 79.270 | 1 | 48 |
| 5 | fault | 25.936 | 37.705 | 5.198 | 4.958 | 8.653 | 76.638 | 1 | 48 |
| 5 | normal | 16.792 | 22.906 | 3.588 | 3.588 | — | 86.568 | 1 | 48 |
| 5 | base | 27.131 | 39.187 | 6.583 | — | — | 83.809 | 1 | 48 |
| 5 | reference | 18.109 | 24.781 | 8.136 | — | — | 64.085 | 1 | 48 |

### Diagnostic tails and background timing

| Block | Arm | Tail ms | Registry entry | Read | Resume | Transport | Cleanup | Late | In transport | Service p95 µs | Writer start p95 ms | Writer after |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | off | 25.368 | 0.408 | 2.479 | 0.244 | 11.498 | 3.242 | — | — | — | 1.385 | 0 |
| 1 | fault | 41.804 | 0.303 | 3.224 | 0.365 | 21.685 | 5.776 | 43 | 0 | 95.800 | 1.753 | 0 |
| 1 | normal | 38.770 | 0.306 | 3.147 | 0.322 | 18.328 | 5.140 | 0 | 48 | 71.300 | 2.036 | 0 |
| 2 | fault | 29.880 | 0.332 | 3.199 | 0.392 | 8.577 | 5.948 | 48 | 0 | 72.100 | 1.521 | 0 |
| 2 | off | 38.229 | 0.319 | 3.744 | 0.463 | 14.768 | 5.772 | — | — | — | 1.912 | 0 |
| 2 | normal | 24.333 | 0.178 | 2.139 | 0.218 | 10.887 | 3.140 | 0 | 48 | 53.000 | 1.408 | 0 |
| 3 | normal | 22.226 | 0.319 | 2.581 | 0.294 | 7.592 | 3.076 | 0 | 48 | 37.000 | 0.988 | 0 |
| 3 | off | 29.235 | 0.296 | 3.512 | 0.378 | 10.683 | 4.976 | — | — | — | 1.826 | 0 |
| 3 | fault | 33.885 | 0.331 | 3.472 | 0.397 | 13.440 | 4.551 | 47 | 0 | 101.900 | 1.750 | 0 |
| 4 | fault | 39.085 | 0.230 | 3.228 | 0.326 | 19.456 | 5.463 | 45 | 0 | 80.000 | 1.676 | 0 |
| 4 | off | 24.080 | 0.293 | 2.184 | 0.315 | 11.380 | 3.208 | — | — | — | 1.176 | 0 |
| 4 | normal | 24.814 | 0.320 | 2.257 | 0.229 | 12.042 | 3.248 | 0 | 48 | 55.700 | 1.296 | 0 |
| 5 | off | 29.079 | 0.252 | 3.486 | 0.370 | 7.286 | 5.452 | — | — | — | 1.821 | 0 |
| 5 | fault | 38.361 | 0.281 | 3.864 | 0.362 | 16.816 | 5.538 | 42 | 0 | 152.400 | 2.145 | 0 |
| 5 | normal | 23.727 | 0.207 | 2.153 | 0.203 | 10.956 | 3.296 | 0 | 48 | 50.000 | 1.195 | 0 |

## Injected failure stress results

| Comparison | Lag | Median | Client p95 | Prepare | Sanitize | CPU | Peak | Retained | Stress loss |
|---|---|---|---|---|---|---|---|---|---|
| reference minus base | 2 | 3 | 2 | 0 | 0 | 0 | 0 | 0 | 0 |
| fault minus off | 1 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| fault minus normal | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| off minus base | 1 | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| fault minus reference | 1 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |

Counts above are trial breaches out of five. Paired differences below use unrounded client p95 and combined lag. The first two differences use the uninstrumented reference. The last three are diagnostic.

| Block | Reference p95 Δ | Reference lag Δ | Fault vs off p95 Δ | Fault vs off lag Δ | Fault vs normal p95 Δ |
|---|---|---|---|---|---|
| 1 | 2.760 | 1.764 | 3.716 | 1.384 | -1.353 |
| 2 | -11.561 | -5.337 | -1.510 | -1.203 | 2.666 |
| 3 | 7.261 | 2.619 | 10.101 | 5.304 | 0.745 |
| 4 | 9.741 | 4.194 | -1.385 | -1.147 | -4.562 |
| 5 | -0.742 | -1.423 | -3.139 | -0.374 | -4.877 |

### Tail means by stage

Rows are five-block averages. Client edges combine ingress and egress. Registry combines dispatch, synchronous read and resumption. Direct combines preparation and submission. Other covers validation, binding, dispatch to Attempt.start, response buffering and observation.

| Arm | Total | Client edges | Registry | Transport | Direct | Cleanup | Other |
|---|---|---|---|---|---|---|---|
| off | 40.901 | 4.132 | 15.773 | 12.999 | 0.009 | 5.849 | 2.139 |
| normal | 43.892 | 4.961 | 17.244 | 12.636 | 0.160 | 6.007 | 2.883 |
| fault | 43.061 | 4.981 | 16.736 | 12.731 | 0.149 | 5.723 | 2.742 |
| fault minus off | 2.160 | 0.849 | 0.963 | -0.268 | 0.140 | -0.125 | 0.603 |
| fault minus normal | -0.831 | 0.019 | -0.508 | 0.095 | -0.011 | -0.284 | -0.142 |

### Individual arms in execution order

| Block | Arm | Client median | p95 | Combined lag p95 | Forward lag p95 | Drain lag p95 | CPU % | Writer peak | Saved |
|---|---|---|---|---|---|---|---|---|---|
| 1 | base | 26.287 | 40.099 | 9.287 | — | — | 105.973 | 62 | 1000 |
| 1 | reference | 31.012 | 42.859 | 11.051 | — | — | 113.642 | 68 | 1000 |
| 1 | off | 24.772 | 32.687 | 6.782 | 6.782 | — | 99.428 | 52 | 1000 |
| 1 | fault | 25.410 | 36.403 | 8.165 | 8.165 | — | 107.488 | 65 | 1000 |
| 1 | normal | 25.235 | 37.756 | 8.230 | 8.230 | — | 107.554 | 68 | 1000 |
| 2 | fault | 25.972 | 39.511 | 9.110 | 9.110 | — | 110.945 | 56 | 1000 |
| 2 | off | 28.532 | 41.021 | 10.312 | 10.312 | — | 113.245 | 84 | 1000 |
| 2 | normal | 25.398 | 36.845 | 8.038 | 8.038 | — | 109.405 | 64 | 1000 |
| 2 | reference | 24.900 | 31.055 | 6.930 | — | — | 113.549 | 66 | 1000 |
| 2 | base | 28.643 | 42.616 | 12.266 | — | — | 108.166 | 54 | 1000 |
| 3 | normal | 26.218 | 43.175 | 10.839 | 10.839 | — | 111.104 | 66 | 1000 |
| 3 | base | 25.966 | 34.758 | 8.306 | — | — | 104.780 | 47 | 1000 |
| 3 | reference | 26.175 | 42.019 | 10.924 | — | — | 107.522 | 58 | 1000 |
| 3 | off | 24.672 | 33.819 | 7.242 | 7.242 | — | 108.766 | 47 | 1000 |
| 3 | fault | 28.271 | 43.920 | 12.546 | 12.546 | — | 108.495 | 74 | 1000 |
| 4 | reference | 30.287 | 43.022 | 11.539 | — | — | 108.944 | 85 | 1000 |
| 4 | base | 24.565 | 33.281 | 7.345 | — | — | 105.842 | 55 | 1000 |
| 4 | fault | 27.076 | 39.655 | 10.087 | 10.087 | — | 109.936 | 72 | 1000 |
| 4 | off | 27.441 | 41.041 | 11.234 | 11.234 | — | 109.790 | 62 | 1000 |
| 4 | normal | 28.600 | 44.217 | 12.820 | 12.820 | — | 98.128 | 56 | 1000 |
| 5 | off | 26.790 | 38.385 | 9.337 | 9.337 | — | 107.128 | 47 | 1000 |
| 5 | fault | 25.655 | 35.246 | 8.962 | 8.962 | — | 111.672 | 70 | 1000 |
| 5 | normal | 27.767 | 40.123 | 10.395 | 10.395 | — | 107.531 | 65 | 1000 |
| 5 | base | 22.458 | 36.617 | 8.828 | — | — | 96.662 | 10 | 1000 |
| 5 | reference | 25.078 | 35.876 | 7.405 | — | — | 109.243 | 51 | 1000 |

### Diagnostic tails and background timing

| Block | Arm | Tail ms | Registry entry | Read | Resume | Transport | Cleanup | Late | In transport | Service p95 µs | Writer start p95 ms | Writer after |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | off | 35.383 | 4.932 | 6.377 | 1.189 | 13.217 | 5.079 | — | — | — | 266.140 | 990 |
| 1 | fault | 40.722 | 4.903 | 6.846 | 2.390 | 13.574 | 6.054 | 0 | 1000 | 28.800 | 364.753 | 997 |
| 1 | normal | 42.334 | 5.562 | 7.906 | 2.329 | 12.563 | 6.405 | 0 | 1000 | 49.600 | 351.008 | 998 |
| 2 | fault | 41.983 | 5.799 | 7.821 | 2.517 | 12.737 | 5.529 | 0 | 1000 | 30.200 | 320.489 | 995 |
| 2 | off | 43.797 | 5.838 | 8.305 | 3.203 | 13.182 | 5.198 | — | — | — | 642.501 | 996 |
| 2 | normal | 40.201 | 4.674 | 7.588 | 2.432 | 12.755 | 5.283 | 0 | 1000 | 50.400 | 339.421 | 992 |
| 3 | normal | 45.695 | 6.562 | 8.467 | 3.421 | 12.178 | 6.388 | 0 | 1000 | 61.000 | 378.200 | 999 |
| 3 | off | 39.593 | 5.262 | 7.549 | 1.570 | 14.152 | 5.494 | — | — | — | 254.061 | 998 |
| 3 | fault | 49.226 | 7.879 | 9.380 | 4.472 | 12.200 | 6.596 | 0 | 1000 | 36.800 | 387.356 | 1000 |
| 4 | fault | 43.308 | 5.571 | 8.183 | 3.000 | 12.580 | 5.258 | 0 | 1000 | 31.100 | 383.122 | 995 |
| 4 | off | 44.286 | 6.427 | 9.279 | 2.527 | 12.277 | 6.789 | — | — | — | 360.708 | 992 |
| 4 | normal | 47.131 | 6.983 | 9.432 | 2.801 | 13.170 | 6.808 | 0 | 1000 | 56.900 | 441.006 | 994 |
| 5 | off | 41.444 | 6.585 | 7.196 | 2.629 | 12.168 | 6.683 | — | — | — | 255.324 | 996 |
| 5 | fault | 40.067 | 4.533 | 7.971 | 2.415 | 12.563 | 5.179 | 0 | 1000 | 28.800 | 370.555 | 996 |
| 5 | normal | 44.102 | 6.112 | 8.985 | 2.968 | 12.514 | 5.151 | 0 | 1000 | 52.400 | 492.442 | 995 |
