# Stage 3 completion evidence

## Primary database and recovery

Windows, PostgreSQL 16.13, database shadowapm on 127.0.0.1 port 5432, public schema. The preflight used a read-only SQLAlchemy connection. At b975ddffbd13 alembic_version had one row and registered_apis had two active development rows (IDs 1 and 2). ID 1 alone matched both the movie name and exact http://localhost:9001 URL. experiments, experiment_events, telemetry_metrics, anomaly_alerts and diagnostic_reports were empty.

The private backup is %LOCALAPPDATA%\ShadowAPM-Backups\stage3-b975ddffbd13\shadowapm.dump. Size 21812 bytes. SHA-256 6c53ee2adf38e211f3e18e822985d92296284fc5f1b1de7a798d7445a9840990. Keep this database-level archive under the owner account ACL. Cluster roles and server configuration have separate lifecycles.

Before any primary migration, PostgreSQL 16 pg_dump -Fc captured the whole database. pg_restore -l included all seven TABLE DATA entries. A full pg_restore --no-owner --no-acl --single-transaction into a fresh recovery_stage3 database on the verified isolated cluster succeeded. Compared all seven tables including every original value. Recovery copy retained.

For recovery, pause writers, preserve a current backup and verify the original file with Get-FileHash -Algorithm SHA256. Use a fresh empty database on an approved isolated PostgreSQL 16 instance. Authenticate securely as its owner. Substitute the validated recovery endpoint, user and empty database below.

```powershell
$archive = "$env:LOCALAPPDATA\ShadowAPM-Backups\stage3-b975ddffbd13\shadowapm.dump"
Get-FileHash -Algorithm SHA256 -LiteralPath $archive
& 'C:\Program Files\PostgreSQL\16\bin\pg_restore.exe' -l $archive
& 'C:\Program Files\PostgreSQL\16\bin\pg_restore.exe' --no-owner --no-acl --single-transaction -h 127.0.0.1 -p $recoveryPort -U $recoveryOwner -d $emptyDatabase $archive
```

Check revision, all seven table counts, registrations, sequences, constraints and ownership. Reconcile subsequent writes and obtain separate authorization before any primary cutover. The archive predates telemetry activation. Keep the current primary intact during rehearsal.

## Development activation and Task 3.8

Alembic upgraded the primary to a2c4f68db731 using a verified SQLAlchemy Connection inside engine.begin(). The transaction rechecked the archive SHA-256, the database and revision and compared all rows to the recovery copy before upgrading. It verified both foreign keys, four indexes, the correlated outcome check, nullable fields and row preservation before changing only ID 1's URL. The local ignored .env now binds SHADOWAPM_PROXY_ORIGINAL_API_ID=1 and SHADOWAPM_TELEMETRY_ENABLED=true. A TestClient call to /proxy/1/movies/1 against a fresh demo returned 200. One primary GET metric for /movies/{movie_id} matched the UUID of the response and application server span.

The approved revision restricted correlated observations to GET. Separate revision c728c4191c0a permits GET and POST. Tested isolated round trip and protected downgrade first. Before the second upgrade the same backup procedure produced %LOCALAPPDATA%\ShadowAPM-Backups\stage3-a2c4f68db731\shadowapm.dump, 24941 bytes, SHA-256 a4b8a7d61a5f13e770c5da8358f001a865dfa2ecdabbd3ece68d9570ea408ada. Rehearsed recovery in recovery_stage3_get and compared all seven tables including the new metric. Verified final primary revision, constraints, indexes and unchanged data. Recovery instructions above also apply to this later snapshot with the corresponding file and digest.

### Test commands from D:\ShadowAPM

```powershell
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py start
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short backend/tests/test_proxy_live.py::test_synthetic_writes backend/tests/test_telemetry_postgres.py backend/tests/test_proxy_forwarding.py
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short
git diff --check
```

