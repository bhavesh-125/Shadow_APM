# Task 4.9B — Measurement harness correction

**The combined scheduling gate remains failed.** The owner accepted [4.9A](task-4.9-investigation.md) and authorized only a measurement correction and validation. The [original experiment](task-4.9.md), earlier diagnostics and reference harness remain intact. No final matrix, runtime optimization or Stage 5 work was performed.

## Decision

Both variants crossed the combined p95 scheduling trigger in the same three blocks. Changing only the recorder within each capture state produced no recurring increase under the approved one-sided triggers. This supports use of the split for diagnosis. Five noisy pairs cannot establish equivalence. The reference also showed a recurring client p95 breach that must remain open.

| Block | Reference delayed minus disabled lag p95 | Revised delayed minus disabled lag p95 | Revised forwarding-only difference | Revised delayed drain samples / combined |
|---|---:|---:|---:|---:|
| 1 | +2.689 | +4.451 | +0.716 | 18 / 149 |
| 2 | +4.520 | +3.187 | −1.392 | 22 / 157 |
| 3 | +4.471 | +4.198 | −1.679 | 32 / 141 |
| 4 | +1.764 | +1.799 | +0.542 | 13 / 156 |
| 5 | +1.691 | +0.493 | +0.493 | 1 / 158 |

The first three revised delayed drains lasted 215.582, 242.778 and 363.589 ms. Their lag p95s were 13.999, 8.871 and 8.734 ms. In block five, the 6.371 ms drain contained just one sample. Forwarding-only lag never rose by 2 ms in these revised pairs. The combined gate still includes all of those drain observations. A different sample mix can change the aggregate percentile. This finding cannot determine the cause of late wake-ups or excuse a failed criterion.

| Comparison | Lag | Client median | Client p95 | CPU | Peak memory | Projection | Sanitizer |
|---|---:|---:|---:|---:|---:|---:|---:|
| Revised minus reference, disabled | 0/5 | 1/5 | 1/5 | 0/5 | 0/5 | 0/5 | 0/5 |
| Revised minus reference, delayed | 0/5 | 1/5 | 1/5 | 1/5 | 0/5 | 0/5 | 0/5 |
| Delayed minus disabled, reference | **3/5** | 2/5 | **3/5** | 0/5 | 0/5 | 0/5 | 0/5 |
| Delayed minus disabled, revised | **3/5** | 2/5 | 1/5 | 0/5 | 0/5 | 0/5 | 0/5 |

In four of five delayed comparisons revised client p95 was lower than reference by 5.184–10.688 ms. In the fifth it was higher by 11.193 ms. Shared host load, timer behavior, ordering and limited sampling remain confounders. Neither harness should be selected on the basis of the more favorable latency count. Keep both results for owner review.

## Correction and controls

