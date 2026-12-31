# Task 4.9 — Original scheduling stop

Historical experiment retained in full. Subsequent work is recorded in [4.9A](task-4.9-investigation.md), [4.9B](task-4.9-measurement.md), [4.9C](task-4.9-final.md), [4.9D](task-4.9-latency.md) and [post-correction evaluation](task-4.9-closure.md). See the [acceptance record](completion.md) for current status.

**Stopped after three GET rotations.** With the delayed consumer, p95 scheduling lag increased by 2.238, 2.773 and 2.715 ms against the corresponding disabled runs. Three breaches of the ≥2 ms criterion establish recurrence within the five planned pairs. The two remaining pairs cannot reverse that decision. The earlier [Task 4.8 stop and authorized correction](task-4.8.md) preceded this separate finding.

## Integrated protocol

The opt-in [evaluation](../../../backend/tests/shield_evaluation.py) used the actual FastAPI proxy, registry lookup, bounded single consumer, independent validator and Stage 3 writer on verified isolated PostgreSQL. Explicit test settings applied only to this process. No changes to deployment settings, routing, operational limits or demo source. The opt-in module follows the earlier shield_gate.py convention and runs by explicit path.

- Live GET used the corrected original demo on loopback and a Uvicorn proxy on a dynamic port. Stage 3 read-only plan seed 17, concurrency one, identical 8 warm-ups and 48 measurements per arm. Each rotation shares one disabled reference. Subsequent rotations shift the starting condition by one. Every measured response matched the direct control on body and content type with status 200. Every request had a distinct correlation UUID matching its transport call, the original target and empty request body. No observed duplicate dispatches, timeouts or disconnects in these GETs.
- The telemetry queue held eight waiting observations as in Stage 3. SHIELD held up to 50 waiting and one active. Delayed processing adds a cooperative 20 ms wait per item. Saturation holds the consumer across warm-up and measurement until responses finish. Failure raises inside sanitization. These choices exercise the real submission path once per eligible request. Neither forced bursts of duplicate offers nor larger queues were used.
- Percentiles use nearest rank, except client median uses the middle pair average. CPU and lag include SHIELD drain, excluding subsequent telemetry-only drain and settling. Process samples include the client, proxy, registry, writer and measurement code. PostgreSQL and the demo run separately. Peak working set is sampled, not a continuous high-water mark.
- Planned stress used four concurrent ASGI clients, real registry and writer, 100 waiting telemetry slots as in Task 4.6, an 8 ms synthetic HTTP transport and no business writes. Each alternating pair specified 20 warm-ups then five cycles of 200 requests per arm. Modes included ordinary JSON, the 123-replacement policy-valid shape, separate artificial 65,536-byte envelope checks, saturation, delay and failure. **None of those stress trials ran** because the live gate stopped the experiment. Historical worker results cannot fill these gaps.

## Acceptance matrix

Counts show breaches among three observed pairs per enabled condition. Zero means no breach observed so far. Except for the conclusive scheduling failure, five-pair decisions remain open.

| Trigger | Normal | Delayed | Saturated | Failure |
|---|---:|---:|---:|---:|
| Lag p95 increase ≥2 ms | 0 | **3** | 0 | 1 |
| Projection p95 >2 ms | 0 | 0 | 0 | 0 |
| Sanitization p95 >2 ms | 0 | 0 | 0 | 0 |
| Median increase ≥10% and ≥1 ms | 1 | 1 | 1 | 1 |
| Client p95 increase ≥15% and ≥2 ms | 1 | 1 | 1 | 1 |
| CPU increase ≥15 points | 0 | 0 | 0 | 1 |
| Peak increase ≥32 MiB | 0 | 0 | 0 | 0 |
| Growth >5 MiB over five cycles | Pending | Pending | Pending | Pending |
| Added loss >1 point in concurrent stress | Pending | Pending | Pending | Pending |

