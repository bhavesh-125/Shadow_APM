# Stage 5 evaluation protocol and experimental record

## Method

[Runner](../../../backend/tests/echo_matrix.py) on local Windows, existing CPython environment, verified isolated PostgreSQL. No changes to Stage 4 thresholds. Short ECHO-off privacy and forwarding regression replaces repeating the complete Stage 4 matrix. The [live plan](batch-2.md) covers functionality and utility. Only the following stress arms decide latency thresholds.

- Five matched blocks of 13 arms. Shift the start by three arms each block, reverse alternate blocks. Each arm has four concurrent clients, 20 warm-ups, then five fill/drain cycles of 200 requests (1,000 measured per arm). Fixed synthetic GET to the same registered catalog endpoint, 8 ms original transport wait, real ASGI proxy, authorization lookup, writer, isolated ledger and loopback sandbox. No business writes. Each client verifies body, status, ETag and correlation against a unique transport invocation.
- A disables both, B enables SHIELD alone. Each is shared across the replay-specific comparisons in its block. Pressure has dedicated A and B controls with the same 2 ms extra writer delay and, where enabled, 12 ms SHIELD consumer delay. C enables both. Normal uses a fixed successful response, slow waits 150 ms, failed closes without a response, hostile declares a 65,537-byte body. Saturated pauses replay until all responses finish. Stale pauses the first replay for 2.1 s per cycle. Unauthorized removes sandbox activation after warm-up. Audit makes reservation fail. Both halt admission. Pressure also pauses replay until original responses finish. Injected conditions are confined to local test fixtures. No fault engine.
- Record original 5 ms sleep probe through SHIELD drain and a nested longer window through replay queue drain. Both include local client, fixture, writer and proxy process costs. SQL server and external demo CPU are excluded. Throughput stops at original completion. Writer settles separately before 50 ms and collection. RSS peak is sampled. Growth is end minus initial, including retained harness samples. One probe provides both windows to avoid a second wake-up source. Sampling changes the workload. Split or shorter windows cannot override a failed gate.
- Admission, output, completion, validation, encoding, nonblocking send and parser steps are timed. The 10 ms worst observed synchronous ECHO limit is a hard failure. This is wall time including preemption. Driver operations and ownership snapshots are off-loop with their own deadline. Process CPU is percentage of one core. Median uses middle-pair averaging, other percentiles use nearest rank. For each workload and control count recurrence independently. Three of five breaches of any criterion fails. Original latency median ≥10% and ≥1 ms higher, p95 ≥15% and ≥2 ms higher, p95 lag increase ≥2 ms or CPU increase ≥15 points in either window, prepare/sanitize/ECHO step p95 >2 ms, peak increase ≥32 MiB, five-cycle growth >5 MiB or added telemetry loss >1 point. Normal delivery requires zero writer loss. Zero unauthorized HTTP sends, duplicates or leaks permitted.
- The ledger starts unknown and changes only on a confirmed final update. A lost connection, malformed response or injected pre-reservation fault can increment unknown. The latter has no dispatched request. Record unresolved slots at sampling separately. They are discarded at shutdown, never sent. Run closure after a simulated audit failure is performed by the isolated supervisor after the arm exits. The original UUID uniqueness table remains in place. All run and metric rows use the isolated test schema.
- [Individual output](matrix-2.txt) and [pair deltas](matrix-2-pairs.csv) include unrounded measurements. Tables below use median arm values then medians of within-block differences, ms, CPU points, MiB, requests/s and loss percentage points. Worst step and growth are maxima. Counter tables are sums over five blocks. Count a shared reference only once.

## Initial attempts

[First attempt](matrix-1.txt) failed after six arms in 44.32 s. The original response barrier released the stale fixture before expiration. Held the first item for 2.1 seconds independently of original completion. Kept the rejection assertion. No runtime correction for this fixture error.

[Second attempt](matrix-2.txt) completed all 65 arms and 90 comparisons in 476.45 s and **failed**. C versus A exceeded first-window CPU in 4/5 normal, 3/5 slow and 3/5 failed pairs. All 65,000 original observations persisted. Maximum timed step 1.495 ms. Maximum settled growth 2.02 MiB. No threshold changes.

