# Stage 3 verification record

## Controlled original GET profile

The prior Task 3.5 run on Windows with Python 3.13.1 and HTTPX 0.29.0 used live loopback servers, fresh synthetic MovieBookingAPI data, and a SQLAlchemy SQLite registry. From D:\ShadowAPM the recorded command was

```powershell
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -m pytest -q -s -p no:cacheprovider --tb=short
```

175 passed with two warnings. The live test matched five direct and proxied endpoints, then observed 16 successes on each seeded GET workload. All 21 proxy observation UUIDs matched the 21 correlated application server spans among 42 GET server spans. The seat lookup shared its trace ID with a dependency server span. These are historical results from the Task 3.5 log. PostgreSQL integration remains pending.

## Batch 2 preflight

From D:\ShadowAPM_Demo_Apps\MovieBookingAPI the following PowerShell command ran the full demo suite using temporary fixtures.

```powershell
$before = Get-ChildItem data -File -Recurse | Get-FileHash
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short
$result = $LASTEXITCODE
$after = Get-ChildItem data -File -Recurse | Get-FileHash
Write-Output "Files $($before.Count) / $($after.Count), changes $(@(Compare-Object $before $after -Property Path,Hash).Count)"
exit $result
```

17 passed in 19.71 seconds with one Starlette TestClient deprecation warning. All eight files under data matched by path and SHA-256 before and after. This comparison covers the regression run. The demo directory has no Git history for a historical comparison. The app/main.py call site opts only the application into correlation recording because the dependency service shares common/tracing.py. The earlier edit went beyond the two file paths named in the approval request.

The TestClient warning concerns future Starlette support for the installed httpx backend. ShadowAPM also uses the deprecated HTTP_422_UNPROCESSABLE_ENTITY constant at backend/app/routers/registry.py line 116. Its replacement is HTTP_422_UNPROCESSABLE_CONTENT. Both currently retain working behavior.

### Read-only PostgreSQL diagnostics

PowerShell in D:\ShadowAPM. Output reduced to schema and aggregate facts.

```powershell
@'
from backend.app.database import get_engine
from backend.app.config import settings
from sqlalchemy import inspect
with get_engine().connect() as c:
    c.exec_driver_sql("SET TRANSACTION READ ONLY")
    print(c.dialect.name, c.dialect.server_version_info, "matches config", c.exec_driver_sql("select current_database()").scalar()==settings.db_name)
    for statement in [
        "select version_num from alembic_version",
        "select count(*), count(*) filter(where rtrim(lower(base_url),'/')='http://127.0.0.1:9001'), count(*) filter(where base_url like '%%:9001%%'), count(*) filter(where lower(name) like '%%movie%%') from registered_apis",
        "select count(*), count(status_code), count(experiment_id), count(*) filter(where status_code not between 100 and 599 or duration_ms < 0) from telemetry_metrics",
        "select rolcreatedb or rolsuper from pg_roles where rolname=current_user",
        "select count(*) from pg_database where datname='shadowapm_stage3_test'"
    ]:
        print(c.exec_driver_sql(statement).all())
    i=inspect(c)
    print([(a['name'],str(a['type']),a['nullable']) for a in i.get_columns('telemetry_metrics')])
    print(i.get_check_constraints('telemetry_metrics'),[x['name'] for x in i.get_indexes('telemetry_metrics')])
    print("binding configured", settings.proxy_original_api_id is not None)
'@ | .venv\Scripts\python.exe -B -
@'
from backend.app.database import get_engine
from urllib.parse import urlsplit
with get_engine().connect() as c:
    c.exec_driver_sql("SET TRANSACTION READ ONLY")
    for name,url,active,env in c.exec_driver_sql("select name,base_url,is_active,environment from registered_apis"):
        u=urlsplit(url)
        print("movie", "movie" in name.lower(), "active",active,"development",env=="development","http",u.scheme=="http","localhost",u.hostname=="localhost","literal",u.hostname=="127.0.0.1","9001",u.port==9001,"root",u.path in ("","/"))
'@ | .venv\Scripts\python.exe -B -
.venv\Scripts\python.exe -m alembic history
```

PostgreSQL 16.13 matched the configured database. The linked revision b975ddffbd13 matches the repository head, following 6941600b4b21. Two registrations exist. The active development movie entry uses HTTP localhost on port 9001 at the root. The policy requires the literal 127.0.0.1 and an independently configured ID. Zero exact matches and no configured binding. Telemetry has zero rows. The role lacks database creation privileges and shadowapm_stage3_test is absent.

