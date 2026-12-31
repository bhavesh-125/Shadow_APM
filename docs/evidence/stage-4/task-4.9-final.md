# Task 4.9C — Final integrated evaluation and architecture review

**Stage 4 remains incomplete. Do not start Stage 5.** All planned pairs completed in a single batch. Three mandatory performance criteria recurred. Delayed GETs crossed the scheduling and client p95 thresholds in three of five pairs each. Concurrent JSON with injected sanitizer failure crossed the client p95 threshold in three of five. The final acceptance assertion failed. No further tuning followed.

[Individual trial data](task-4.9-final-trials.csv) contains all 86 measured arms in execution order, including the seeded run, 25 live GET arms and 60 concurrent stress arms. The CSV reports unrounded-input decisions, timings rounded to six decimals, all settled memory samples, delivery, drops and per-pair effects. Empty delta cells mark unpaired or reference arms. Timing delta columns are milliseconds, CPU delta is points of one core, peak delta is MiB and relative columns are percentages. First candidate bytes are a single observed projection size, not the input size. The largest shape produced 11,056-byte candidates. Writer timing columns sum milliseconds. Empty flags for controls do not indicate separate acceptance decisions.

- **Forwarding and telemetry.** All 61,400 measured requests succeeded with one local dispatch each. The writer persisted 1,200/1,200 live GET, 60,000/60,000 concurrent JSON and 200/200 seeded observations with zero additional loss in every stress pair. The peak waiting writer depth was 90/100 in stress and 1/8 in GET. No unknown commit or observed duplicate send. These denominators exclude warm-ups, diagnostics and direct controls.
- **SHIELD.** Measured GETs had 960 enabled offers, 695 successes, 240 injected failures and 25 full drops after removing 40 successful saturation warm-ups from reported SHIELD counts. Stress had 30,000 enabled offers, 24,018 admissions, 19,018 successes, 5,000 injected failures and 5,982 full drops. None remained outstanding or expired. All 5,000 largest and all 5,000 boundary enabled requests sanitized. Seeded rejections are reported separately.
- **Resources.** Across all 60 five-cycle arms the greatest initial-to-settled growth was 3.47 MiB. No paired peak, CPU, preparation or sanitizer trigger. The highest stress preparation and sanitizer p95 values were 0.631 and 0.087 ms. Lower CPU usage during waits can result from a longer denominator and fewer accepted jobs.
- **Cross-check.** Independent recalculation from emitted rows agreed on all 50 paired trigger sets, writer and SHIELD identities, settled-sample counts and growth. No trials were removed. Earlier [failed evaluation](task-4.9.md), [investigation](task-4.9-investigation.md) and [recorder comparison](task-4.9-measurement.md) remain unchanged.

## Acceptance matrix

Counts are breaches among five pairs under the unchanged criteria. Bold marks recurrence. Dashes indicate that five-cycle growth and relative stress loss apply to stress only. All disabled and enabled live GET rows have the separate zero-loss requirement.

| Workload | Lag | Project | Sanitize | Median | p95 | CPU | Peak | Growth | Loss |
|---|---|---|---|---|---|---|---|---|---|
| get normal | 0 | 0 | 0 | 0 | 1 | 0 | 0 | — | — |
| get delayed | **3** | 0 | 0 | 2 | **3** | 0 | 0 | — | — |
| get saturated | 0 | 0 | 0 | 1 | 1 | 0 | 0 | — | — |
| get failure | 0 | 0 | 0 | 1 | 1 | 0 | 0 | — | — |
| stress normal | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| stress largest | 1 | 0 | 0 | 1 | 1 | 0 | 0 | 0 | 0 |
| stress boundary | 1 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 |
| stress saturated | 1 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| stress delayed | 2 | 0 | 0 | 2 | 2 | 0 | 0 | 0 | 0 |
| stress failure | 2 | 0 | 0 | 0 | **3** | 0 | 0 | 0 | 0 |

### Paired effects