Matched normal delivery lost 0/144 disabled and 0/144 enabled. All 720 measured GETs persisted. Reconciled observations and successful responses passed within the measured sample. Focused tests preserved original deadline, disconnect and cancellation behavior. Independent application profiles and real logging/export checks are covered by the repeated [live test](task-4.8.md). No tested prohibited disclosure or unapproved sanitized output was observed. Stage 4 remains incomplete.

## Individual live measurements

Rows follow execution order. Each row had 48 successful measured responses, 48 unique dispatch IDs and 48 confirmed database rows. Time is in ms. Δ and percentage overhead use the capture-disabled row from the same rotation. Throughput counts responses per second before drain.

| Trial | Condition | Median | Δ | Δ % | p95 | Δ | Δ % | Worst | Req/s |
|---|---|---|---|---|---|---|---|---|---|
| 1 | off | 16.955 | 0.000 | 0.000 | 23.815 | 0.000 | 0.000 | 25.984 | 53.946 |
| 1 | normal | 17.685 | 0.730 | 4.305 | 23.297 | -0.518 | -2.176 | 27.189 | 52.996 |
| 1 | delayed | 18.507 | 1.552 | 9.154 | 26.861 | 3.046 | 12.789 | 29.695 | 49.407 |
| 1 | saturated | 17.147 | 0.191 | 1.129 | 23.663 | -0.152 | -0.638 | 24.512 | 54.372 |
| 1 | failure | 26.465 | 9.510 | 56.087 | 35.395 | 11.580 | 48.623 | 35.987 | 36.025 |
| 2 | normal | 18.949 | 6.899 | 57.252 | 26.416 | 9.762 | 58.613 | 27.292 | 50.348 |
| 2 | delayed | 18.489 | 6.438 | 53.431 | 25.678 | 9.024 | 54.184 | 29.357 | 50.462 |
| 2 | saturated | 17.563 | 5.513 | 45.753 | 22.354 | 5.700 | 34.224 | 24.020 | 56.038 |
| 2 | failure | 13.015 | 0.965 | 8.004 | 16.869 | 0.215 | 1.292 | 18.770 | 72.824 |
| 2 | off | 12.050 | 0.000 | 0.000 | 16.654 | 0.000 | 0.000 | 18.682 | 77.339 |
| 3 | delayed | 17.971 | -6.556 | -26.730 | 35.549 | 1.755 | 5.194 | 36.846 | 48.667 |
| 3 | saturated | 17.929 | -6.599 | -26.904 | 23.134 | -10.660 | -31.543 | 25.037 | 52.836 |
| 3 | failure | 17.528 | -7.000 | -28.539 | 27.563 | -6.230 | -18.436 | 32.032 | 52.735 |
| 3 | off | 24.528 | 0.000 | 0.000 | 33.794 | 0.000 | 0.000 | 35.595 | 41.093 |
| 3 | normal | 17.013 | -7.515 | -30.638 | 24.509 | -9.284 | -27.474 | 27.069 | 53.965 |

### Scheduling and synchronous cost

Lag measures excess over a requested 5 ms sleep. Projection times the complete capture preparation. Sanitization times the synchronous call or injected exception. The cooperative delay occurs outside that timer.