64 focused and 210 full tests passed, two existing full-suite warnings. Diff check passed with line-ending warnings. Fresh isolated synthetic demo and PostgreSQL test registry. Live POST returned 201 then 200 and confirmed one payment. The second booking committed before a test-only response delay of 1.5 seconds exceeded the 0.6-second test deadline. Three attempts, three application server spans and three matching telemetry rows. Timeout returned 504 and X-ShadowAPM-Write-Outcome unknown. No retry. Reconcile uncertain outcomes before considering any manual retry. No exactly-once guarantee.

### Task 3.9 — Security and failure isolation verified

In D:\ShadowAPM with SHADOWAPM_TEST_PG=stage3 and SHADOWAPM_TEST_DEMO=D:\ShadowAPM_Demo_Apps\MovieBookingAPI, ran .venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short (228 passed, two existing warnings, 49.54 seconds) and git diff --check (exit 0 with line-ending warnings). Updated backend/app/proxy/validation.py and tests test_proxy_validation.py, test_proxy_forwarding.py and test_observation_worker.py. Verified split body at and over 1 MiB, header casing and framing, invalid numbers, POST denial and redirect, isolated registry refusal with zero dispatch and subsequent recovery. Repeated destination, cookie isolation, timeout, cancellation, pool, metadata, saturation, failure and shutdown tests. Next 3.10 independent profile and evaluation.

## Task 3.10 onboarding

The second fixture is a standalone Python standard-library HTTP server at backend/tests/fixtures/catalog.py. Run it in a separate terminal with `.venv\Scripts\python.exe -B backend/tests/fixtures/catalog.py`. The automated test starts it in a separate thread and launches MovieBookingAPI separately. The two apps share no domain logic or database. The test used the real registry router and an isolated PostgreSQL schema.

1. Register the active development origin and exact base path via POST /api-registry. Example JSON is `{"name":"Catalog","base_url":"http://127.0.0.1:9201/v1","environment":"development"}`.
2. Use the returned ID in the operator's SHADOWAPM_PROXY_PROFILES JSON array. ID 2 below is from a fresh test schema only. The existing primary ID 2 belongs to a different registration.
3. Restart the development backend bound to loopback. Request GET /proxy/{id}/v1/items/4?page=7 and compare with GET /v1/items/4?page=7 at the approved origin.

```json
[{"api_id":2,"port":9201,"base_path":"/v1","routes":["/v1/items/{id}"],"query_key":"page","query_max":10}]
```

The additional fixture policy requires explicit unique IDs and ports in 9200–9299, literal IPv4 loopback, canonical base segments, bodyless GET and numeric template parameters. The optional positive integer query key accepts one bounded value. Other paths and queries fail closed. Six interleaved calls, three per API, matched direct bytes, unique UUIDs, API IDs and safe PostgreSQL templates. The catalog received only its own three proxy UUIDs. Disabled, mismatched and cross-profile attempts were denied. Public DNS, TLS/peer verification, authentication, quotas, session credentials and provider permissions require further review before any external integration.

### Matched evaluation on the isolated cluster

```powershell
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short backend/tests/test_proxy_profiles.py
$env:SHADOWAPM_EVALUATE = '1'
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short -s backend/tests/test_stage3_evaluation.py
```

The focused onboarding suite passed ten cases. Below are the measurements from the dedicated evaluation invocation. Five modes ran three times in rotated order. Each used the same MovieBookingAPI read-only seed 17, 8 warm-ups excluded and 48 sequential measured requests, concurrency one, HTTPX client with connection reuse, fresh synthetic original data, local TCP and PostgreSQL 16.13. All 720 measured responses returned 200 and matched reference bytes and content type. The normal registry binding used synthetic ID 7.