Enabled minus disabled. Medians of paired differences in ms, percentage points of a core and MiB. Peak Δ is the largest paired increase. Growth range uses the five enabled trials.

| Workload | Lag p95 Δ | Lag Δ range | Client median Δ | Client p95 Δ | CPU Δ | Peak Δ | Five-cycle growth |
|---|---|---|---|---|---|---|---|
| get normal | -0.307 | -2.549 to 0.102 | -0.429 | -0.972 | 1.933 | 0.090 | — |
| get delayed | 2.530 | 1.861 to 2.846 | 1.676 | 6.917 | -7.591 | 0.110 | — |
| get saturated | -0.039 | -1.558 to 0.444 | 0.370 | 0.406 | 6.988 | 0.260 | — |
| get failure | 0.018 | -2.442 to 1.605 | -0.347 | 1.190 | 0.700 | 0.290 | — |
| stress normal | 0.061 | -3.217 to 1.580 | 0.304 | 1.889 | 4.752 | 0.620 | -0.390 to 0.060 |
| stress largest | 0.167 | -1.291 to 4.050 | 0.553 | 1.772 | 0.322 | 0.350 | -0.330 to 0.190 |
| stress boundary | -1.381 | -5.212 to 3.199 | -0.466 | -3.222 | 3.196 | 0.120 | -0.140 to 0.060 |
| stress saturated | -0.919 | -7.374 to 2.874 | 0.181 | -3.545 | 1.509 | 0.160 | -0.100 to 0.000 |
| stress delayed | 1.659 | -1.959 to 3.706 | 2.113 | 4.106 | -44.003 | 0.130 | -0.780 to 3.470 |
| stress failure | 1.180 | -1.184 to 2.526 | 1.668 | 5.882 | -2.303 | 0.040 | -0.170 to 0.030 |

### Persistent telemetry

GET modes share the same 240 measured disabled controls. Count that reference once. Maximum loss difference is in percentage points and uses each matched trial separately.

| Workload | Requests per state | Saved off | Saved on | Drops off | Drops on | Peak off | Peak on | Max loss Δ |
|---|---|---|---|---|---|---|---|---|
| get normal | 240 | 240 | 240 | 0 | 0 | 1 | 1 | 0.000 |
| get delayed | 240 | 240 | 240 | 0 | 0 | 1 | 1 | 0.000 |
| get saturated | 240 | 240 | 240 | 0 | 0 | 1 | 1 | 0.000 |
| get failure | 240 | 240 | 240 | 0 | 0 | 1 | 1 | 0.000 |
| stress normal | 5000 | 5000 | 5000 | 0 | 0 | 74 | 90 | 0.000 |
| stress largest | 5000 | 5000 | 5000 | 0 | 0 | 67 | 89 | 0.000 |
| stress boundary | 5000 | 5000 | 5000 | 0 | 0 | 68 | 75 | 0.000 |
| stress saturated | 5000 | 5000 | 5000 | 0 | 0 | 77 | 61 | 0.000 |
| stress delayed | 5000 | 5000 | 5000 | 0 | 0 | 71 | 85 | 0.000 |
| stress failure | 5000 | 5000 | 5000 | 0 | 0 | 81 | 73 | 0.000 |

### SHIELD accounting

Enabled rows only. Saturated GET includes 40 carried warm-up offers across the five rotations. Peak excludes the active consumer. Times give the maximum of the five synchronous p95 values in ms. A reduced processing count affects cost comparisons.

