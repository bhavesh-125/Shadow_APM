# Task 4.8 — Controlled rerun accepted within synthetic scope

The initial failure and stop are preserved below. See [authorized rerun](#authorized-rerun) for current results. Capture remains disabled outside the synthetic tests.

## Initial run

**Release blocked. MovieBookingAPI is excluded from capture approval pending architecture review.** The test-only configuration ended with the isolated run. The local configuration reported disabled. This is a release block enforced by the failing acceptance test and disabled deployment configuration. No new runtime denylist was installed.

## Finding

The independent MovieBookingAPI OpenTelemetry export contained the original synthetic movie path identifier in both `http.target` and `http.url`. The affected server span carried the UUID of the proxied GET matching `/movies/{movie_id}`. The direct control used a different missing-resource path. One governed path marker appeared in two attributes of the same request. The original application is authorized to receive the actual target. Retention in exported traces violates the approved privacy gate.

The demo used its existing file exporter, original source and fresh temporary state. The test scanned exported span fields after demo shutdown and only reported fixed source, field and surface labels. Temporary demo files were removed on context exit before the gate reported failure. No raw traces or marker values are included here. Disabling SHIELD does not sanitize the independent application's own exported spans.

## Observed results before the stop

- The live test used two isolated PostgreSQL registrations, a real Uvicorn proxy, the existing Catalog fixture and MovieBookingAPI with its dependency. All inputs were synthetic. No payment operation was sent.
- Four proxied requests reached the transport once each, with four distinct UUIDs. The Catalog success and Movie missing-resource response matched the control status, content and content type. Catalog receipt and exported Movie server correlations matched. The two synthetic booking probes used a nonexistent show and an extra undeclared field. They produced 404 and 422 respectively. Original outgoing payload bytes matched both inputs. Successful booking writes were not exercised.
- Three offers produced three validated results. The observed booking projection removed seats and replaced the show identifier. The extra field caused one whole-candidate rejection. Three additional invalid or denied requests produced no further dispatch. SHIELD reconciliation passed. Four original observations persisted with matching UUIDs.
- The only detected marker hits were the two independent trace attributes. The test also checked candidate and output contents and representations, captured log messages, demo process output, proxy validation bodies, telemetry rows, counter labels and configuration reason. The failure preceded final log-coverage assertions. Full log coverage, exception formatting and report inspection remain unverified. The Catalog fixture has no equivalent independent trace exporter.
- The mandatory stop prevents claims of complete profile isolation, full response/header and byte coverage, the expanded failure and shutdown matrix, concurrent retention measurements or a post-change full-suite pass. Prior controlled evidence remains separate. Task 4.9 and Stage 5 did not start.

## Commands and outcomes

PowerShell from D:\ShadowAPM. Status initially reported the retained server stopped (helper exit 1, pg_ctl 3). Startup succeeded. The identity helper checked shadowapm_stage3_test, expected role, loopback address, port 64213, data directory and listener configuration. Fresh isolated test schemas only.

```powershell
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py status
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py start
.venv\Scripts\python.exe -B -c "from backend.tests import stage3_cluster as c
with c.psycopg.connect(dbname=c.NAME, **c.connection_options()) as db:
    c.verify(db)
    print(c.NAME, c.connection_options()['port'])"
git diff --check
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
$env:SHADOWAPM_EVALUATE = '1'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no backend/tests/test_shield_live.py
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py stop
.venv\Scripts\python.exe -B -c "from backend.app.database import SessionLocal
from sqlalchemy import text
with SessionLocal() as session:
    session.execute(text('SET TRANSACTION READ ONLY'))
    print(session.execute(text('SELECT current_database(), version_num FROM alembic_version')).one())"
.venv\Scripts\python.exe -B -c "from backend.app.config import settings; from backend.app.shield.policy import configure; print(configure(settings).reason)"
git diff --check
git diff --cached --stat
git status --short --branch --untracked-files=all
```

The existing regression suite ran **before adding the live gate**. It passed 389 in 82.85 s with zero failures, zero skips and two existing deprecations (TestClient and HTTP 422). The new focused gate failed once in 4.45 s with zero passes, zero skips and one TestClient warning. No retries, test exclusions or exporter corrections followed the failure. The retained PostgreSQL server stopped successfully. The read-only primary query returned shadowapm and c728c4191c0a. No primary writes, independent application edits, local environment changes or dependencies were required.

## Initial review request

Decide whether the independent application owner may replace raw target and URL attributes with safe route metadata before export. Any source or exporter change requires separate authorization. The gate must be repeated with the same privacy assertions before the remaining Task 4.8 checks can establish eligibility for evaluation.

## Authorized rerun

The owner approved changes to independent demo tracing and logging only. MovieBookingAPI common/tracing.py filters spans before export in both services. Registered server routes and known client method/path pairs determine names and URL templates. Unmatched routes use /unmatched. Query strings, unknown attributes, event payloads, link attributes and error descriptions are discarded. UUID correlation, trace and parent IDs, link IDs, timestamps and status codes survive. The pinned OpenTelemetry SDK 1.46.1 ending hook and private fields require regression checks on upgrade. Uvicorn access and HTTPX request records are suppressed, exception logs are reduced to fixed text and app/main.py omits the reservation reference from compensation warnings. This reduces diagnostic detail.

Demo tests/test_privacy.py covers identifier-bearing movie, show, booking, dependency seat and reservation-release routes, unmatched paths, server and client export, events, links, errors, compensation and log capture. Both local instances were initially down. Fresh original services ran with temporary data during live tests. The regular original (9001/9101) and sandbox (9002/9102) were left running on loopback after verification. Four health checks passed. Read-only seat lookups returned 200 with linked application server, HTTP client and dependency server spans in each instance.

The local legacy scan found identifier-bearing paths or queries in 93 of 152 files across the two projects and their project-specific temporary directories. Four normal trace files and 89 temporary traces matched. No log file matched. None matched the checked historical numeric probe formats or fixed private labels. Exact prior random values were unavailable. The path-only inventory stays outside version control. No historical files were removed.

### Live and regression results

The original live test passed unchanged first. The expanded test retained its assertions. The proxy used two explicitly authorized profiles and a fresh isolated database schema. The full suite also covered disabled defaults, exact identity and destination, method, template, supported headers, invalid policy and size limits. Catalog used its own query policy and recorded receipt. Its fixture has no independent OTel exporter.

- Six unique local transport attempts included five network requests and one injected write error (502). No duplicate dispatch. Catalog, movie and dependent seat reads agreed with direct controls on status, body and content type. Synthetic booking requests preserved bytes and returned 404 and 422. No live purchase or payment was requested. Three denied, wrong-profile or malformed inputs added no dispatch or capture.
- Five approved projections, zero unapproved outputs, one whole-candidate rejection for the unknown field and six persisted observations. Telemetry and SHIELD counts reconciled. The failed local attempt can produce a candidate without upstream receipt. Credentials were excluded, seats omitted and governed identifiers and page values substituted.
- Zero observed prohibited marker hits in the rerun. Checks included candidate and output structures and representations, demo output and exported spans, proxy application, Uvicorn access/error and HTTP client diagnostics, formatted exceptions, validation and error responses, telemetry, counters, configuration diagnostics, pytest reports and existing evidence. Original applications receive authorized request data. The results cover only the synthetic surfaces exercised.

### Fault isolation

Controlled ASGI requests used mock upstream responses and an isolated PostgreSQL writer. Each pause used one active item and one waiting slot. Cooperative barriers exercise independence, without measuring synchronous sanitizer cost.

- Three unchanged responses and three persisted observations while SHIELD paused. One full drop and two successful completions after release. Replacing the policy while paused gave two stale discards and one full drop. Shutdown gave one unresolved active item, one waiting discard and one full drop. Weak references cleared after inspection references were released.
- Pausing the writer produced one telemetry drop and three successful captures. Refusing three SQL inserts produced three write failures and three successful captures. Three sanitizer failures still allowed three observations to persist. Registry unavailability returned 503 with zero sends and offers.
- All eight captures finished while POST responses were held. Four disconnects (400), four deadlines (504) and one immediate write failure (502) produced nine distinct attempts, nine uncertain outcomes and nine persisted observations. Counts reconciled without retries.

### Temporary retention

Eight simultaneous requests per case with a 100 ms registry hold. Each of the first four cases held eight parse slots totaling 2,220,160 shallow bytes for dictionaries and lists. Remaining cases held zero slots. Durations measure assignment to clearing. Working set includes test references and allocator effects and need not return to baseline.

| Case | Body bytes | Slot lifetime ms | Working set MiB before / held / after |
|---|---:|---:|---|
| Slow | 65536 | 114.79–129.39 | 105.20 / 108.36 / 105.83 |
| Denied | 65536 | 104.11–119.64 | 105.98 / 109.07 / 106.00 |
| Cancelled | 65536 | 106.04–122.54 | 106.14 / 108.82 / 106.09 |
| Disconnect pending before dispatch | 65536 | 103.22–117.85 | 105.89 / 108.26 / 106.10 |
| Unavailable | 65536 | — | 106.23 / 107.01 / 107.03 |
| Disabled | 65536 | — | 107.03 / 107.55 / 107.58 |
| Above capture limit | 65537 | — | 107.59 / 108.17 / 108.21 |
| Original maximum | 1048576 | — | 109.21 / 116.10 / 116.10 |

Every slot cleared. Only slow eligible requests queued projections containing a replacement marker. No raw bodies or parse trees entered these items. Denial and cancellation prevented sends. A pending disconnect suppressed capture while the original transport still started once per request before cancellation. All observed outbound bodies were byte-identical.

### Verification commands

MovieBookingAPI root, PowerShell. Existing app tests passed 8, initial focused privacy tests passed 3 and the final complete suite passed 21 (17 existing and 4 new) in 13.97 s. Each run reported one TestClient deprecation. No failures or skips.

```powershell
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no tests/test_app.py
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no tests/test_privacy.py
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no
```

ShadowAPM root, PowerShell. Status reported stopped initially. Identity verification and shutdown succeeded. The live command ran before and after extending coverage (1 passed in 6.17 s and 1 passed in 3.98 s). Isolation passed 16 in 9.97 s. Each focused run reported one TestClient warning. Full regression passed 406 in 96.07 s with TestClient and HTTP 422 deprecations. Zero failures or skips on rerun. The evaluation flag enables the existing Stage 3 suite only. Read-only primary revision remained c728c4191c0a.

```powershell
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py status
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py start
.venv\Scripts\python.exe -B -c "from backend.tests import stage3_cluster as c
with c.psycopg.connect(dbname=c.NAME, **c.connection_options()) as db:
    c.verify(db)
    print(c.NAME, c.connection_options()['port'])"
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no backend/tests/test_shield_live.py
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -B -m pytest -q -s -p no:cacheprovider --tb=short --show-capture=no backend/tests/test_shield_isolation.py
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no backend/tests/test_shield_live.py
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
$env:SHADOWAPM_EVALUATE = '1'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short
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

At the end of the rerun, Task 4.8 awaited owner review and neither Task 4.9 nor Stage 5 had started.

## Authorized historical cleanup after acceptance

The owner accepted Task 4.8 within its synthetic scope. The original failure and successful rerun above remain separate. This cleanup concerned the existing local inventory only. The original path list is retained outside the repository. Below is the sanitized inventory with counts verified from the actual JSONL records.

| Inventory group | Files | Historical spans removed | Corrected spans kept before restart |
|---|---:|---:|---:|
| Temporary Stage 3 measurement | 22 | 23,100 | 0 |
| Temporary original integration | 66 | 3,102 | 0 |
| Temporary smoke | 1 | 2 | 0 |
| Regular dependency sandbox | 1 | 46 | 3 |
| Regular dependency original | 1 | 55 | 3 |
| Regular application sandbox | 1 | 290 | 5 |
| Regular application original | 1 | 324 | 5 |

All 93 paths were unique, canonical, single-link files under the expected trace directories owned by the current local account. Every JSON record matched the expected service. Temporary groups were verified against fixture prefixes and legacy HTTP exports. All four listeners were absent before rotation. Exclusive Windows handles and preflight content digests guarded against active writers and file changes. No wildcard deletion. Removed 89 temporary traces by individual handle and rewrote four regular files under exclusive access after isolating and verifying the corrected data. The regular files held December 27 legacy records and December 30 corrected records in distinct periods. Retained all 16 corrected records and checked the rewritten bytes. Total 26,919 historical records removed. Zero files skipped. Four regular paths remained from the 93.

Both instances restarted. All four health checks passed. Fresh synthetic seat lookups produced matching UUIDs, linked application server, client and dependency spans, safe templates, 200 statuses and ordered timestamps. No raw probe path was observed. The four regular files remain active. The inventory was project-specific. Ordinary logical deletion cannot establish physical erasure or exclude copies elsewhere.

The demo pins OpenTelemetry SDK 1.46.1 as verified from requirements and installed metadata during Task 4.9. The earlier 1.46.0 reference was inaccurate. The internal span-ending hook and private fields are version-sensitive. Retest before any SDK change. Log suppression reduces request and exception diagnostics. No further independent application source changes were made.
