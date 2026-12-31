# Task 4.9 closure — integrated verification

## First post-correction matrix

**Passed in 635.78 s with one TestClient deprecation warning.** All 86 arms and 50 comparisons completed. No recurrence or delivery failure. Independently recomputing flags, settled growth, writer and consumer identities from all emitted rows before the session reset found no discrepancies. The reset interrupted archival. [Surviving first-run output](task-4.9-closure-first.txt) contains the first 23 complete arms. Summary tables below include **all** arms. A separate unchanged repeat was commissioned to retain a full individual record. Never pool runs or replace the first outcome.

### Before and after

Medians across five trials in ms. Δ is the median of within-pair differences. [4.9C](task-4.9-final.md) remains the prior failed baseline.

| Workload | Measure | C off | C on | C Δ | First off | First on | First Δ |
|---|---|---|---|---|---|---|---|
| Delayed GET | Combined lag p95 | 4.017 | 6.669 | 2.530 | 3.016 | 2.988 | 0.013 |
| Delayed GET | Client median | 17.359 | 18.953 | 1.676 | 16.035 | 16.238 | -0.468 |
| Delayed GET | Client p95 | 25.042 | 30.310 | 6.917 | 23.203 | 22.898 | -0.409 |
| Failure stress | Combined lag p95 | 8.445 | 9.635 | 1.180 | 8.319 | 8.340 | 0.088 |
| Failure stress | Client median | 25.779 | 27.278 | 1.668 | 27.319 | 28.729 | 1.381 |
| Failure stress | Client p95 | 35.775 | 41.657 | 5.882 | 34.520 | 35.842 | 3.156 |

### Acceptance matrix

Breaches among five pairs for each condition. Three in five triggers review per metric. Peak and growth are working set. Relative stress loss and five-cycle growth apply to stress only.

| Workload | Lag | Prepare | Sanitize | Median | p95 | CPU | Peak | Growth | Loss |
|---|---|---|---|---|---|---|---|---|---|
| GET normal | 0 | 0 | 0 | 0 | 0 | 1 | 0 | — | — |
| GET delayed | 0 | 0 | 0 | 1 | 0 | 0 | 0 | — | — |
| GET saturated | 0 | 0 | 0 | 2 | 1 | 0 | 0 | — | — |
| GET failure | 0 | 0 | 0 | 0 | 0 | 1 | 0 | — | — |
| Stress normal | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Stress largest | 0 | 0 | 0 | 2 | 1 | 0 | 0 | 0 | 0 |
| Stress boundary | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Stress saturated | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Stress delayed | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| Stress failure | 1 | 0 | 0 | 2 | 2 | 0 | 0 | 0 | 0 |

GET trial 1 crossed CPU in normal and failure and median in delayed and saturated. Trial 5 crossed median and p95 in saturated. Failure stress crossed lag and p95 in trial 1, median and p95 in trial 2 and median in trial 4. Largest crossed p95 in trial 3 and median in trials 4 and 5. Delayed stress crossed median in trial 4. All other flags clear.

| Workload | Lag Δ ms median (range) | Median Δ ms | p95 Δ ms | CPU Δ points | Largest peak Δ MiB | Enabled growth range MiB |
|---|---|---|---|---|---|---|
| GET normal | -0.108 (-1.514 to 0.298) | -0.071 | -0.955 | -0.424 | 0.120 | — |
| GET delayed | 0.013 (-1.656 to 1.066) | -0.468 | -0.409 | -12.194 | 0.120 | — |
| GET saturated | 0.051 (-0.157 to 0.546) | 0.272 | 0.862 | 3.705 | 0.150 | — |
| GET failure | -0.224 (-1.585 to 0.431) | 0.672 | 0.695 | -10.510 | 0.160 | — |
| Stress normal | -0.021 (-1.352 to 0.426) | -0.246 | 0.724 | 3.047 | 0.770 | -0.230 to 0.130 |
| Stress largest | 0.840 (-0.314 to 1.529) | 1.984 | 2.650 | -0.234 | 0.590 | -0.760 to 0.350 |
| Stress boundary | -0.067 (-0.400 to 0.813) | 1.260 | 1.044 | -0.350 | 0.810 | -0.740 to 0.040 |
| Stress saturated | 0.482 (-1.374 to 0.955) | 0.707 | 0.909 | 5.498 | 0.030 | -0.010 to 0.020 |
| Stress delayed | -0.250 (-1.719 to 0.734) | 1.365 | 2.107 | -42.164 | 0.050 | -0.010 to 2.670 |
| Stress failure | 0.088 (-0.472 to 2.442) | 1.381 | 3.156 | 2.749 | 0.110 | -0.370 to 0.040 |