| Workload | Offered | Accepted | Successful | Full | Expired | Injected failure | Peak | Prepare | Sanitize |
|---|---|---|---|---|---|---|---|---|---|
| get normal | 240 | 240 | 240 | 0 | 0 | 0 | 1 | 0.122 | 0.031 |
| get delayed | 240 | 240 | 240 | 0 | 0 | 0 | 15 | 0.241 | 0.043 |
| get saturated | 280 | 255 | 255 | 25 | 0 | 0 | 50 | 0.153 | 0.011 |
| get failure | 240 | 240 | 0 | 0 | 0 | 240 | 1 | 0.116 | 0.004 |
| stress normal | 5000 | 5000 | 5000 | 0 | 0 | 0 | 4 | 0.154 | 0.038 |
| stress largest | 5000 | 5000 | 5000 | 0 | 0 | 0 | 4 | 0.402 | 0.087 |
| stress boundary | 5000 | 5000 | 5000 | 0 | 0 | 0 | 4 | 0.631 | 0.036 |
| stress saturated | 5000 | 1275 | 1275 | 3725 | 0 | 0 | 50 | 0.149 | 0.036 |
| stress delayed | 5000 | 2743 | 2743 | 2257 | 0 | 0 | 50 | 0.176 | 0.082 |
| stress failure | 5000 | 5000 | 0 | 0 | 0 | 5000 | 4 | 0.166 | 0.004 |

### Injected failure under concurrent stress

| Pair | Disabled client p95 | Enabled client p95 | Δ ms | Δ % | Lag Δ | CPU Δ | Writer peak off / on | Flags |
|---|---|---|---|---|---|---|---|---|
| 1 | 41.448 | 42.844 | 1.397 | 3.370 | 1.180 | -4.711 | 80 / 67 | none |
| 2 | 34.641 | 42.094 | 7.453 | 21.514 | 2.526 | 9.027 | 42 / 68 | lag, p95 |
| 3 | 35.775 | 41.657 | 5.882 | 16.440 | 1.129 | 7.660 | 37 / 73 | p95 |
| 4 | 41.078 | 38.704 | -2.374 | -5.780 | -1.184 | -2.303 | 81 / 69 | none |
| 5 | 32.986 | 39.086 | 6.100 | 18.492 | 2.283 | -8.753 | 58 / 62 | lag, p95 |

The client p95 threshold recurred in pairs 2, 3 and 5 even without the deliberate 20 ms wait. The injected exception timer measured at most 0.004 ms p95. It ends before worker exception accounting. The writer queue peaked higher in those three enabled arms but remained below capacity. All 10,000 observations in the five failure pairs persisted. Timing alone cannot assign the increase to exception handling, shared CPU, registry scheduling or writer contention. Include a matched failure-path control and request-stage attribution in any approved follow-up.

### Delayed GET comparison for review

| Pair | Disabled lag p95 | Delayed lag p95 | Δ ms | Client p95 Δ ms | Client p95 Δ % | Prepare p95 | Sanitize p95 | Flags |
|---|---|---|---|---|---|---|---|---|
| 1 | 4.719 | 6.637 | 1.918 | -8.956 | -26.113 | 0.102 | 0.031 | none |
| 2 | 6.186 | 8.716 | 2.530 | -14.278 | -40.681 | 0.089 | 0.039 | lag |
| 3 | 3.823 | 6.669 | 2.846 | 6.917 | 29.572 | 0.146 | 0.041 | lag, median, p95 |
| 4 | 3.693 | 5.554 | 1.861 | 15.626 | 65.598 | 0.241 | 0.035 | p95 |
| 5 | 4.017 | 6.723 | 2.706 | 11.889 | 47.478 | 0.137 | 0.043 | lag, median, p95 |

The scheduling threshold recurred in pairs 2, 3 and 5. The client p95 threshold recurred in 3, 4 and 5. The two sets overlap only twice. Pair two had a lag increase despite a substantial client p95 decrease. Pair four had a large client p95 increase with lag below the trigger. Client time ends before post-response drain. These observations rule out interpreting all of the client tail as time spent waiting for that drain.

### Alternatives requiring owner review