- The separate [timing variant](../../../backend/tests/shield_measurement.py) mirrors the original arm, sharing its endpoint and workload definitions. The [validation runner](../../../backend/tests/shield_measurement_check.py) imports the unchanged reference arm and breach function. The reference file SHA-256 before and after was 51dfbec9fe45e1dc47afee1b4f36762d4078132bbefe430e0e0d069cdde4ac8f. The separate arm avoids modifying the control. Keep its request logic synchronized if the original changes.
- Three preallocated double arrays store monotonic start, wake and working-set samples. Capacity is 8,192 samples per arm including monitored warm-up, or 192 KiB of array storage. This changes no application queue. Probe exceptions and exhaustion invalidate the run. A single count marks each final response boundary without restarting the monitor. Rich GC, allocation and nested validation hooks remain in the separate 4.9A investigation.
- The 5 ms sleep, original memory sampler, client timings, projection and sanitizer timings, CPU window, SHIELD drain, writer join, settling period and explicit collection are retained. The last pending sleep at cancellation is incomplete, as in the reference. The recorder computes elapsed sleep minus 5 ms after settling. It excludes monitored warm-up from measured peak and lag. It pools measured samples across cycles before taking nearest-rank percentiles. Empty phase percentiles are unavailable. Combined lag remains the value passed to the original gate.
- Five paired blocks on the corrected local MovieBookingAPI used the seed 17 read-only GET plan. Each block ran four arms. Disabled and delayed ordering alternated. Within each state adjacent reference and revised arms exchanged order across blocks. Each arm used eight warm-ups and 48 sequential measured reads. The artificial consumer delay stayed at 20 ms. Original capacities remained eight waiting telemetry items and 50 waiting SHIELD items plus one active. Both variants kept the real registry and PostgreSQL persistence.
- All 960 measured reads matched direct status, body and content type with unique correlation IDs per arm, original targets, empty request bodies, one send each and 960 persisted rows. Warm-ups added 160 reads outside these totals. All 480 measured delayed offers completed successfully. Disabled arms had no SHIELD worker. No duplicate dispatch, loss or forwarding error was observed. All 1,440 measured revised scheduling samples reconciled across phases.
- Original criteria remain ≥2 ms p95 lag increase, >2 ms synchronous preparation or sanitization, median ≥10% and ≥1 ms, client p95 ≥15% and ≥2 ms, CPU ≥15 points, peak ≥32 MiB, growth >5 MiB across five settled cycles, zero normal loss and >1 percentage point of additional stress loss as a trigger. Recurrence remains three in five. No privacy, timeout, disconnect or single-send criterion changed. These comparisons do not evaluate the full retained-memory, stress, privacy or failure-isolation matrix.

## Commands and verification

PowerShell at the ShadowAPM root. The six offline cases covered pooling across five cycles, warm-up exclusion, drain-only gate sensitivity, phase edges, overflow, incomplete samples and threshold boundaries. They passed in 0.91 s with the live check deselected. The full validation file passed seven tests in 53.69 s with no failures or skips. Both invocations emitted the existing TestClient deprecation. The live assertion checks measurement integrity, accounting and forwarding, while reporting recurring performance flags separately. A green validation test does not clear those flags.

```powershell
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no backend/tests/shield_measurement_check.py -k 'not paired_harness'
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py start
.venv\Scripts\python.exe -B -c "from backend.tests import stage3_cluster as c
with c.psycopg.connect(dbname=c.NAME, **c.connection_options()) as db:
    c.verify(db)
    print(c.NAME, c.connection_options()['port'],db.info.server_version)"
foreach($portNumber in 9001,9101){Invoke-RestMethod "http://127.0.0.1:$portNumber/health"}
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no -s backend/tests/shield_measurement_check.py
.venv\Scripts\python.exe -B -c "from backend.tests import stage3_cluster as c
with c.psycopg.connect(dbname=c.NAME, **c.connection_options()) as db:
    c.verify(db)
    print(c.NAME, c.connection_options()['port'],db.info.server_version)"
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py stop
Get-FileHash backend/tests/shield_evaluation.py
git diff --check
git diff --cached --stat
git status --short --branch --untracked-files=all
```

The retained shadowapm_stage3_test fixture on port 64213 passed identity checks before and after validation and stopped successfully. Both original demo endpoints returned healthy identities. No primary writes, migrations, environment file changes, independent application edits or changes to runtime code. The 406 and 21 regression baselines remain historical. Await architecture review before further work.

## Individual measurements

Each arm had 48 measured responses, unique dispatch IDs and persisted rows. B and D identify the reference with capture disabled and delayed, respectively. C and L identify the corresponding corrected arms. Rows follow execution order. Times are milliseconds, CPU is percent of one logical core, peak working set is MiB and throughput is requests per second.