### Proposed Task 3.6 schema

Extend telemetry_metrics. Preserve the existing experiment FK, method, endpoint, duration, UTC timestamp and indexes. Add nullable registered_api_id (integer FK to registered_apis with deletion restricted), correlation_id (native UUID, nonunique index), source (bounded string), error_type (bounded category) and client_status_code (integer). Index registered_api_id with recorded_at for application time ranges. Keep status_code for actual upstream status and permit null for a classified failure before headers. Constrain known codes to 100–599 on new observations. Preserve a known upstream status alongside a later error. Record the selected gateway status separately and leave client status unknown on disconnect. Do not claim delivery.

Historical rows keep all added fields null. Require an original observation to carry identity, UUID, safe route template, method, event time and a known status or allowed error. Validate the typed event before worker insertion. Exclude bodies, raw paths, query values, headers and exception text. Use synthetic historical records at the old revision for upgrade and downgrade verification. Refuse lossy downgrade when new observation data exists. Prove round trips using legacy-only fixtures. Verify negative constraints and full proxy correlation on isolated PostgreSQL before queue work.

### Review boundary

No test database was provisioned. The installed PostgreSQL 16 tools support a separate loopback cluster with its own data directory, port and authentication. Provisioning requires owner approval. No linked migrations or registry changes were made.

## Batch 2 completed verification

The owner approved the separate cluster, synthetic migrations and prior demo activation edit. This entry supersedes the earlier preflight boundary.

### Setup and operation

Windows, PostgreSQL 16.13 x64 and pinned project dependencies. Run PowerShell from D:\ShadowAPM with the Windows account that provisioned the fixture. The one-time provision command created %LOCALAPPDATA%\ShadowAPM-Stage3-PG16 with a private account ACL, a random credential, saved port and separate data subdirectory. It refuses an existing directory. Provision already started the isolated database shadowapm_stage3_test on 127.0.0.1 port 64213.

```powershell
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py provision
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py status
```

For subsequent restarts of the retained server use the following command.

```powershell
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py start
```

The test helper verifies database, role, data directory, port, address and listen setting. It creates a unique run schema for each database fixture and passes the verified connection into Alembic. Ordinary Alembic CLI commands use the linked application database and are outside this procedure. The live rehearsal uses a PostgreSQL registry and isolated synthetic demo data. Existing unrelated registry unit tests retain their SQLite fixtures. Test schemas and demo temporary directories consume disk across reruns.

### Exact verification commands

Use both test variables for each pytest invocation. Matrix keys D and R refer to the demo and linked read-only commands in the preflight section.

```powershell
# M
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short backend/tests/test_telemetry_postgres.py
# L
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short backend/tests/test_proxy_live.py
# W
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short backend/tests/test_observation_worker.py
# C
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short backend/tests/test_observation_worker.py backend/tests/test_telemetry_postgres.py
# F
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short
# G
git diff --check
git diff --cached --stat
git status --short --untracked-files=all
```

Initial M passed 12. Task 3.6 F passed 187 in 30.12 seconds. Initial L passed one, W passed six and Task 3.7 F passed 194. After adding two safeguard tests C passed 20 in 6.77 seconds. Final F passed 196 with two existing warnings in 43.30 seconds, zero failures and zero skips. Times refer to test execution.

### A — Audit and shutdown

```powershell
@'
from backend.tests.stage3_cluster import NAME, connection_options, verify
import psycopg
with psycopg.connect(dbname=NAME, **connection_options()) as db:
    verify(db)
    print("Version and binding", db.execute("SELECT version()::text, current_setting('listen_addresses'), inet_server_port()").fetchone())
    print("HBA",db.execute("SELECT distinct auth_method FROM pg_hba_file_rules").fetchall())
    print("Other sessions", db.execute("SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() AND pid<>pg_backend_pid()").fetchone())
'@ | .venv\Scripts\python.exe -B -
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py stop
@(Get-NetTCPConnection -State Listen | Where-Object LocalPort -in 64213,9001,9101,9002,9102).Count
Test-Path -LiteralPath "$env:LOCALAPPDATA\ShadowAPM-Stage3-PG16\data\PG_VERSION"
Test-Path -LiteralPath "$env:LOCALAPPDATA\ShadowAPM-Stage3-PG16\data\postmaster.pid"
```