| Trial | Condition | Lag p95 | Δ | Lag p99 | Lag max | Projection p95 | Sanitization p95 |
|---|---|---|---|---|---|---|---|
| 1 | off | 3.747 | 0.000 | 8.103 | 8.200 | — | — |
| 1 | normal | 3.671 | -0.077 | 7.915 | 9.097 | 0.157 | 0.151 |
| 1 | delayed | 5.985 | 2.238 | 10.430 | 10.620 | 0.179 | 0.278 |
| 1 | saturated | 3.708 | -0.039 | 4.520 | 6.001 | 0.182 | 0.062 |
| 1 | failure | 5.507 | 1.759 | 9.159 | 10.540 | 0.212 | 0.003 |
| 2 | normal | 3.970 | 1.369 | 5.373 | 7.938 | 0.179 | 0.152 |
| 2 | delayed | 5.375 | 2.773 | 8.806 | 9.785 | 0.184 | 0.181 |
| 2 | saturated | 3.745 | 1.144 | 5.062 | 6.405 | 0.179 | 0.077 |
| 2 | failure | 4.750 | 2.148 | 6.335 | 6.335 | 0.117 | 0.002 |
| 2 | off | 2.602 | 0.000 | 6.649 | 6.649 | — | — |
| 3 | delayed | 7.403 | 2.715 | 10.942 | 11.121 | 0.214 | 0.269 |
| 3 | saturated | 4.491 | -0.197 | 4.828 | 5.041 | 0.188 | 0.095 |
| 3 | failure | 3.658 | -1.030 | 8.240 | 9.972 | 0.182 | 0.003 |
| 3 | off | 4.687 | 0.000 | 5.913 | 8.271 | — | — |
| 3 | normal | 4.170 | -0.518 | 5.179 | 5.372 | 0.177 | 0.127 |

### Process CPU and working set

CPU is process time divided by wall time as a percentage of one core. Δ is in percentage points. Working set and its paired peak difference are in MiB. Settled samples follow drain, 50 ms of waiting and garbage collection. They do not resolve the separate five-cycle retention criterion.

| Trial | Condition | CPU ms | CPU % | Δ | Initial | Peak | Δ peak | Settled |
|---|---|---|---|---|---|---|---|---|
| 1 | off | 640.625 | 71.998 | 0.000 | 107.720 | 108.120 | 0.000 | 108.120 |
| 1 | normal | 734.375 | 81.077 | 9.079 | 108.300 | 108.340 | 0.220 | 108.340 |
| 1 | delayed | 828.125 | 73.913 | 1.915 | 108.350 | 108.370 | 0.250 | 108.370 |
| 1 | saturated | 718.750 | 81.062 | 9.064 | 108.370 | 108.430 | 0.310 | 108.430 |
| 1 | failure | 1156.250 | 86.773 | 14.776 | 108.430 | 108.440 | 0.320 | 108.440 |
| 2 | normal | 843.750 | 88.498 | 12.973 | 108.440 | 108.450 | -0.060 | 108.450 |
| 2 | delayed | 781.250 | 70.646 | -4.879 | 108.450 | 108.460 | -0.050 | 108.460 |
| 2 | saturated | 703.125 | 81.654 | 6.129 | 108.460 | 108.500 | -0.010 | 108.510 |
| 2 | failure | 609.375 | 92.448 | 16.923 | 108.510 | 108.510 | 0.000 | 108.510 |
| 2 | off | 468.750 | 75.525 | 0.000 | 108.510 | 108.510 | 0.000 | 108.510 |
| 3 | delayed | 921.875 | 80.047 | -2.887 | 108.510 | 108.510 | -1.870 | 108.510 |
| 3 | saturated | 718.750 | 78.718 | -4.216 | 108.510 | 108.530 | -1.850 | 108.530 |
| 3 | failure | 578.125 | 63.512 | -19.422 | 108.530 | 108.540 | -1.840 | 108.540 |
| 3 | off | 968.750 | 82.934 | 0.000 | 108.540 | 110.380 | 0.000 | 110.380 |
| 3 | normal | 718.750 | 80.803 | -2.131 | 110.380 | 110.380 | 0.000 | 110.380 |

### Delivery and queue accounting

Telemetry attempted, enqueued, dequeued and persisted 48 per row, with no losses or unknown commits. Wait and write columns give cumulative writer times in ms. SHIELD counters in saturated rows include eight warm-up offers held over the measurement boundary. All eight completed successfully in each such row. All other SHIELD counters exclude warm-up. Depth counts waiting items only.