| Arm | Client median | p95 | Max | Req/s | CPU ms | CPU % | Peak | Lag p95 | p99 | Max | Prepare p95 | Sanitize p95 | SHIELD peak | Writer peak |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1B | 17.274 | 24.119 | 25.004 | 53.828 | 687.500 | 77.096 | 108.360 | 3.667 | 4.658 | 5.346 | — | — | 0 | 1 |
| 1C | 16.920 | 24.606 | 26.573 | 54.704 | 625.000 | 71.229 | 108.670 | 3.898 | 7.592 | 8.570 | — | — | 0 | 1 |
| 1L | 17.438 | 23.678 | 27.289 | 53.060 | 718.750 | 64.162 | 108.750 | 8.349 | 9.868 | 13.999 | 0.178 | 0.178 | 8 | 1 |
| 1D | 20.969 | 32.705 | 34.845 | 45.406 | 953.125 | 82.130 | 108.780 | 6.356 | 9.167 | 9.182 | 0.281 | 0.228 | 4 | 1 |
| 2D | 17.161 | 29.940 | 47.098 | 48.501 | 921.875 | 75.158 | 108.790 | 8.817 | 10.806 | 11.538 | 0.200 | 0.287 | 9 | 1 |
| 2L | 17.252 | 23.848 | 24.526 | 54.149 | 625.000 | 55.348 | 108.860 | 8.307 | 8.871 | 10.794 | 0.182 | 0.274 | 9 | 1 |
| 2C | 25.012 | 35.724 | 36.770 | 39.980 | 984.375 | 81.989 | 108.870 | 5.121 | 9.618 | 10.326 | — | — | 0 | 1 |
| 2B | 17.296 | 23.949 | 27.094 | 53.424 | 687.500 | 76.518 | 108.870 | 4.297 | 5.934 | 8.324 | — | — | 0 | 1 |
| 3B | 17.241 | 23.263 | 23.634 | 54.698 | 734.375 | 83.684 | 108.890 | 3.935 | 8.276 | 9.408 | — | — | 0 | 1 |
| 3C | 16.225 | 22.670 | 23.883 | 56.763 | 781.250 | 92.387 | 109.000 | 4.337 | 7.004 | 7.731 | — | — | 0 | 1 |
| 3L | 14.242 | 20.002 | 20.230 | 66.179 | 625.000 | 57.398 | 109.010 | 8.535 | 8.734 | 8.738 | 0.194 | 0.295 | 15 | 1 |
| 3D | 18.054 | 25.186 | 25.960 | 51.626 | 656.250 | 58.568 | 109.020 | 8.407 | 10.261 | 10.433 | 0.184 | 0.289 | 7 | 1 |
| 4D | 27.692 | 37.523 | 43.223 | 33.827 | 1125.000 | 78.864 | 109.030 | 5.476 | 8.940 | 9.191 | 0.306 | 0.275 | 1 | 1 |
| 4L | 19.096 | 26.834 | 34.713 | 47.878 | 796.875 | 70.215 | 110.860 | 5.845 | 8.583 | 8.704 | 0.188 | 0.182 | 5 | 1 |
| 4C | 17.333 | 23.946 | 24.488 | 53.670 | 734.375 | 82.112 | 110.860 | 4.046 | 7.897 | 8.588 | — | — | 0 | 1 |
| 4B | 17.011 | 23.039 | 23.574 | 54.968 | 671.875 | 76.941 | 110.860 | 3.713 | 7.772 | 8.472 | — | — | 0 | 1 |
| 5B | 27.481 | 34.877 | 35.546 | 34.768 | 1078.125 | 78.093 | 110.860 | 5.796 | 8.261 | 10.274 | — | — | 0 | 1 |
| 5C | 17.018 | 24.047 | 29.010 | 54.161 | 734.375 | 82.862 | 110.860 | 3.942 | 5.032 | 6.848 | — | — | 0 | 1 |
| 5L | 23.274 | 34.930 | 38.471 | 42.919 | 921.875 | 81.963 | 110.860 | 4.436 | 6.697 | 7.479 | 0.247 | 0.280 | 5 | 1 |
| 5D | 17.504 | 23.737 | 25.490 | 53.765 | 718.750 | 64.937 | 110.860 | 7.487 | 10.165 | 10.638 | 0.176 | 0.217 | 8 | 1 |