| Arm | Median | p95 | Lag | Drain lag | CPU | Drain CPU | req/s | Worst step | Max growth |
|---|---|---|---|---|---|---|---|---|---|
| A | 18.886 | 22.707 | 4.324 | 4.324 | 96.545 | 96.544 | 210.050 | 0.000 | 0.850 |
| B | 18.662 | 22.950 | 3.841 | 3.841 | 102.435 | 102.434 | 212.140 | 0.000 | 0.020 |
| normal | 19.230 | 24.612 | 4.593 | 4.498 | 115.446 | 110.342 | 204.156 | 1.077 | 0.090 |
| slow | 18.864 | 23.610 | 4.161 | 4.007 | 110.875 | 100.895 | 208.098 | 0.967 | 2.020 |
| failed | 18.982 | 23.748 | 4.415 | 4.301 | 113.366 | 108.535 | 208.020 | 0.937 | 0.060 |
| saturated | 18.238 | 22.620 | 3.914 | 3.863 | 107.097 | 107.078 | 215.472 | 0.740 | 0.030 |
| stale | 18.747 | 23.343 | 4.209 | 3.182 | 106.789 | 49.922 | 209.386 | 0.543 | 1.930 |
| unauthorized | 18.877 | 23.211 | 4.135 | 4.135 | 106.413 | 106.411 | 208.472 | 0.157 | 0.010 |
| hostile | 18.789 | 23.912 | 4.100 | 4.078 | 112.006 | 108.254 | 207.489 | 1.494 | 0.130 |
| audit | 18.863 | 22.945 | 4.078 | 4.078 | 101.701 | 101.699 | 204.684 | 0.061 | 0.020 |
| pressure | 18.563 | 22.644 | 3.541 | 3.541 | 66.919 | 67.033 | 213.493 | 0.527 | 0.060 |
| A_pressure | 19.306 | 23.449 | 5.287 | 5.287 | 95.204 | 95.203 | 203.583 | 0.000 | 0.000 |
| B_pressure | 18.376 | 22.648 | 3.773 | 3.773 | 64.396 | 64.395 | 210.421 | 0.000 | 0.000 |

| Mode | Control | Median | p95 | Lag | Drain lag | CPU | Drain CPU | Peak | Loss | Breaches in five |
|---|---|---|---|---|---|---|---|---|---|---|
| normal | A | 0.234 | 1.905 | -0.131 | -0.203 | 19.510 | 13.739 | -0.100 | 0.000 | cpu 4, p95 1, drain_cpu 2 |
| normal | B | 0.499 | 1.662 | 0.352 | 0.280 | 10.048 | 6.083 | -0.100 | 0.000 | p95 1, cpu 1, drain_cpu 1 |
| slow | A | -0.204 | 0.902 | -0.180 | -0.334 | 15.054 | 5.963 | 0.000 | 0.000 | cpu 3, drain_cpu 1 |
| slow | B | 0.156 | 0.659 | 0.294 | 0.135 | 8.220 | 0.073 | 0.020 | 0.000 | cpu 1 |
| failed | A | 0.096 | 0.485 | -0.331 | -0.420 | 16.219 | 12.169 | 0.070 | 0.000 | cpu 3, drain_cpu 2 |
| failed | B | 0.162 | 0.590 | 0.067 | 0.004 | 8.747 | 4.126 | 0.090 | 0.000 | cpu 1, drain_cpu 1 |
| saturated | A | -0.648 | -0.453 | -0.410 | -0.462 | 8.854 | 7.705 | 0.470 | 0.000 | cpu 1, drain_cpu 1 |
| saturated | B | -0.504 | -0.162 | 0.073 | 0.022 | 1.556 | 1.239 | 0.490 | 0.000 | none |
| stale | A | -0.181 | 0.035 | -0.223 | -1.267 | 10.073 | -46.000 | 0.850 | 0.000 | none |
| stale | B | 0.084 | 0.393 | 0.260 | -0.698 | 3.552 | -52.588 | 0.950 | 0.000 | none |
| unauthorized | A | -0.170 | 0.132 | -0.189 | -0.189 | 12.275 | 12.274 | 0.670 | 0.000 | cpu 1, drain_cpu 1 |
| unauthorized | B | -0.205 | 0.203 | 0.172 | 0.172 | -1.154 | -1.155 | 0.770 | 0.000 | cpu 1, drain_cpu 1 |
| hostile | A | -0.090 | 0.562 | -0.224 | -0.247 | 14.859 | 11.108 | 0.600 | 0.000 | cpu 2, drain_cpu 2 |
| hostile | B | 0.054 | 0.829 | 0.242 | 0.183 | 4.662 | -0.187 | 0.700 | 0.000 | cpu 1, drain_cpu 1 |
| audit | A | -0.023 | 0.300 | -0.117 | -0.117 | 4.553 | 4.552 | 0.600 | 0.000 | lag 1, drain 1, median 1, p95 1 |
| audit | B | 0.122 | -0.138 | 0.129 | 0.129 | -3.496 | -3.496 | 0.700 | 0.000 | lag 1, drain 1, median 1, p95 1 |
| pressure | A_pressure | -0.195 | 0.205 | -1.658 | -1.658 | -25.987 | -26.548 | 0.070 | 0.000 | lag 1, drain 1 |
| pressure | B_pressure | -0.157 | -0.005 | -0.251 | -0.251 | 6.751 | 6.650 | 0.080 | 0.000 | lag 1, drain 1, median 1 |