Maximum observed p99 / maximum lag in ms across GET arms was 5.856 / 6.168 off and 7.488 / 7.567 on. Stress reached 12.096 / 20.763 off and 12.866 / 30.843 on. Worst client durations were 39.435 / 38.436 ms off/on for GET and 67.010 / 79.837 ms for stress. No observed deadline or fidelity failure. Tails remain variable.

### Delivery, privacy and resource checks

61,400 measured responses, matching single dispatches, observations and verified persisted rows. No writer drops in any arm. Count the 240 disabled GETs once across the four comparisons. 240 per enabled GET condition, 5,000 per state per stress condition, 200 seeded POSTs. Writer peaks below are off/on. SHIELD accounting includes 40 warm-up offers retained for saturated GET. Synchronous columns show maximum arm p95 in ms.

| Workload | Writer peak | Offered | Accepted | Success | Full | Injected failures | SHIELD peak | Prepare | Sanitize |
|---|---|---|---|---|---|---|---|---|---|
| GET normal | 1/1 | 240 | 240 | 240 | 0 | 0 | 1 | 0.105 | 0.037 |
| GET delayed | 1/1 | 240 | 240 | 240 | 0 | 0 | 10 | 0.127 | 0.042 |
| GET saturated | 1/1 | 280 | 255 | 255 | 25 | 0 | 50 | 0.139 | 0.013 |
| GET failure | 1/1 | 240 | 240 | 0 | 0 | 240 | 1 | 0.126 | 0.003 |
| Stress normal | 77/91 | 5000 | 5000 | 5000 | 0 | 0 | 4 | 0.171 | 0.046 |
| Stress largest | 82/91 | 5000 | 5000 | 5000 | 0 | 0 | 4 | 0.444 | 0.104 |
| Stress boundary | 80/92 | 5000 | 5000 | 5000 | 0 | 0 | 4 | 0.850 | 0.047 |
| Stress saturated | 83/86 | 5000 | 1275 | 1275 | 3725 | 0 | 50 | 0.168 | 0.042 |
| Stress delayed | 84/83 | 5000 | 2634 | 2634 | 2366 | 0 | 50 | 0.164 | 0.067 |
| Stress failure | 84/94 | 5000 | 5000 | 0 | 0 | 5000 | 4 | 0.170 | 0.004 |
| Seeded | —/7 | 150 | 150 | 150 | 0 | 0 | 1 | 0.242 | 0.167 |

No stale or outstanding items at final reconciliation. All 450 seeded markers excluded from checked candidates and outputs. All 150 approved projections removed the token, replaced the identifier with a marker then synthetic 1, and retained the expected allowed status. All 50 unknown-field records were rejected before submission, with original delivery intact. These checks complement [live privacy and logging](task-4.8.md). They cannot measure arbitrary real-world leakage rates.

## Attribution and corrective decisions

[4.6](task-4.6-reevaluation.md) reduced validation cost and writer drops. [4.9](task-4.9.md) stopped on delayed GET lag. [4.9A](task-4.9-investigation.md) reproduced lag with timers alone. In [4.9B](task-4.9-measurement.md) both recorders flagged combined scheduling in 3/5 pairs, but client p95 flagged 3/5 versus 1/5. [4.9C](task-4.9-final.md) removed empty-queue yields while retaining backlog fairness and precomputed fixed GET sizes. Local chain time fell from 105.201 to 12.807 µs but three recurring failures remained.

