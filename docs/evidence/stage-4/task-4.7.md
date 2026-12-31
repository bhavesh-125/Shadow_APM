# Task 4.7 — MIRROR-PROXY integration

The owner accepted the [Task 4.6 re-evaluation](task-4.6-reevaluation.md) and authorized proxy integration only. The activation default is false. Explicit enablement and a valid exact development or test policy identify a controlled synthetic profile. The operator is responsible for supplying synthetic traffic. Booking capture additionally requires the test environment. Payments and health remain excluded. The deployment configuration was not enabled during this task.

## Submission and lifetime

The proxy lifespan compiles optional configuration and starts a separate SHIELD worker only with valid policies. Original admission, registry, approved origin and exact outbound URL checks precede candidate construction. Stage 3 retains its original bytes. A request-local, representation-suppressed slot can retain the validated JSON object for configured small test POSTs during lookup. Projection uses original header names only and a trusted template. The request handler clears the slot before dispatch and on early exit.

For an eligible candidate, the existing disconnect listener gets the first opportunity to observe a pending ASGI disconnect. A known disconnect suppresses submission while the original transport keeps its Stage 3 disconnect race. Cancellation during lookup never starts dispatch. The final eligibility check rechecks consumer availability and policy object identity. The local attempt starts, then one synchronous offer calls put_nowait before awaiting transport. Queue capacity does not affect eligibility. Failed transport can leave a submitted candidate. The consumer has no business, replay or fault-injection operation.

## Acceptance matrix

| Criterion | Verification |
|---|---|
| Activation and failures | test_optional_failures covers disabled, malformed, development POST, unavailable worker, projection, insertion, submission, consumer and worker startup failures. Original response and bytes preserved. |
| Submission order and count | test_submission_order_and_fidelity records registry, Attempt.start, put_nowait and transport entry in order. Held GET and POST responses allow processing before release. One send, matching UUID, 201 status, ETag and original body. Set-Cookie filtered. |
| Source and queue privacy | Direct test-only inspection at insertion confirms removal of request credentials and identifiers, template-only paths, policy-owned marker for the private integer, no raw body and metadata-only observations. Fixed counters and captured logs excluded injected exception text. |
| Denied and invalid requests | test_pre_submission_rejections covers inactive registration, wrong destination, denied cookies, malformed JSON, duplicate keys, invalid root, and one byte over 1 MiB. No dispatch or offers on these rejections. |
| Ineligible but forwardable | Unconfigured route, unknown header and undeclared JSON field forward without submission. 65536 bytes eligible, 65537 and 1048576 bytes forward intact without capture. |
| Profile isolation | test_catalog_binding verifies a separate local GET profile with dynamic numeric path and bounded query. The original query reaches transport while the candidate holds the configured synthetic one. |
| Dispatch race | test_dispatch_boundaries covers cancellation during registry lookup, a pending ASGI disconnect before start, disconnect after submission and policy replacement before start. Only the post-start disconnect made an offer. Both disconnect scenarios preserve the original single-send race and uncertain POST reporting. |
| Timeout and failure | test_failed_or_timed_out_post shows immediate write error and held transport deadline returning 502 and 504 respectively. Both had one accepted offer, one send, transport cleanup and unknown write outcome. |
| Queue independence | test_saturation_independent_telemetry holds one in flight plus one waiting. Three eligible calls yield three attempts, two accepted and one full drop. All three original observations persisted with safe templates before SHIELD release. test_telemetry_refusal_and_consumer_exit verifies capture during telemetry refusal and forwarding after unexpected consumer exit. |
| Temporary memory | test_parse_lifetime holds eight concurrent exact-limit synthetic POSTs during a 100 ms registry barrier. The final focused run measured 2,220,160 shallow bytes total for eight decoded dictionaries and their removed arrays. Lifetimes from validation return to projection completion ranged from 108.73 to 127.61 ms. All slots cleared before the first transport proceeded, all eight original byte strings matched and eight candidates contained only the declared marker. |

The temporary memory figure excludes individual values, original bytes and process overhead. It is a fixture measurement, not a worst-case bound. The eight requests used a controlled registry barrier and synthetic transport. The database check used the existing isolated telemetry writer. End-to-end log and exporter verification and integrated performance evaluation remain Tasks 4.8 and 4.9.

## Commands and results

PowerShell from D:\ShadowAPM. Initial status reported a stopped retained server (pg_ctl 3, helper exit 1). Startup succeeded. The helper verified shadowapm_stage3_test on 127.0.0.1 port 64213, role, data directory and loopback-only binding. Integration tests use isolated schemas.

```powershell
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py status
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py start
.venv\Scripts\python.exe -B -c "from backend.tests import stage3_cluster as c
with c.psycopg.connect(dbname=c.NAME, **c.connection_options()) as db:
    c.verify(db)
    print(c.NAME, c.connection_options()['port'])"
$env:SHADOWAPM_TEST_PG = 'stage3'
.venv\Scripts\python.exe -B -m pytest -q -s -p no:cacheprovider --tb=short backend/tests/test_shield_integration.py
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short -k shield
git diff --check
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
$env:SHADOWAPM_EVALUATE = '1'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short
```

The focused integration command ran three times as coverage expanded. The first 16 passed in 6.10 s. The next 22 passed in 6.30 s and the final 22 in 6.38 s. The combined SHIELD command passed 150 in 14.67 s with 239 deselected. Each focused run had one existing TestClient deprecation warning and zero failures or skips.

The full regression suite passed 389 in 82.39 s with zero failures, zero skips and two known warnings (TestClient and HTTP 422 deprecations). The existing Stage 3 evaluation runs with its own fixtures. No Stage 4.9 performance trial was run.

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

The retained test instance stopped successfully. The read-only query returned shadowapm and c728c4191c0a. No primary writes, migration changes, demo source edits or new infrastructure. Git diff check exited 0 with line-ending notices. Task 4.7 awaits owner review.