1. **Keep the deployed default disabled.** This is the lowest-risk current choice. The five disabled live controls preserved 240/240 responses and telemetry rows. The normal enabled GET arm had no recurring combined lag increase, but normal traffic alone cannot clear the delayed case.
2. **Retain the hard gate and improve attribution before considering further code changes.** Use an independently controlled repeat with matched host conditions, per-request phase boundaries and a separate matched-duration timer control. Use the existing combined measurement for decisions and keep the diagnostic series separate. The 4.9A timer-only control crossed in 3/5, while its normal SHIELD control crossed in 0/5. The final burst and delay outcomes need separate analysis because injected sleep and reduced candidate processing volume differ. This option adds measurement cost and cannot by itself resolve the gate.
3. **Consider scheduling isolation only under a new architecture review.** The current single-loop design eliminates inter-worker handoff but shares wake-ups with the writer and request tasks. Moving work across an isolation boundary could change timer contention, but adds copies, privacy exposure, lifecycle coordination and resource costs. That alternative was neither implemented nor benchmarked. No evidence guarantees it would address the client p95 result. Avoid trading away privacy, per-item fairness, capture coverage or pressure limits.

No trigger has been relaxed. Shortening the delay, changing OS timers, keeping the loop busy or excluding tail samples would change the experiment. No such workaround was used.

### Threats to validity

One local Windows machine, shared CPU and memory accounting, existing demo data for read-only traffic, short GET samples, synthetic ASGI writes and a single host timer implementation limit generalization. The reference probe samples process memory and can perturb scheduling. Disabled live controls are shared within a rotation. Measurements across independent runs are noisy, and the revised recorder can change observed tail rankings. Synchronous p95 thresholds cannot exclude individual slow operations. Cooperative delays model waiting, not arbitrary synchronous blocking. Queue-age drops, processing failures and overload reduce successful work. No specific cause of historical telemetry degradation or current latency variance is established. Finite synthetic verification does not imply production readiness or universal compatibility.

## Investigation before changes

Twenty arms repeated the [4.9B comparison](task-4.9-measurement.md) with the same seed, policies, 8 warm-ups, 48 measured requests, serial GETs and alternating adjacent order. Each of 960 measured GETs persisted and all 480 delayed captures completed. To localize client p95, wrappers measured client GET, registry await and proxy transport through response headers. The three arrays align by request order because only one request was active. The component columns use the request ranked 46th of 48 by the wrapped client duration. Residual includes remaining client/network work, body buffering, response processing and scheduling. It is not a direct measurement of SHIELD work. Each harness's own p95 is independently calculated and can differ slightly. Only split arms expose drain timings. Instrumentation can perturb these diagnostics and was absent from the final matrix.