Direct bypassed the proxy. Forward mode suppressed Attempt.finish only in the test, keeping proxy authorization, UUID and dispatch bookkeeping. Normal used full persistence. Delayed added 20 ms per insert. Saturated held the first write until all responses arrived. All modes used an eight-slot test queue to exercise pressure. Default capacity 100 was tested separately. Warm-up writes drained before timing. End-to-end latency is client request start through buffered response. RPS includes the client-side validation loop and excludes post-run drain. CPU is process CPU time for the combined test runner, client and proxy, excluding the separate demo and database processes. RSS is that process's Windows working set at the end of each timed interval. These samples cannot isolate proxy-only resource use.

| Trial | Mode | N | Errors | Median ms | p95 ms | RPS | CPU ms | RSS MiB | Queue peak | Saved | Drops | Unknown |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | direct | 48 | 0 | 4.958 | 9.655 | 170.5 | 187.5 | 104.47 | 0 | 0 | 0 | 0 |
| 1 | forward | 48 | 0 | 9.104 | 13.401 | 100.9 | 390.62 | 105.04 | 0 | 0 | 0 | 0 |
| 1 | normal | 48 | 0 | 11.766 | 15.998 | 79.88 | 437.5 | 105.47 | 1 | 48 | 0 | 0 |
| 1 | delayed | 48 | 0 | 13.104 | 22.432 | 67.86 | 578.12 | 105.54 | 8 | 35 | 13 | 0 |
| 1 | saturated | 48 | 0 | 10.992 | 16.331 | 83.35 | 437.5 | 105.84 | 8 | 9 | 39 | 0 |
| 2 | forward | 48 | 0 | 10.576 | 16.396 | 87.42 | 437.5 | 105.89 | 0 | 0 | 0 | 0 |
| 2 | normal | 48 | 0 | 12.931 | 18.001 | 71.38 | 453.12 | 105.89 | 1 | 48 | 0 | 0 |
| 2 | delayed | 48 | 0 | 11.733 | 15.913 | 75.08 | 500 | 105.9 | 8 | 32 | 16 | 0 |
| 2 | saturated | 48 | 0 | 10.602 | 14.908 | 88.95 | 328.12 | 105.9 | 8 | 9 | 39 | 0 |
| 2 | direct | 48 | 0 | 5.529 | 10.82 | 158.76 | 140.62 | 105.96 | 0 | 0 | 0 | 0 |
| 3 | normal | 48 | 0 | 13.034 | 17.584 | 73.43 | 562.5 | 105.96 | 1 | 48 | 0 | 0 |
| 3 | delayed | 48 | 0 | 11.217 | 17.06 | 82.7 | 375 | 105.96 | 8 | 32 | 16 | 0 |
| 3 | saturated | 48 | 0 | 10.3 | 15 | 89.19 | 328.12 | 105.97 | 8 | 9 | 39 | 0 |
| 3 | direct | 48 | 0 | 5.594 | 9.939 | 160.75 | 171.88 | 105.98 | 0 | 0 | 0 | 0 |
| 3 | forward | 48 | 0 | 10.203 | 15.528 | 88.29 | 296.88 | 106.01 | 0 | 0 | 0 | 0 |

### Summary

Each reported latency and RPS is the median of the three corresponding trial statistics. Trial p95 uses nearest rank. No p99 estimate. Relative overhead is 100 × (mode median − direct median) / direct median. Counts sum measured requests only. Direct and forward have no persistence attempts.

| Mode | Median ms | Median trial p95 ms | RPS | Overhead | Committed | Dropped |
|---|---:|---:|---:|---:|---:|---:|
| direct | 5.529 | 9.939 | 160.75 | 0.0% | 0 | 0 |
| forward | 10.203 | 15.528 | 88.29 | 84.5% | 0 | 0 |
| normal | 12.931 | 17.584 | 73.43 | 133.9% | 144 | 0 |
| delayed | 11.733 | 17.06 | 75.08 | 112.2% | 99 | 45 |
| saturated | 10.602 | 15 | 88.95 | 91.8% | 27 | 117 |