[4.9D](task-4.9-latency.md) located a large delayed GET tail shift in transport with little direct capture time. All 5,000 injected stress failures finished during the mock transport wait. Registry dispatch, database time and loop resumption contributed substantially in one slow pair. These findings support reducing shared scheduling and database costs. They do not identify a unique cause of the recorder discrepancy.

### Pre-change isolated calibration

Five alternating pairs of 48 sequential 20 ms waits alongside a 5 ms observer. Observer p95 excess wait fell in every pair. The shorter drain also changes the number and mix of combined samples. Storage columns show mean ms per operation for alternating blocks of 100 after warm-up, fresh sessions, identical registration assertions and individually committed validated inserts. See [calibration](../../../backend/tests/shield_calibration.py).

| Pair | Observer samples default / 1 ms | p95 ms default / 1 ms | Total ms default / 1 ms | Lookup ORM / Core | Insert ORM / Core |
|---|---|---|---|---|---|
| 1 | 97 / 167 | 10.856 / 2.020 | 1224.00 / 999.46 | 1.870 / 1.453 | 2.847 / 2.350 |
| 2 | 103 / 168 | 11.210 / 1.985 | 1274.83 / 1006.00 | 1.947 / 1.384 | 2.936 / 2.330 |
| 3 | 98 / 171 | 10.154 / 2.005 | 1173.50 / 1005.93 | 1.951 / 1.369 | 2.800 / 2.250 |
| 4 | 104 / 167 | 9.209 / 2.044 | 1147.00 / 1005.75 | 1.768 / 1.422 | 2.816 / 2.164 |
| 5 | 109 / 167 | 10.812 / 2.078 | 1251.26 / 1007.38 | 1.870 / 1.404 | 2.603 / 2.235 |