## Paired differences

Second arm minus first using unrounded values. B → C and D → L measure recorder sensitivity under matching capture conditions. B → D and C → L measure the delayed effect within each harness. Flags come directly from the original breach function.

| Pair | Lag p95 Δ | Median Δ | Median % | p95 Δ | p95 % | CPU points Δ | Peak Δ | Flags |
|---|---|---|---|---|---|---|---|---|
| 1B → 1C | 0.231 | -0.354 | -2.048 | 0.487 | 2.017 | -5.867 | 0.310 | none |
| 1D → 1L | 1.993 | -3.531 | -16.838 | -9.027 | -27.600 | -17.968 | -0.030 | none |
| 1B → 1D | 2.689 | 3.695 | 21.391 | 8.585 | 35.594 | 5.034 | 0.420 | lag, median, p95 |
| 1C → 1L | 4.451 | 0.518 | 3.061 | -0.928 | -3.772 | -7.067 | 0.080 | lag |
| 2B → 2C | 0.824 | 7.716 | 44.609 | 11.775 | 49.169 | 5.471 | 0.000 | median, p95 |
| 2D → 2L | -0.510 | 0.091 | 0.532 | -6.093 | -20.350 | -19.810 | 0.070 | none |
| 2B → 2D | 4.520 | -0.136 | -0.784 | 5.992 | 25.019 | -1.360 | -0.080 | lag, p95 |
| 2C → 2L | 3.187 | -7.760 | -31.025 | -11.876 | -33.245 | -26.641 | -0.010 | lag |
| 3B → 3C | 0.402 | -1.016 | -5.894 | -0.593 | -2.548 | 8.703 | 0.110 | none |
| 3D → 3L | 0.128 | -3.812 | -21.114 | -5.184 | -20.584 | -1.171 | -0.010 | none |
| 3B → 3D | 4.471 | 0.813 | 4.713 | 1.923 | 8.266 | -25.116 | 0.130 | lag |
| 3C → 3L | 4.198 | -1.983 | -12.222 | -2.669 | -11.771 | -34.990 | 0.010 | lag |
| 4B → 4C | 0.333 | 0.322 | 1.894 | 0.907 | 3.937 | 5.171 | 0.000 | none |
| 4D → 4L | 0.369 | -8.596 | -31.040 | -10.688 | -28.485 | -8.650 | 1.830 | none |
| 4B → 4D | 1.764 | 10.681 | 62.786 | 14.484 | 62.868 | 1.923 | -1.830 | median, p95 |
| 4C → 4L | 1.799 | 1.763 | 10.170 | 2.889 | 12.063 | -11.898 | 0.000 | median |
| 5B → 5C | -1.853 | -10.463 | -38.073 | -10.830 | -31.052 | 4.770 | 0.000 | none |
| 5D → 5L | -3.052 | 5.770 | 32.966 | 11.193 | 47.156 | 17.026 | 0.000 | median, p95, cpu |
| 5B → 5D | 1.691 | -9.977 | -36.306 | -11.141 | -31.942 | -13.156 | 0.000 | none |
| 5C → 5L | 0.493 | 6.256 | 36.761 | 10.883 | 45.255 | -0.900 | 0.000 | median, p95 |

## Corrected phase measurements

No phase metrics are imputed to the unchanged harness. Empty phases have no percentile. Completed probe sleeps count in the phase where the probe resumed. Combined includes every measured forwarding and drain sample once.