| Arm | Saved | SHIELD full | Slots | Queued | Full | Missing | Closing slots | Aborted | Rate | Denied | Discard | Dispatch | Response | Unknown |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 5000 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| B | 5000 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| normal | 5000 | 0 | 5000 | 4370 | 630 | 0 | 0 | 0 | 4131 | 0 | 0 | 239 | 239 | 0 |
| slow | 5000 | 0 | 5000 | 2326 | 2674 | 0 | 0 | 0 | 2181 | 0 | 0 | 145 | 145 | 0 |
| failed | 5000 | 0 | 5000 | 4462 | 538 | 0 | 0 | 0 | 4223 | 0 | 0 | 239 | 0 | 239 |
| saturated | 5000 | 0 | 5000 | 425 | 4575 | 0 | 0 | 0 | 399 | 0 | 0 | 26 | 26 | 0 |
| stale | 5000 | 0 | 5000 | 425 | 4575 | 0 | 0 | 0 | 0 | 425 | 0 | 0 | 0 | 0 |
| unauthorized | 5000 | 0 | 25 | 19 | 0 | 0 | 0 | 6 | 0 | 0 | 14 | 0 | 0 | 5 |
| hostile | 5000 | 0 | 5000 | 4500 | 500 | 0 | 0 | 0 | 4263 | 0 | 0 | 237 | 0 | 237 |
| audit | 5000 | 0 | 20 | 18 | 0 | 0 | 0 | 2 | 0 | 0 | 13 | 0 | 0 | 5 |
| pressure | 5000 | 2093 | 3180 | 1664 | 1243 | 216 | 57 | 0 | 1483 | 0 | 0 | 181 | 181 | 0 |
| A_pressure | 5000 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| B_pressure | 5000 | 2099 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## Corrective cycle

Four blocks of 20,000 synthetic local joins with rate denial used 17.19, 16.41, 17.19 and 19.53 µs process CPU per iteration. With about 200 requests/s that isolated path accounts for less than half a core percentage point. The replay ledger added 2.875 ms CPU per reserve, confirm and finish triplet in a 250-iteration off-loop benchmark. At ten sends per second this is roughly 2.9 points. This cannot explain all observed variation. The larger differences against A include the cost of SHIELD, and some arms that halted early also experienced CPU spikes.

Replaced multiple round trips with one data-modifying CTE for conditional budget, unique tombstone and unknown audit insertion, one independent confirmation statement and one terminal update. Both initial and final authorization lock fresh pinned rows and recheck the operator configuration. PostgreSQL autocommit on this dedicated connection makes each statement atomic. Require idle transaction status and the expected replay UUID after successful return. An uncertain reservation never dispatches. No transaction spans socket I/O. One fresh Windows owner-table snapshot generally suffices, with bounded reallocation if needed. Cache only the system function. Three blocks of 300 owner checks cost 0.573/0.573/0.573 ms CPU before and 0.677/0.677/0.573 after. No demonstrated CPU benefit there. The single-snapshot path avoids a sizing race.