| Trial | Condition | Writer peak | Wait | Write | SHIELD peak | Offers | Accepted | Full | Success | Failed |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | off | 1 | 31.407 | 220.004 | 0 | 0 | 0 | 0 | 0 | 0 |
| 1 | normal | 1 | 32.423 | 204.785 | 1 | 48 | 48 | 0 | 48 | 0 |
| 1 | delayed | 1 | 34.221 | 232.699 | 6 | 48 | 48 | 0 | 48 | 0 |
| 1 | saturated | 1 | 32.022 | 211.969 | 50 | 56 | 51 | 5 | 51 | 0 |
| 1 | failure | 1 | 50.106 | 312.411 | 1 | 48 | 48 | 0 | 0 | 48 |
| 2 | normal | 1 | 34.936 | 229.766 | 1 | 48 | 48 | 0 | 48 | 0 |
| 2 | delayed | 1 | 33.753 | 209.695 | 6 | 48 | 48 | 0 | 48 | 0 |
| 2 | saturated | 1 | 30.587 | 211.469 | 50 | 56 | 51 | 5 | 51 | 0 |
| 2 | failure | 1 | 22.765 | 150.157 | 1 | 48 | 48 | 0 | 0 | 48 |
| 2 | off | 1 | 22.296 | 166.840 | 0 | 0 | 0 | 0 | 0 | 0 |
| 3 | delayed | 1 | 38.265 | 232.822 | 7 | 48 | 48 | 0 | 48 | 0 |
| 3 | saturated | 1 | 34.102 | 226.886 | 50 | 56 | 51 | 5 | 51 | 0 |
| 3 | failure | 1 | 33.900 | 208.865 | 1 | 48 | 48 | 0 | 0 | 48 |
| 3 | off | 1 | 46.270 | 279.729 | 0 | 0 | 0 | 0 | 0 | 0 |
| 3 | normal | 1 | 31.405 | 211.375 | 1 | 48 | 48 | 0 | 48 | 0 |

Across measured enabled GETs, 576 offers = 561 accepted + 15 full drops. Accepted work = 417 successes + 144 injected sanitizer failures. No outstanding, stale, rejected or unaccounted items remained. Full drops affected 15/144 measured saturated requests. The 144/144 processing failures in the injected arm were intentional. Neither constitutes a privacy rejection. Lower work volume in those arms limits performance comparisons.

## Seeded privacy effectiveness

Seed 49 generated 200 shuffled synthetic POST bodies. Each had a private numeric identifier, a token for removal and a permitted open/closed status. Every fourth input before shuffling included one undeclared field. The ASGI client traversed the proxy with actual isolated registry and telemetry and an 8 ms mock upstream. No real booking was created. All 200 original requests arrived byte-identically at the controlled transport once each. All 200 responses preserved status 200, body and ETag. Each had a distinct correlation ID. Telemetry attempted, enqueued, dequeued and persisted 200/200, peak depth four. SHIELD accepted and completed 150/150 offers, peak depth one, no outstanding work.

| Outcome | Observed / denominator |
|---|---:|
| Distinct seeded markers found in inspected candidate/output structures | 0 / 450 |
| Correct token removal on eligible records | 150 / 150 |
| Correct identifier substitution | 150 / 150 |
| Incorrect suppression or change of permitted status | 0 / 150 |
| Whole-record rejection of unknowns | 50 / 50 |
| Unapproved outputs | 0 / 150 emitted |
| Queue or processing loss | 0 / 150 offers |
| Successful sanitization | 150 / 200 inputs, 150 / 150 eligible |

The marker denominator includes 50 markers on intentionally rejected inputs. The test checked candidate and output structures and per-request ground truth. Separate focused tests covered logs, exceptions, database rows, trace exports, reports and evidence with independent markers. No claim of universal anonymization follows.

For the single unpaired seeded run, median/p95/worst latency was 21.486/28.512/38.701 ms, throughput 43.440/s, CPU 2,281.25 ms (49.547%), lag p95/p99/max 9.848/12.509/14.303 ms and preparation/sanitization p95 0.265/0.189 ms. Working set was 103.84/105.46/105.46 MiB initial/peak/settled. No paired performance inference is possible from this sample.

## Concurrent retention and forwarding checks