Audit confirmed 127.0.0.1, port 64213, SCRAM-SHA-256 only and zero other database sessions. Shutdown succeeded. Port count 0, PG_VERSION present, postmaster.pid absent. Preserve the data directory. No credentials or raw traces are included here.

### Verification matrix

| Task | Acceptance criterion | Test or evidence | Command executed | Actual result | Verification status |
|---|---|---|---|---|---|
| Follow-up | Linked configuration and registration | Read-only diagnostics | R | Active localhost entry and missing binding explain denial | Passed |
| Follow-up | Demo regression and file preservation | Demo suite and file hashes | D | 17 passed, eight files unchanged across that run | Passed |
| Follow-up | Live PostgreSQL workflow | test_original_only | F | Synthetic ID 7, exact origin, five direct comparisons and two matched 16-request workloads per scenario | Passed |
| Follow-up | Trace correlation | test_original_only | F | Each scenario matched all 21 UUIDs and verified seat dependency trace linkage | Passed |
| Follow-up | Deprecations and Git | Preflight and working tree | D, F, G | Two known warnings, empty staged diff, demo lacks Git metadata | Passed |
| 3.6 | Cluster identity and authentication | test_refuse_mismatched_cluster_before_ddl | A, C | SCRAM loopback, mismatch rejected before table creation | Passed |
| 3.6 | Upgrade, downgrade and history | test_historical_round_trip | M, C | Two legacy rows retained exactly, added fields null, four indexes, re-upgrade succeeded | Passed |
| 3.6 | FK and constraints | test_outcomes_and_loss_guard | C | Invalid FK, missing identities, invalid statuses, source and negative duration rejected | Passed |
| 3.6 | UUID and client status distinction | test_outcomes_and_loss_guard | C | Five outcomes round-tripped including absent upstream with 502, known 200 with 504 and cancellation | Passed |
| 3.6 | Loss prevention | test_outcomes_and_loss_guard | C | Correlated downgrade refused, all five rows retained | Passed |
| 3.6 | Privacy | test_reject_unsafe_observation | C | Ten invalid cases rejected including headers, payloads and raw queries | Passed |
| 3.7 | Normal writes | test_original_only normal | F | All 21 committed, every event field matched | Passed |
| 3.7 | Blocked live writes | test_original_only blocked-writer | F | All 21 responses before release, one in flight and two queued, first three committed, 18 dropped | Passed |
| 3.7 | Default FIFO and counters | test_bounded_fifo_and_drain | C | 102 attempts, 101 accepted including in-flight, peak depth 100, newest dropped, all 101 verified in order | Passed |
| 3.7 | Concurrency and responsiveness | test_concurrent_responses_before_insert | C | First response and six concurrent responses finished before release, three persisted and four dropped | Passed |
| 3.7 | Failure isolation and recovery | test_connection_refusal_then_recovery | C | Real connection refusal on unused loopback port. Both HTTP calls succeeded, next event committed once after restoration | Passed |
| 3.7 | Rollback and privacy | test_rollback_and_privacy and concurrency test | C | FK failure rolled back, unsafe template refused, next write succeeded, private markers absent from rows | Passed |
| 3.7 | No automatic retry | test_uncertain_acknowledgement_never_retries | C | Simulated lost acknowledgement, one unknown outcome, exactly one row | Passed |
| 3.7 | Lifecycle and worker faults | test_failed_worker_skips_and_releases and live lifespan | C, F | Fault counted, later submission skipped, pending item accounted for, normal worker stopped | Passed |
| 3.7 | Drain expiry and cleanup | test_expired_drain_distinguishes_pending_from_unknown | C, A | Shortened deadline, two pending discarded and one in-flight unknown, disposal after release, zero remaining sessions | Passed |
| 3.7 | Existing security and forwarding | Regression suite | F | All checks passed | Passed |
| Deployment | Linked database migration | Separate owner approval required | None | Excluded from this batch | Not tested |

### Operating boundaries

Persistence defaults off. Enable SHADOWAPM_TELEMETRY_ENABLED only on an approved migrated target. SHADOWAPM_OBSERVATION_CAPACITY defaults to 100 and accepts 1–100. The writer has its own thread and one-connection pool with zero overflow. Timeouts in seconds are pool 1, connect 2, statement 2 and lock 1. Normal drain is five seconds. A running operation can outlive the drain and its outcome is then uncertain. Counters and pending work are process-local and volatile. No automatic retry. The outage test interrupted the writer connection path only. Production load, service crash recovery and linked database deployment remain untested.