All 342 saved rows including warm-ups had unique UUIDs found among the 672 correlated server spans. Of those rows, 270 were measured and 72 belonged to warm-ups. Stored outcomes were verified against the submitted UUIDs. The normal profile retained 144 of 144. Delayed delivery dropped 45 of 144 and saturation dropped 117 of 144. No unknown outcomes in these measurements. This small development experiment does not estimate production capacity.

## Final regression and acceptance matrix

PowerShell from D:\ShadowAPM. S is the primary smoke command run once after revision a2c4f68db731. Running it again adds another GET observation. F is the final complete regression command. For future integration runs start the fixture first using the procedure in verification.md. The shell variables apply to the test process only.

```powershell
# S
@'
from backend.tests.test_proxy_live import SERVERS
from backend.app.main import app
from backend.app.database import get_engine
from backend.app.config import settings
from pathlib import Path
from fastapi.testclient import TestClient
import subprocess, tempfile, json, time, asyncio
from uuid import UUID
assert settings.telemetry_enabled and settings.proxy_original_api_id==1
demo=Path(r'D:\ShadowAPM_Demo_Apps\MovieBookingAPI')
run=Path(tempfile.mkdtemp(prefix='shadowapm-smoke-'))
p=subprocess.Popen([demo/'.venv/Scripts/python.exe','-B','-c',SERVERS,demo],cwd=run)
try:
    for i in range(400):
        assert p.poll() is None
        if (run/'ready').exists(): break
        time.sleep(.1)
    assert (run/'ready').exists()
    with TestClient(app) as client:
        r=client.get('/proxy/1/movies/1')
        assert r.status_code==200
        uid=UUID(r.headers['x-correlation-id'])
    assert app.state.worker.counts['persisted']==1
finally:
    (run/'stop').touch()
    p.wait(timeout=30)
with get_engine().connect() as c:
    row=c.exec_driver_sql('select registered_api_id,endpoint,http_method,status_code,client_status_code,error_type from telemetry_metrics where correlation_id=%s',(uid,)).one()
    assert tuple(row)==(1,'/movies/{movie_id}','GET',200,200,None)
spans=[json.loads(s) for s in (run/'data/traces/movie-app-original.jsonl').read_text().splitlines()]
assert sum(s['attributes'].get('shadowapm.correlation_id')==str(uid) for s in spans)==1
print('GET 200, one matching primary metric and exported UUID, template only')
'@ | .venv\Scripts\python.exe -B -
# F
$env:SHADOWAPM_EVALUATE = '1'
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short
git diff --check
git diff --cached --stat
git status --short --untracked-files=all
.venv\Scripts\python.exe -m alembic heads
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py stop
```

F passed 239 tests in 66.09 seconds with two deprecations, zero failures and zero skips. The dedicated measurement run above supplies the performance data. The full suite independently repeated the evaluation assertions. The Starlette TestClient HTTPX backend and the registry's HTTP 422 constant are deprecated. No dependency upgrade was performed.

P denotes the two verified pg_dump/pg_restore rehearsals, Alembic command.upgrade with an identity-checked connection and before/after SQL comparisons detailed above. E denotes the dedicated evaluation invocation, G the Git commands, and B the earlier commands in verification.md. The earlier matrix includes names and results of all migration, queue, failure and demo tests. Previous SQLite-only verification limitations are superseded by the PostgreSQL tests here.