Ledger CPU dropped to 1.500 ms per triplet. Warm reserve/confirm/finish sorted 95th index was 1.935/1.503/1.433 ms and maxima 7.236/2.239/2.497 ms. Opening the separate connection took 62.228 ms. Held lock failed closed after 44.469 ms. The same 100 ms warm limit remained. Revised targeted and utility run passed 56 tests in 69.57 s with one warning. Both adapters again delivered all 110 reads including warm-ups, with worst timed steps 0.153 and 0.158 ms. Seed-17 mixed plan again delivered five of twelve eligible reads, seven rate drops. These are intentionally separate from nominal 5/s delivery.

## Reproduction

PowerShell, ShadowAPM root, both supervised demo instances available for utility. Use fresh shells. Reuse the isolated test cluster only. Each matrix invocation used a fresh schema. Files matrix-1.txt and matrix-2.txt used the same command with their corresponding output names and the historical versions above.

```powershell
$env:SHADOWAPM_TEST_PG='stage3'
$env:SHADOWAPM_TEST_DEMO='D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
$env:ECHO_BENCH='1'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no -s backend/tests/test_echo_ledger.py::test_profile
$owner=(Get-NetTCPConnection -LocalPort 9002 -State Listen).OwningProcess
$proc=Get-CimInstance Win32_Process -Filter "ProcessId=$owner"
if($proc.CommandLine -notmatch 'uvicorn app.main:create_app --factory --host 127.0.0.1 --port 9002'){throw 'Unexpected sandbox'}
$env:ECHO_SANDBOX_PID="$owner"
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no -s backend/tests/test_echo_ledger.py backend/tests/test_echo.py backend/tests/echo_live.py
```

```powershell
@'
import asyncio,time
from backend.tests.test_echo import *
from backend.app.echo.runtime import Echo
async def main():
 g,cfg,p=binding(manifest())
 shield=type("S",(),dict(ready=True,configuration=type("C",(),dict(policies=[p]))))
 e=Echo(g,p,None,shield)
 e.active=True;e.task=asyncio.current_task();e.next_admission=time.monotonic()+100
 uid=uuid4()
 meta=Metadata(p.route,uid,None,Object(()))
 cand,out=Candidate(meta,None),Sanitized(meta,None)
 for t in range(4):
  start=time.process_time()
  for _ in range(20000):
   slot=e.hook(e.admit,cand);e.hook(e.output,cand,out);e.hook(e.complete,uid,slot)
   await e.process(e.queue.get_nowait());e.queue.task_done()
  print('hot_us',50*(time.process_time()-start))
 e.revoke()
asyncio.run(main())
'@ | .venv\Scripts\python.exe -B -
$env:ECHO_PID=(Get-NetTCPConnection -State Listen -LocalPort 9002).OwningProcess
@'
import time,os
from backend.tests.test_echo_ledger import manifest,binding
from backend.app.echo.wire import verify_owner
g,*_=binding(manifest(pid=int(os.environ['ECHO_PID'])))
for i in range(3):
 a=time.process_time()
 for j in range(300):verify_owner(g)
 print('owner_cpu_ms',round((time.process_time()-a)*1000/300,4))
'@ | .venv\Scripts\python.exe -B -
```

```powershell
$env:SHADOWAPM_TEST_PG='stage3'
$env:SHADOWAPM_TEST_DEMO='D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no -s backend/tests/echo_matrix.py > docs/evidence/stage-5/matrix-3.txt
$code=$LASTEXITCODE
Get-Content docs/evidence/stage-5/matrix-3.txt -Tail 11
exit $code
```

## Final matrix — passed

[Individual arms, flags and decision](matrix-3.txt) and [all 90 paired effects](matrix-3-pairs.csv). Passed in 464.95 s with one existing TestClient warning. All 65,000 original requests had matching single transport sends and persisted UUIDs, including 5,000 in each control. A second calculation from the saved rows agreed on all 90 comparisons. No recurring or hard failure. Maximum synchronous step 1.210 ms and maximum five-cycle retained growth 3.32 MiB.