| Pair | Variant | Mode | Client p95 | Wrapped p95 | Upstream | Registry | Residual | Lag p95 | Drain ms | Drain n | Drain lag p95 | Prepare p95 | Sanitize p95 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | ref | off | 24.575 | 24.570 | 12.498 | 2.862 | 9.210 | 3.977 | — | — | — | — | — |
| 1 | split | off | 35.934 | 35.929 | 16.253 | 4.126 | 15.550 | 6.286 | 0.013 | 0 | — | — | — |
| 1 | split | delayed | 23.402 | 23.398 | 10.596 | 3.672 | 9.129 | 8.523 | 175.928 | 16 | 9.086 | 0.167 | 0.167 |
| 1 | ref | delayed | 25.613 | 25.609 | 11.516 | 3.422 | 10.670 | 7.942 | — | — | — | 0.183 | 0.298 |
| 2 | ref | delayed | 26.040 | 26.035 | 10.571 | 3.310 | 12.153 | 6.352 | — | — | — | 0.198 | 0.266 |
| 2 | split | delayed | 23.450 | 23.445 | 10.969 | 2.277 | 10.199 | 8.030 | 207.370 | 19 | 8.880 | 0.162 | 0.235 |
| 2 | split | off | 23.686 | 23.680 | 9.696 | 2.825 | 11.160 | 3.837 | 0.006 | 0 | — | — | — |
| 2 | ref | off | 23.960 | 23.954 | 10.238 | 2.758 | 10.958 | 3.655 | — | — | — | — | — |
| 3 | ref | off | 38.778 | 38.770 | 16.651 | 4.072 | 18.048 | 6.944 | — | — | — | — | — |
| 3 | split | off | 25.164 | 25.159 | 10.857 | 2.505 | 11.797 | 4.127 | 0.006 | 0 | — | — | — |
| 3 | split | delayed | 23.683 | 23.679 | 10.931 | 2.408 | 10.339 | 8.506 | 193.974 | 17 | 9.211 | 0.149 | 0.234 |
| 3 | ref | delayed | 25.797 | 25.792 | 11.067 | 2.659 | 12.066 | 6.795 | — | — | — | 0.152 | 0.186 |
| 4 | ref | delayed | 22.732 | 22.727 | 10.683 | 2.663 | 9.381 | 10.895 | — | — | — | 0.195 | 0.248 |
| 4 | split | delayed | 20.692 | 20.683 | 5.362 | 3.146 | 12.174 | 11.543 | 500.373 | 31 | 13.969 | 0.158 | 0.290 |
| 4 | split | off | 27.311 | 27.305 | 12.617 | 3.043 | 11.645 | 5.405 | 0.006 | 0 | — | — | — |
| 4 | ref | off | 23.226 | 23.221 | 11.336 | 2.629 | 9.255 | 4.312 | — | — | — | — | — |
| 5 | ref | off | 25.983 | 25.977 | 11.852 | 3.500 | 10.625 | 3.510 | — | — | — | — | — |
| 5 | split | off | 26.849 | 26.843 | 12.724 | 3.250 | 10.869 | 5.008 | 0.006 | 0 | — | — | — |
| 5 | split | delayed | 40.264 | 40.252 | 7.710 | 4.761 | 27.781 | 7.059 | 58.244 | 6 | 10.509 | 0.289 | 0.231 |
| 5 | ref | delayed | 26.920 | 26.915 | 11.928 | 2.402 | 12.585 | 6.552 | — | — | — | 0.175 | 0.185 |

The reference disabled arm in block three reached 38.778 ms p95 with roughly 16.7 ms upstream and 18.0 ms residual at the ranked request. In block five the split delayed arm reached about 40.3 ms despite only 7.7 ms upstream and about 27.8 ms residual. A large tail can occur without capture. The small synchronous preparation and sanitizer p95s do not establish a mechanism for these multi-millisecond swings. Separate runs and the changing request rank prevent causal attribution to a recorder. The earlier reference latency discrepancy remains relevant.

The [4.9A timer controls](task-4.9-investigation.md) crossed the combined threshold in three of five timer-only pairs. In this fresh investigation delayed split arms continued draining for about 58–500 ms. During drain there are fewer request-related I/O completions to wake the loop. Actual late timer resumes were measured, but OS scheduling was not traced. Neither shortening the 20 ms artificial delay nor dropping post-response samples would test the approved condition. No timer settings were changed.

## Bounded changes and controls

Only two application files changed in this batch.

- In [policy.py](../../../backend/app/shield/policy.py), compile compact UTF-8 lengths once for a bodyless GET with no query key and query action remove. Its policy determines every serialized value except the fixed-width validated UUID. This extends the existing POST size mechanism. Query-bearing bindings retain actual size measurement. Independent route, UUID, media, empty query, body and byte-limit checks still run at projection, submission, consumption and output. Exact-limit, one-byte-under and corrupt metadata/body tests cover both envelopes.
- In [worker.py](../../../backend/app/shield/worker.py), retain the zero-delay yield between ready items. When no item waits, the next queue get already suspends the only consumer. The same event loop owns the queue and there is no intervening await. A new test checks competing callbacks run between queued items. The existing shutdown, cancellation, expiry and failure tests passed. No new threads, executors, workers, capacity, retries, timers or sinks.

Local Python 3.13.1 timings in microseconds per iteration. Five blocks of 1,000 iterations with a prebuilt valid metadata object. Chain includes project_validated, independent admission validation and sanitization with candidate and output validation. The size-only reference directly measures the unchanged fits function. The isolated scheduling probe records the number and cumulative elapsed time of worker sleeps across 500 single-item handoffs. These measure work eliminated in these paths, not expected end-to-end latency savings.