- [Proxy lifespan](../../../backend/app/routers/proxy.py) brackets a configured development/test proxy on modern Windows with a best-effort [timer request](../../../backend/app/proxy/scheduling.py), in both capture states. System32 winmm only, build 19041 or later. Pair every acquisition with release in finally, report a fixed release failure code and retain normal scheduling if unavailable. Process-wide scheduling can cost power and Windows can withhold resolution, including for occluded processes. See [Microsoft timeBeginPeriod](https://learn.microsoft.com/en-us/windows/win32/api/timeapi/nf-timeapi-timebeginperiod). No deadline changes, busy loop or added executor.
- Median lookup block mean fell from 1.870 to 1.404 ms. The [registry](../../../backend/app/proxy/policy.py) reuses only a parameterized statement for ID, environment, URL and active state. Existing four-slot limiter, fresh session and operator authorization on every request. No cached permission.
- Median writer block mean fell from 2.816 to 2.250 ms. The [writer](../../../backend/app/proxy/persistence.py) uses one inline Core insert without ORM identity materialization or fetching a generated ID. Template checks, schema validation, transaction boundary, rollback, uncertain commit classification and no retry remain. Calibration excludes concurrent dispatch and resumption.

### Delayed GET correlation

Two counterbalanced pairs per build. All 48 measured UUIDs per arm linked to unique original server spans exported after a recorded byte offset. Only aggregate timing retained. Tail means use the same three slowest client requests on both sides of the link. Times in ms.

| Build | Pair | Capture | Client p95 | Server p95 | Client tail mean | Server tail mean |
|---|---|---|---|---|---|---|
| Before | 1 | off | 23.967 | 8.717 | 24.384 | 8.974 |
| Before | 1 | on | 23.279 | 8.358 | 23.815 | 8.364 |
| Before | 2 | on | 35.406 | 12.590 | 36.542 | 12.630 |
| Before | 2 | off | 34.010 | 11.867 | 34.091 | 11.956 |
| After | 1 | off | 21.881 | 8.426 | 22.311 | 8.522 |
| After | 1 | on | 30.693 | 11.453 | 32.838 | 10.766 |
| After | 2 | on | 22.551 | 8.108 | 22.629 | 8.324 |
| After | 2 | off | 21.628 | 7.623 | 22.099 | 7.414 |

In the first post-change pair client tail mean rose by 10.53 ms while linked server time rose by 2.24 ms. The server span excludes some transport and scheduling time. Assigning the residual to SHIELD would be unjustified. Instrumentation, export activity, shared-host load and small tails perturb results. Both timer and storage interventions affect both states. Cross-run differences cannot isolate the benefit of either change.

## Protocol and thresholds

[Final runner](../../../backend/tests/shield_final.py) uses the unchanged [original arm and breach function](../../../backend/tests/shield_evaluation.py). All five blocks before recurrence, fidelity and dispatch assertions active throughout. No forwarding-only substitution.

- Live Uvicorn proxy to original 9001/9101, seed 17, serial 8 warm-ups and 48 measured reads per arm. Five rotations with a shared disabled reference per rotation. Compare direct body and content type, status 200, original target, empty body and distinct dispatch/response UUIDs. Seeded privacy uses 200 synthetic POSTs, seed 49.
- Stress uses real FastAPI ASGI proxy, registry and isolated PostgreSQL writer, 8 ms synthetic transport, four concurrent clients, 20 warm-ups, five cycles of 200 requests per arm. Five pairs per mode, disabled first in odd trials. No business writes. Largest uses 123 replacements at 128 nodes, 65,536-byte padded input and 11,056-byte candidate. Boundary times exact artificial 65,536-byte envelope checks in preparation, with only a small projected candidate entering the queue.
- Eight waiting telemetry slots for GET, 100 for synthetic. One SHIELD consumer, 50 waiting slots, two-second age check and one-second cooperative stop. Saturation holds until responses finish. Delayed arms sleep 20 ms before age checks. Failure raises inside sanitization. Lower completion counts affect cost comparisons.
- Client median uses middle-pair averaging, other percentiles nearest rank. Original 5 ms lag probe and CPU run through post-response SHIELD drain. Throughput excludes drain. Remaining writer drain, 50 ms and collection precede settled working-set samples. Growth equals final settled minus initial. Peak is sampled. Process includes local client, proxy and writer, excludes demo and PostgreSQL. CPU as percentage of one core can fall during prolonged idle drain.
- Breach for combined p95 lag increase ≥2 ms, synchronous projection or sanitizer p95 >2 ms, client median ≥10% **and** ≥1 ms higher or p95 ≥15% **and** ≥2 ms higher, CPU increase ≥15 points, peak increase ≥32 MiB, five-cycle growth >5 MiB, or additional stress loss >1 percentage point. Recurrence per metric and workload in ≥3/5. Require zero nonsaturated normal telemetry loss, zero live/seeded loss, no prohibited leaks, duplicate sends, material stalls or forwarding regressions.

## Unchanged archival repeat — passed

[All individual measurements and flags](task-4.9-closure-matrix.txt) · [Absolute and relative client differences](task-4.9-closure-pairs.csv) · [Commands, interrupted attempt and regression evidence](task-4.9-closure-commands.md)

Passed in 433.29 s with one existing TestClient warning. All 86 arms and 50 paired checks. Independent recalculation of thresholds, writer and consumer balances and settled growth agreed throughout. Again 61,400 measured responses, single sends and persisted observations, zero writer loss. Peak writer depth 27. Seeded outcomes repeated exactly, including 150 sanitized, 50 denied and zero of 450 markers detected. No pending capture work. Both complete runs passed independently.

Tables show breach counts, median paired effects (ms, one-core percentage points and MiB) and accounting as above. GET growth is a single settling observation with no five-cycle gate. GET loss is subject to zero loss. Count the disabled GET reference once. Saturated GET again carries 40 warm-up offers.

| Workload | Lag | Prepare | Sanitize | Median | p95 | CPU | Peak | Growth | Loss |
|---|---|---|---|---|---|---|---|---|---|
| get normal | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0 |
| get delayed | 0 | 0 | 0 | 2 | 1 | 0 | 0 | 0 | 0 |
| get saturated | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| get failure | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 |
| stress normal | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| stress largest | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| stress boundary | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| stress saturated | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| stress delayed | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| stress failure | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

| Workload | Lag Δ | Median Δ | p95 Δ | CPU Δ | Peak Δ max | Growth max on | Prepare p95 max | Sanitize p95 max |
|---|---|---|---|---|---|---|---|---|
| get normal | -0.041 | 0.117 | 0.277 | 0.972 | 0.020 | 0.080 | 0.090 | 0.022 |
| get delayed | -0.290 | 0.215 | 0.299 | -38.248 | 0.010 | 0.040 | 0.104 | 0.045 |
| get saturated | -0.016 | -0.098 | -0.347 | 0.262 | 0.010 | 0.020 | 0.081 | 0.016 |
| get failure | -0.063 | 0.211 | 0.988 | -6.139 | 0.000 | 0.020 | 0.102 | 0.002 |
| stress normal | -0.314 | -0.088 | 0.173 | 5.550 | 0.550 | 0.070 | 0.103 | 0.028 |
| stress largest | 0.110 | 0.195 | 1.322 | 0.880 | 0.340 | 0.200 | 0.267 | 0.062 |
| stress boundary | -0.528 | -0.079 | -0.017 | 5.524 | 0.600 | 0.060 | 0.411 | 0.028 |
| stress saturated | 0.045 | -0.058 | 0.164 | 0.428 | 0.460 | 0.040 | 0.100 | 0.024 |
| stress delayed | -0.895 | 0.451 | 0.287 | -42.780 | 1.240 | 2.830 | 0.099 | 0.064 |
| stress failure | -0.389 | -0.065 | -0.324 | 0.662 | 0.120 | 0.000 | 0.096 | 0.003 |

| Workload | Saved off | Saved on | Offered | Accepted | Success | Full | Expired | Injected failure |
|---|---|---|---|---|---|---|---|---|
| get normal | 240 | 240 | 240 | 240 | 240 | 0 | 0 | 0 |
| get delayed | 240 | 240 | 240 | 240 | 240 | 0 | 0 | 0 |
| get saturated | 240 | 240 | 280 | 255 | 255 | 25 | 0 | 0 |
| get failure | 240 | 240 | 240 | 240 | 0 | 0 | 0 | 240 |
| stress normal | 5000 | 5000 | 5000 | 5000 | 5000 | 0 | 0 | 0 |
| stress largest | 5000 | 5000 | 5000 | 5000 | 5000 | 0 | 0 | 0 |
| stress boundary | 5000 | 5000 | 5000 | 5000 | 5000 | 0 | 0 | 0 |
| stress saturated | 5000 | 5000 | 5000 | 1275 | 1275 | 3725 | 0 | 0 |
| stress delayed | 5000 | 5000 | 5000 | 2390 | 2390 | 2610 | 0 | 0 |
| stress failure | 5000 | 5000 | 5000 | 5000 | 0 | 0 | 0 | 5000 |

The same code completed much faster on the repeat. Maximum writer depth varied from 94 to 27. Lower CPU during delayed drain includes waiting. It does not establish better efficiency. Combined lag stayed below recurrence on both runs, but near-threshold latency and CPU counts, uncontrolled host load, short GET samples, different processing volumes under pressure and the earlier recorder discrepancy limit causal claims. Preserve both outcomes. Evidence supports only the controlled development scope.

## Security and readiness

Review found no new input authority, destination, raw payload persistence, unbounded queue, deadline extension, retry or replay path. The parameterized read retains all authorization inputs and the writer persists the validated original schema. Existing independent validation, default-disabled activation, one submission opportunity, single consumer and failure isolation remain. No new dependencies or migrations. Logging and trace coverage is fixture-specific. Stage 4 passes the approved gates. [Stage 5](../../STAGE_5_ECHO_BOX_DESIGN.md) requires a separate owner decision.