Fresh focused repeat, eight concurrent requests per case with a 100 ms registry barrier. Each of the first four cases held eight parse slots and 2,220,160 shallow dictionary/list bytes in aggregate. The others held zero. All slots cleared. Only eligible slow requests submitted projected bodies. Observed outbound bytes matched their originals. Process working set includes test objects and allocator retention.

| Case | Body bytes | Lifetime ms | Process MiB before / held / after |
|---|---:|---:|---|
| Slow registry | 65536 | 114.00–133.24 | 105.61 / 108.86 / 107.94 |
| Denied | 65536 | 106.68–136.52 | 106.48 / 109.45 / 106.57 |
| Cancelled | 65536 | 100.85–133.50 | 106.64 / 109.28 / 108.15 |
| Pending disconnect | 65536 | 105.96–133.78 | 106.53 / 109.17 / 106.52 |
| Consumer unavailable | 65536 | — | 106.65 / 107.63 / 107.64 |
| Disabled | 65536 | — | 107.65 / 108.19 / 108.23 |
| Above capture ceiling | 65537 | — | 108.24 / 108.77 / 108.79 |
| Forwarding maximum | 1048576 | — | 109.82 / 116.27 / 116.27 |

The concurrent held-response test verified four disconnects, four timeouts and a separate immediate write failure with nine distinct local attempts, nine uncertain outcomes and nine persisted observations. No replay. Cancellation while awaiting authorization prevented dispatch. A pending disconnect can suppress capture while the existing original send still begins.

## Interpretation

The lag increase recurred during cooperative delay despite low synchronous p95 times. The data do not establish sanitizer CPU as the cause. The timed interval includes draining a delayed queue after responses, so it cannot separate forwarding-time lag from drain-time lag. Rotation limits order bias but a short shared baseline, Windows scheduling, garbage collection, background activity, database variability and instrumentation can influence these measurements. Only one machine, local applications and finite synthetic data were tested. Architecture review should examine scheduling during forwarding and draining separately while retaining the approved combined gate. No production or Stage 5 readiness claim is supported.

## Environment and reproducibility

Windows 11, AMD Ryzen 5 4600H, 12 logical processors. PostgreSQL 16.13 on loopback port 64213, database shadowapm_stage3_test with per-test schemas. ShadowAPM HEAD ea60b8112d23cf856da7c56b716816b5c1b1de8d plus uncommitted Stage 4 work. MovieBookingAPI has no Git repository. The same corrected services served all GET conditions. SHA-256 per source directory covers sorted Python files, each relative POSIX path, a zero byte and file bytes. Installed distribution snapshots follow.

### ShadowAPM

```text
3.13.1 (tags/v3.13.1:0671451, Dec  3 2024, 19:06:28) [MSC v.1942 64 bit (AMD64)] Windows-11-10.0.26300-SP0 AMD64 Family 23 Model 96 Stepping 1, AuthenticAMD 12
backend/app c6514bb96709b13e9ece7e3b72e8f01c23f44f01b90ec4aee7b66a0f7c7d4590
backend/tests ca974850a4c1e6beccafbbbd96467fb76f524941c07ccaf20b59ca49b0eb3553
Mako==1.4.3 MarkupSafe==3.0.4 PyYAML==6.0.4 Pygments==2.21.0 SQLAlchemy==2.0.40 alembic==1.14.1 annotated-doc==0.0.7 annotated-types==0.8.0 anyio==4.16.0 certifi==2026.11.20 click==8.5.1 colorama==0.4.6 fastapi==0.168.0 greenlet==3.5.6 h11==0.16.0 httpcore==1.0.9 httptools==0.9.0 httpx==0.29.0 idna==3.22 iniconfig==2.3.1 opentelemetry-api==1.46.1 packaging==26.4 pip==26.3.1 pluggy==1.7.0 psycopg-binary==3.2.6 psycopg==3.2.6 pydantic-settings==2.16.4 pydantic==2.14.4 pydantic_core==2.50.5 pytest==9.2.0 python-dotenv==1.2.4 starlette==1.10.0 typing-inspection==0.4.5 typing_extensions==4.16.0 tzdata==2026.6 uvicorn==0.56.0 watchfiles==1.3.0 websockets==17.4
```