| Host run | Chain, all five means | Median | Direct fits, all five means | Dynamic fits calls per chain | Empty-queue yields |
|---|---|---:|---|---:|---:|
| Before | 142.623, 103.093, 105.201, 104.283, 110.463 | 105.201 | 21.025, 20.895, 22.286, 21.971, 20.908 | 4 | 500 |
| After | 13.676, 12.807, 13.046, 12.596, 12.517 | 12.807 | 21.168, 23.814, 20.233, 19.862, 18.872 | 0 | 0 |

The original sleeps spanned 9.057 ms in aggregate including other runnable work. These changes remove measured overhead. They cannot eliminate the artificial timer interval or guarantee faster Windows wake-ups. No changes followed individual matrix outcomes.

## Final methodology

The [batch runner](../../../backend/tests/shield_final.py) uses the unchanged [original arm and breach function](../../../backend/tests/shield_evaluation.py). Only the investigation used the split recorder. The final runner collects all five blocks and all workloads before applying recurrence, per the owner's instruction to complete the matrix. The original immediate fidelity, dispatch, output and counter assertions remain active. No discarded trials. No forwarding-only substitution.

- **GET.** The corrected original MovieBookingAPI and dependency ran on loopback 9001/9101. Real Uvicorn proxy, seed 17, serial 8 warm-ups and 48 measured reads per arm. Five rotations, with the first three retaining the Stage 3-compatible design. Each rotation shares one disabled baseline across normal, 20 ms cooperative delay, saturation and injected sanitizer failure. Warm-up work is held in the saturated arm to exercise 50 waiting slots plus one active candidate. Other modes drain warm-up work separately. Direct controls give response body and content type. Status, original target, empty body and distinct dispatch/response IDs are asserted.
- **JSON stress.** Actual integrated FastAPI ASGI proxy, registry lookup and isolated persistent writer. A fresh synthetic transport per arm returns an ETag and body after an 8 ms wait. No write reaches a business application. Four concurrent clients, 20 warm-ups and five drain cycles of 200 requests each. Five pairs per condition. Disabled first in odd pairs, enabled first in even pairs. Synthetic JSON normal and the three fault modes use a small replacement field. Largest uses the 128-node policy with 123 email replacements in four sections, a 65,536-byte input including whitespace and a smaller projected candidate. Boundary separately exercises a padded simple input and artificial exact 65,536-byte candidate and output size checks in preparation. Artificial envelopes never enter the queue. These remain synthetic upper limits.
- **Limits.** Eight waiting telemetry slots for GET and the pre-existing 100 for stress and seeded JSON. One SHIELD consumer, 50 waiting slots, two-second age check, one-second cooperative stop. Saturation holds processing until responses finish. Delayed arms sleep before the queue-age check, including when an entry has expired. Expiry and full drops are operational losses. Failure injects an error inside sanitization. Each eligible request gets one submission opportunity.
- **Timing.** Process CPU through SHIELD drain divided by the corresponding elapsed time, reported in points of one core. Throughput excludes drain. Original 5 ms sleep probe includes post-response SHIELD drain, excluding remaining writer drain and settling. CPU and working set cover Python client, proxy and local writer but exclude PostgreSQL and external demo services. Client median uses middle-pair averaging. Other percentiles use nearest rank. Peak is sampled. Settled working set follows drain, 50 ms and explicit collection. Growth is final settled minus initial. Results include test bookkeeping. The eight-way retention check measures temporary shallow container bytes separately.
- **Criteria.** Combined lag p95 increase ≥2 ms. Projection or synchronous sanitization p95 >2 ms. Client median ≥10% and ≥1 ms or p95 ≥15% and ≥2 ms. CPU increase ≥15 points, peak increase ≥32 MiB, five-cycle retained growth >5 MiB. Zero normal nonsaturated telemetry loss. Under concurrent stress, additional loss >1 percentage point is a breach. Three in five pairs triggers review. No duplicate sends, unapproved outputs, prohibited leaks or forwarding regressions permitted.