| Arm | Phase | Duration | Samples | Lag median | p95 | p99 | Max |
|---|---|---|---|---|---|---|---|
| 1C | warm | 158.484 | 23 | 1.195 | 3.015 | 6.766 | 6.766 |
| 1C | forward | 877.444 | 132 | 1.021 | 3.898 | 7.592 | 8.570 |
| 1C | drain | 0.009 | 0 | — | — | — | — |
| 1C | combined | 877.453 | 132 | 1.021 | 3.898 | 7.592 | 8.570 |
| 1L | warm | 200.313 | 26 | 1.514 | 8.607 | 10.533 | 10.533 |
| 1L | forward | 904.628 | 131 | 1.282 | 4.613 | 7.821 | 8.401 |
| 1L | drain | 215.582 | 18 | 6.007 | 13.999 | 13.999 | 13.999 |
| 1L | combined | 1120.210 | 149 | 1.429 | 8.349 | 9.868 | 13.999 |
| 2L | warm | 197.324 | 26 | 1.611 | 8.750 | 9.386 | 9.386 |
| 2L | forward | 886.435 | 135 | 1.004 | 3.729 | 8.470 | 8.767 |
| 2L | drain | 242.778 | 22 | 5.756 | 8.871 | 10.794 | 10.794 |
| 2L | combined | 1129.213 | 157 | 1.306 | 8.307 | 8.871 | 10.794 |
| 2C | warm | 146.625 | 23 | 1.082 | 2.888 | 3.536 | 3.536 |
| 2C | forward | 1200.609 | 162 | 1.993 | 5.121 | 9.618 | 10.326 |
| 2C | drain | 0.005 | 0 | — | — | — | — |
| 2C | combined | 1200.614 | 162 | 1.993 | 5.121 | 9.618 | 10.326 |
| 3C | warm | 189.181 | 27 | 1.563 | 2.847 | 7.924 | 7.924 |
| 3C | forward | 845.619 | 123 | 1.623 | 4.337 | 7.004 | 7.731 |
| 3C | drain | 0.007 | 0 | — | — | — | — |
| 3C | combined | 845.626 | 123 | 1.623 | 4.337 | 7.004 | 7.731 |
| 3L | warm | 186.192 | 26 | 1.553 | 8.067 | 8.511 | 8.511 |
| 3L | forward | 725.305 | 109 | 1.593 | 2.658 | 3.611 | 6.968 |
| 3L | drain | 363.589 | 32 | 7.632 | 8.734 | 8.738 | 8.738 |
| 3L | combined | 1088.894 | 141 | 1.798 | 8.535 | 8.734 | 8.738 |
| 4L | warm | 204.428 | 27 | 1.874 | 6.523 | 9.753 | 9.753 |
| 4L | forward | 1002.541 | 143 | 1.476 | 4.588 | 7.688 | 8.369 |
| 4L | drain | 132.374 | 13 | 4.931 | 8.704 | 8.704 | 8.704 |
| 4L | combined | 1134.915 | 156 | 1.627 | 5.845 | 8.583 | 8.704 |
| 4C | warm | 156.490 | 23 | 1.757 | 3.000 | 3.549 | 3.549 |
| 4C | forward | 894.349 | 132 | 1.211 | 4.046 | 7.897 | 8.588 |
| 4C | drain | 0.006 | 0 | — | — | — | — |
| 4C | combined | 894.354 | 132 | 1.211 | 4.046 | 7.897 | 8.588 |
| 5C | warm | 164.618 | 25 | 1.042 | 4.005 | 4.805 | 4.805 |
| 5C | forward | 886.253 | 130 | 1.190 | 3.942 | 5.032 | 6.848 |
| 5C | drain | 0.006 | 0 | — | — | — | — |
| 5C | combined | 886.259 | 130 | 1.190 | 3.942 | 5.032 | 6.848 |
| 5L | warm | 221.049 | 28 | 2.166 | 5.698 | 13.990 | 13.990 |
| 5L | forward | 1118.377 | 157 | 1.492 | 4.436 | 6.697 | 7.479 |
| 5L | drain | 6.371 | 1 | 1.157 | 1.157 | 1.157 | 1.157 |
| 5L | combined | 1124.749 | 158 | 1.486 | 4.436 | 6.697 | 7.479 |