| Arm | Median | p95 | Lag | Drain lag | CPU | Drain CPU | req/s | Worst step | Max growth |
|---|---|---|---|---|---|---|---|---|---|
| A | 18.957 | 22.626 | 4.421 | 4.421 | 100.349 | 100.347 | 209.881 | 0.000 | 0.930 |
| B | 18.787 | 22.826 | 4.218 | 4.218 | 102.813 | 102.812 | 209.559 | 0.000 | 0.200 |
| normal | 19.151 | 23.280 | 4.393 | 4.269 | 109.241 | 106.733 | 206.240 | 0.926 | 0.110 |
| slow | 18.568 | 22.884 | 3.955 | 3.837 | 109.767 | 98.566 | 212.243 | 1.210 | 3.320 |
| failed | 19.033 | 23.807 | 4.249 | 4.201 | 114.027 | 111.585 | 203.702 | 1.039 | 0.040 |
| saturated | 18.686 | 23.009 | 3.813 | 3.813 | 105.710 | 105.031 | 210.154 | 0.596 | 0.040 |
| stale | 18.801 | 23.155 | 4.199 | 3.126 | 108.118 | 51.842 | 209.202 | 0.755 | 2.020 |
| unauthorized | 18.769 | 22.965 | 4.087 | 4.087 | 103.465 | 103.461 | 209.528 | 0.116 | 0.000 |
| hostile | 18.861 | 23.320 | 3.976 | 3.944 | 109.884 | 107.392 | 209.185 | 0.663 | 0.100 |
| audit | 18.521 | 22.578 | 3.931 | 3.931 | 105.744 | 105.742 | 212.335 | 0.064 | 0.090 |
| pressure | 18.803 | 22.708 | 3.456 | 3.426 | 71.175 | 69.972 | 209.883 | 0.591 | 0.050 |
| A_pressure | 18.514 | 22.407 | 5.058 | 5.058 | 91.465 | 91.464 | 214.195 | 0.000 | 0.000 |
| B_pressure | 18.541 | 22.293 | 3.363 | 3.363 | 67.003 | 67.002 | 214.160 | 0.000 | 0.000 |

| Mode | Control | Median | p95 | Lag | Drain lag | CPU | Drain CPU | Peak | Loss | Breaches in five |
|---|---|---|---|---|---|---|---|---|---|---|
| normal | A | 0.127 | 0.540 | -0.009 | -0.014 | 8.846 | 5.736 | 0.010 | 0.000 | cpu 2 |
| normal | B | 0.332 | 0.433 | 0.083 | -0.004 | 3.544 | 1.960 | 0.070 | 0.000 | none |
| slow | A | -0.145 | 0.206 | -0.465 | -0.620 | 12.937 | 3.346 | 0.790 | 0.000 | cpu 1 |
| slow | B | -0.307 | -0.010 | -0.158 | -0.256 | 6.954 | -3.500 | 0.870 | 0.000 | none |
| failed | A | 0.222 | 1.067 | -0.068 | -0.113 | 14.588 | 13.663 | 0.820 | 0.000 | cpu 2, drain_cpu 1 |
| failed | B | 0.116 | 0.866 | 0.128 | 0.113 | 9.954 | 7.750 | 0.900 | 0.000 | none |
| saturated | A | -0.187 | 0.207 | -0.308 | -0.317 | 5.715 | 5.027 | 0.750 | 0.000 | none |
| saturated | B | -0.163 | 0.112 | -0.404 | -0.404 | 0.292 | 0.884 | 0.830 | 0.000 | none |
| stale | A | -0.157 | 0.270 | -0.268 | -1.194 | 6.434 | -47.814 | 3.430 | 0.000 | cpu 1 |
| stale | B | -0.217 | -0.159 | -0.026 | -1.099 | 3.478 | -51.419 | 3.410 | 0.000 | none |
| unauthorized | A | -0.060 | 0.281 | -0.254 | -0.254 | 10.169 | 10.166 | 2.940 | 0.000 | none |
| unauthorized | B | -0.018 | -0.036 | -0.080 | -0.080 | 0.079 | 0.079 | 2.940 | 0.000 | none |
| hostile | A | 0.148 | 0.903 | -0.256 | -0.260 | 8.140 | 5.121 | 2.900 | 0.000 | cpu 2, drain_cpu 2 |
| hostile | B | 0.089 | 0.547 | -0.144 | -0.149 | 4.306 | 1.442 | 2.900 | 0.000 | none |
| audit | A | -0.291 | -0.119 | -0.351 | -0.351 | 8.215 | 8.214 | 2.960 | 0.000 | cpu 1, drain_cpu 1 |
| audit | B | -0.267 | -0.302 | -0.287 | -0.287 | 4.904 | 4.903 | 2.960 | 0.000 | none |
| pressure | A_pressure | 0.067 | 0.530 | -1.565 | -1.565 | -21.147 | -21.148 | 0.070 | 0.000 | none |
| pressure | B_pressure | -0.093 | 0.153 | -0.114 | -0.114 | 2.746 | 1.962 | 0.070 | 0.000 | none |