## Privacy, forwarding and retention

The seeded arm used seed 49 and 200 shuffled synthetic POSTs. Of 450 distinct private markers, zero were observed in inspected candidates or outputs. All 150 eligible records removed the private token, substituted the identifier and preserved the approved status. Over-redaction was 0/150. The other 50/50 records contained undeclared fields and were rejected in full. Unapproved outputs were 0/150 emitted. Operational loss was 0/150 offers. Successful sanitization was 150/200 inputs, or 150/150 eligible. Each request reached the authorized controlled transport once with the original bytes. The writer persisted all 200.

The fresh live regression separately verified both independent profiles, credential exclusion and the original logging, trace export, exception, telemetry and evidence boundaries using synthetic markers. The integration and isolation tests repeated original byte and response fidelity, one-send behavior, pause and failure isolation, registry denial, queue saturation, stale policy, shutdown and reference release. The concurrent held POST test checked four disconnects, four deadlines and an immediate write failure, nine uncertain writes with distinct attempts, nine successful captures and nine persisted observations. No retry or real purchase was introduced. No disclosure was observed on tested surfaces. These limited fixtures cannot establish universal anonymization.

Eight concurrent requests per registry barrier case, 100 ms hold. The first four held eight parse slots and 2,220,160 aggregate shallow container bytes each. The other four held no parse slots. Every slot cleared. Only eligible slow requests queued projected bodies. A pending disconnect can suppress capture even when the original transport starts.

| Case | Input bytes | Slot duration ms | Process MiB before / held / after |
|---|---:|---:|---|
| Slow | 65536 | 108.03–137.65 | 105.87 / 109.10 / 108.17 |
| Denial | 65536 | 110.97–138.84 | 108.18 / 109.74 / 106.96 |
| Cancellation | 65536 | 105.28–131.48 | 107.09 / 109.24 / 106.85 |
| Pending disconnect | 65536 | 112.24–136.66 | 106.92 / 109.33 / 106.83 |
| Unavailable | 65536 | — | 106.89 / 107.91 / 107.94 |
| Disabled | 65536 | — | 107.95 / 108.46 / 108.49 |
| Above capture ceiling | 65537 | — | 108.50 / 109.16 / 109.18 |
| Forwarding maximum | 1048576 | — | 108.09 / 116.84 / 116.84 |

These point samples include allocator behavior and test references. The 1 MiB result is separate from the five-cycle retained-growth gate.

## Environment and commands