| Task | Acceptance criterion | Test or evidence | Command executed | Actual result | Verification status |
|---|---|---|---|---|---|
| Primary | Identity, revision, counts and recovery | Both private full archives restored on fixture | P | Seven tables matched at both snapshots, hashes rechecked | Passed |
| Primary | Existing data, indexes, FKs and constraints | Transactional upgrades and read-only audit | P | c728c4191c0a, four indexes, two FKs, correlated check, two registrations | Passed |
| Primary | Authorized URL, binding and operational telemetry | ID 1 direct through configured FastAPI and real upstream | S | 200, one primary metric, matching server UUID, template only | Passed |
| 3.1 | Scope and architecture | Owner-approved v1.2, 15 sections and roadmap | B | Baseline and handoff recorded | Passed |
| 3.2 | Independent destination checks and async registry | Policy tests, delayed lookup, offline registry | F | Rejections before send, unrelated work continued, recovery succeeded | Passed |
| 3.3 | Typed paths, headers, framing and body limits | test_proxy_validation | F | Rejected malformed inputs including mixed casing and ambiguous lengths | Passed |
| 3.4 | Live GET support, transport isolation and limits | test_original_only, test_proxy_transport | F | Five routes matched, no cookie mixing, ninth connection refused on saturation | Passed |
| 3.5 | Timing, classifications, UUID and trace linkage | Observation tests and live spans | F | 21/21 events matched per live GET scenario. Dependency linkage verified | Passed |
| 3.6 | Legacy compatibility, rollback, constraints | test_telemetry_postgres | F | Legacy values preserved, both lossy rollbacks refused, new outcomes valid | Passed |
| 3.7 | Bounded FIFO, isolation and cleanup | test_observation_worker and live test | F | Peak 100, 101 retained including in-flight, one newest lost. Blocked, failed and uncertain writes isolated | Passed |
| 3.8 | JSON validation and exact payload | test_post_bytes_and_status, test_post_stream_validation, test_reject_unsafe_post | F | Exact bytes and supported responses, 1 MiB accepted, excess and ambiguous inputs denied | Passed |
| 3.8 | Authorization, timing, single dispatch and no redirect | test_post_authorization, test_post_redirect_never_followed, test_synthetic_writes | F | Three sends for three operations, one synthetic payment, committed delayed booking returned 504 unknown | Passed |
| 3.8 | Privacy and linkage | test_synthetic_writes and marker assertions | F | Three UUIDs matched, no booking reference or test payment method in metrics | Passed |
| 3.9 | Sandbox, dependency and malformed URL denial | Policy mismatch and encoded path tests | F | No unauthorized dispatch | Passed |
| 3.9 | Cookie, environment and concurrency isolation | test_cookie_isolation_and_connection_bounds, test_admission_limit | F | Sequential and overlapping calls isolated, connection and admission limits enforced | Passed |
| 3.9 | Deadline, size, cancellation and cleanup | Trickle, disconnect and response limit tests | F | 504 on deadline, 5 MiB ceiling, upstream closed | Passed |
| 3.9 | Registry and writer outages, worker failure, overflow and drain | Registry refusal, write recovery, failed consumer and expired drain tests | F | Registry outage failed closed. Write outage preserved responses. Pending and unknown counted separately | Passed |
| 3.9 | Log and database privacy, regression | Synthetic markers, real database comparisons and GET/POST suite | F | Markers absent in tested log paths and telemetry, all tests passed | Passed |
| 3.10 | Independent configuration-only onboarding | test_configuration_only_onboarding | F | Two API registrations, six distinct UUIDs, six correctly associated rows, negative cases denied | Passed |
| 3.10 | Reproducible evaluation | test_matched_workloads | E, F | 15 trials, 720 measured, all matched. Trial data and caveats above | Passed |
| Close | Working tree, safety and resources | Git checks and listener audit | G, F | Empty staged diff, test services stopped, fixture retained, primary port 5432 still listening | Passed |

### Operational limits

The primary is configured for the original synthetic development service. Run that service and its simulated dependency before interactive use. The test services were shut down. Additional fixture bindings apply only to their configured environments. The queue is volatile and the writer can drop new observations. Gateway errors do not prove whether a dispatched write committed. No replay, fault engine or idempotency mechanism was introduced. Logs, traces and third-party systems outside the tested configuration require their own review. No production capacity or universal compatibility claim is supported.