### MovieBookingAPI

```text
3.13.1 (tags/v3.13.1:0671451, Dec  3 2024, 19:06:28) [MSC v.1942 64 bit (AMD64)] Windows-11-10.0.26300-SP0 AMD64 Family 23 Model 96 Stepping 1, AuthenticAMD 12
app 1b8bcc5b2ba5c20858d4b7f486e0a6269b22b2ba2b74fe05d5b410443d0d3c74
common 281caa66abbf130f8ff6d70677b99ef8b43f2b0325edc1aadb8e56731216e0de
deps 1d101d0862b3535083f94a77218490f675c334fe459d7f43caf73a5a865a681a
Pygments==2.21.1 annotated-doc==0.0.7 annotated-types==0.8.0 anyio==4.16.0 asgiref==3.14.0 certifi==2026.11.20 click==8.5.1 colorama==0.4.6 fastapi==0.168.0 h11==0.16.0 httpcore==1.0.9 httpx==0.29.0 idna==3.22 iniconfig==2.3.1 opentelemetry-api==1.46.1 opentelemetry-instrumentation-asgi==0.67b1 opentelemetry-instrumentation-fastapi==0.67b1 opentelemetry-instrumentation-httpx==0.67b1 opentelemetry-instrumentation==0.67b1 opentelemetry-sdk==1.46.1 opentelemetry-semantic-conventions==0.67b1 opentelemetry-util-http==0.67b1 packaging==26.4 pip==24.3.1 pluggy==1.7.0 pydantic-settings==2.16.4 pydantic==2.14.4 pydantic_core==2.50.5 pytest==9.2.0 python-dotenv==1.2.5 starlette==1.11.2 typing-inspection==0.4.5 typing_extensions==4.16.0 uvicorn==0.56.0 wrapt==2.5.2
```

## Commands and new results

PowerShell from the ShadowAPM root except the separate demo suite. The first sandbox start found no cluster in its remapped local directory. Running the retained helper in the host context succeeded. Identity was verified before tests and again before shutdown. The primary query was read-only.

```powershell
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py start
.venv\Scripts\python.exe -B -c "from backend.tests import stage3_cluster as c
with c.psycopg.connect(dbname=c.NAME, **c.connection_options()) as db:
    c.verify(db)
    print(c.NAME, c.connection_options()['port'],db.info.server_version)"
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
$env:SHADOWAPM_EVALUATE = '1'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no
# From the MovieBookingAPI root in its own shell
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no
# Back in the ShadowAPM shell with the environment above
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no -s backend/tests/test_shield_isolation.py backend/tests/test_shield_live.py backend/tests/test_shield_integration.py
$env:SHIELD_TRIAL = 'privacy'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no -s backend/tests/shield_evaluation.py
# Regular original and sandbox started before live GET trials
$env:SHIELD_TRIAL = 'get'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no -s backend/tests/shield_evaluation.py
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

| New run | Passed | Failed | Skipped | Warnings | Seconds |
|---|---:|---:|---:|---:|---:|
| ShadowAPM full baseline | 406 | 0 | 0 | 2 | 136.27 |
| MovieBookingAPI full | 21 | 0 | 0 | 1 | 16.88 |
| Focused integration, live and isolation | 39 | 0 | 0 | 1 | 25.29 |
| Opt-in seeded evaluation | 1 | 0 | 0 | 1 | 6.32 |
| Opt-in GET evaluation | 0 | 1 | 0 | 1 | 38.07 |

All reported the TestClient deprecation. The full ShadowAPM run also reported the HTTP 422 deprecation. The full baseline includes the existing Stage 3 evaluation. The two explicit Task 4.9 commands are separate from default collection. The GET assertion failed on recurrence. No trial was discarded or repeated. The isolated server stopped. Primary revision remained c728c4191c0a. Local .env and application sources were untouched during this evaluation.