Windows 11 build 26300, AMD Ryzen 5 4600H, 12 logical processors, CPython 3.13.1, PostgreSQL 16.13. Both virtual environment distribution snapshots match [the earlier manifest](task-4.9.md#environment-and-reproducibility), including OpenTelemetry SDK 1.46.1 for the demo. SHA-256 over sorted relative Python paths, zero delimiters and source bytes, using the same convention as 4.9, yielded the following values before the final matrix.

```text
backend/app 3238536b0c31831c740e3e0e91bcf19474466dfdb8c16010bec0923203529d4c
backend/tests e84dedd9add3c1f1f936bb6dbe6e4b7cb251387692941be662338087f6ba6a49
app 1b8bcc5b2ba5c20858d4b7f486e0a6269b22b2ba2b74fe05d5b410443d0d3c74
common 281caa66abbf130f8ff6d70677b99ef8b43f2b0325edc1aadb8e56731216e0de
deps 1d101d0862b3535083f94a77218490f675c334fe459d7f43caf73a5a865a681a
```

The demo application, common and dependency digests match the previous evaluation. The already-running original handled pre-change read-only diagnostics. To let fresh fixtures bind, only the original listeners on 9001/9101 were stopped after checking their exact interpreter, Uvicorn arguments and parent IDs. Both original services were restored with the same local paths before final measurement. Both original and sandbox passed health and correlated route-template trace checks. No independent source, local .env, dependency, queue limit, migration or primary database changes.

PowerShell from ShadowAPM unless specified. The first diagnostic command collected the two tests present before test_complete_matrix was added. To reproduce only that investigation, explicitly select test_cost and test_attribution. No diagnostic instrumentation ran in the final matrix.

```powershell
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py start
.venv\Scripts\python.exe -B -c "from backend.tests import stage3_cluster as c
with c.psycopg.connect(dbname=c.NAME, **c.connection_options()) as db:
    c.verify(db)
    print(c.NAME, c.connection_options()['port'],db.info.server_version)"
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no -s backend/tests/shield_final.py
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no -s backend/tests/shield_final.py::test_cost backend/tests/test_shield_privacy.py backend/tests/test_shield_worker.py
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no -s backend/tests/shield_final.py::test_cost backend/tests/test_shield_privacy.py backend/tests/test_shield_worker.py
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
$env:SHADOWAPM_EVALUATE = '1'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no -s backend/tests/test_shield_isolation.py backend/tests/test_shield_live.py backend/tests/test_shield_integration.py
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
$env:SHADOWAPM_EVALUATE = '1'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no
# MovieBookingAPI root, separate shell
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no
# MovieBookingAPI root, original service restoration
foreach($name in 'original') {
    $offset=if($name -eq 'original'){1}else{2}
    $env:DEPS_INSTANCE_NAME=$name
    $env:MOVIE_INSTANCE_NAME=$name
    $env:DEPS_DB_PATH="data/$name-deps.db"
    $env:MOVIE_DB_PATH="data/$name-app.db"
    $env:MOVIE_DEPS_URL="http://127.0.0.1:$(9100+$offset)"
    foreach($module in 'deps','app'){
        $portNumber=if($module -eq 'deps'){9100+$offset}else{9000+$offset}
        if(Get-NetTCPConnection -State Listen -LocalPort $portNumber -ErrorAction SilentlyContinue){throw 'busy'}
        $service=Start-Process -FilePath (Resolve-Path .venv/Scripts/python.exe) -WorkingDirectory (Get-Location).Path -ArgumentList '-B','-m','uvicorn',"$module.main:create_app",'--factory','--host','127.0.0.1','--port',$portNumber -WindowStyle Hidden -PassThru
        Write-Output $service.Id
    }
}
Start-Sleep -Seconds 4
# ShadowAPM root
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no -s backend/tests/shield_final.py::test_complete_matrix
.venv\Scripts\python.exe -B -c "from backend.tests import stage3_cluster as c
with c.psycopg.connect(dbname=c.NAME, **c.connection_options()) as db:
    c.verify(db)
    print(c.NAME, c.connection_options()['port'],db.info.server_version)"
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

| Run | Result | Seconds |
|---|---|---:|
| Pre-change diagnostics | 2 passed | 53.93 |
| Initial sandbox cost, privacy and worker check | 46 passed, 1 setup error | 4.09 |
| Identical host command | 47 passed | 3.32 |
| Isolation, live and integration | 39 passed | 26.76 |
| Full ShadowAPM | 408 passed | 130.51 |
| Full MovieBookingAPI | 21 passed | 15.42 |
| Complete reference matrix | 1 failed at final recurrence assertion | 652.29 |

No tests were skipped. Each pytest invocation reported the existing TestClient deprecation. The full ShadowAPM suite also reported the HTTP 422 deprecation. The initial focused command ran in a remapped sandbox without the retained fixture port file. Its successful host repeat used the same arguments. The 408 default tests include the previous 406 and two additional regression cases. The opt-in matrix failure is separate from this baseline.

The isolated PostgreSQL identity checks returned shadowapm_stage3_test on port 64213 and version 160013. Shutdown succeeded. The primary read-only query returned shadowapm and c728c4191c0a. The original reference file's byte digest differs from 4.9B only in its terminal newline. Replacing the last LF with CRLF in memory reproduces the recorded 4.9B digest. Its normalized source matched the previous reference. No reference harness edits were made in this batch.