| Arm | Saved | SHIELD full | Slots | Queued | Full | Missing | Closing slots | Aborted | Rate | Denied | Discard | Dispatch | Response | Unknown |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 5000 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| B | 5000 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| normal | 5000 | 0 | 5000 | 4920 | 80 | 0 | 0 | 0 | 4678 | 0 | 0 | 242 | 242 | 0 |
| slow | 5000 | 0 | 5000 | 2378 | 2622 | 0 | 0 | 0 | 2230 | 0 | 0 | 148 | 148 | 0 |
| failed | 5000 | 0 | 5000 | 4932 | 68 | 0 | 0 | 0 | 4689 | 0 | 0 | 243 | 0 | 243 |
| saturated | 5000 | 0 | 5000 | 425 | 4575 | 0 | 0 | 0 | 400 | 0 | 0 | 25 | 25 | 0 |
| stale | 5000 | 0 | 5000 | 425 | 4575 | 0 | 0 | 0 | 0 | 425 | 0 | 0 | 0 | 0 |
| unauthorized | 5000 | 0 | 22 | 20 | 0 | 0 | 0 | 2 | 0 | 0 | 15 | 0 | 0 | 5 |
| hostile | 5000 | 0 | 5000 | 4935 | 65 | 0 | 0 | 0 | 4694 | 0 | 0 | 241 | 0 | 241 |
| audit | 5000 | 0 | 20 | 20 | 0 | 0 | 0 | 0 | 0 | 0 | 15 | 0 | 0 | 5 |
| pressure | 5000 | 2090 | 3170 | 1664 | 1246 | 195 | 65 | 0 | 1486 | 0 | 0 | 178 | 178 | 0 |
| A_pressure | 5000 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| B_pressure | 5000 | 2094 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

### Interpretation

The median normal C−A CPU effect went from +19.510 to +8.846 percentage points of one core. C−B went from +10.048 to +3.544. This improvement exceeds the isolated database savings. Scheduling variability and differences in control CPU prevent attributing the whole change to the SQL correction. Failed-response stress remains close to the trigger at +14.588 points versus A, with two of five breaches. No thresholds were relaxed. The reduced CPU fraction during stale and delayed drain includes idle waits.

Normal load in this stress experiment far exceeded the grant rate. Of 5,000 eligible normal stress reads, 242 reached the sandbox, 4,678 were rate limited and 80 encountered a full replay queue. All 242 responses were recorded. Do not infer equivalent replay coverage from full original delivery. The nominal healthy runs separately establish utility at 5/s. Unauthorized and audit-failure runs each stopped admission on their first failed operation per trial with zero sends. The five unknown counters per condition include pre-dispatch errors. Stale jobs produced no sends. Simultaneous pressure caused 2,090 SHIELD queue drops. Slot exhaustion prevented additional admissions. Only allocated slots are reconciled in the slot columns. The 65 closing slots across five pressure runs are the difference between allocations and observed terminal join outcomes before shutdown.

Threats to validity include shared controls, local CPU scheduling and timer behavior, motion in process RSS, test bookkeeping retained in memory, instrumentation overhead, one host and synthetic origins. These results apply to the supervised Windows test environment. They do not establish global destination isolation or production capacity. Raw observations include missed opportunities and reason counts. No payloads, credentials or per-request identifiers are needed for the research tables.
