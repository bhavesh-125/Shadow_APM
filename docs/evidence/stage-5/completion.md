# Stage 5 acceptance — supervised local reads

**Complete within the controlled synthetic Windows profile.** The owner authorized all three batches after accepting Stage 4. [Design](../../STAGE_5_ECHO_BOX_DESIGN.md) · [Database](batch-1.md) · [Handoff and isolation](batch-2.md) · [Performance and research](evaluation.md) · [Final raw measurements](matrix-3.txt) · [Paired comparisons](matrix-3-pairs.csv).

## Acceptance matrix

| Requirement | Verified result |
|---|---|
| Default off and limited authority | Passed. Startup requires a trusted grant, matching SHIELD and telemetry, approved local sandbox, fresh active registrations, live lease and verified isolated storage. Production and original destinations cannot be selected by replay input. |
| Privacy and reads only | Passed for the fixtures. Independent validation, empty GET only, rebuilt path and headers, no raw values in the ledger. Original credentials and user identifiers excluded. No replay of successful or uncertain POST including padded and largest valid bodies. |
| Original semantics | Passed. Single sends and response controls matched. Disconnect, cancellation, deadline, non-200 and failed ASGI delivery yielded no sandbox request. No dependency on sandbox response. |
| At most one dispatch | Passed. Concurrent conflict, restart with retained UUID, budget, uncertain reservation, revoke after confirmation, failed terminal update and cancellation tested. Unknown can remain after a crash. No rehydration or retry. |
| Isolation | Passed within trusted local scope. Verified listener and established peer PID, exact synthetic route, separate demo state, templates and trace IDs. The independent catalog adapter received only the fixed target item. No external egress authority or firewall changes. |
| Parser and lifecycle | Passed. Separate 8 KiB and 32-field header limits, 64 KiB body, malformed responses, one consumer, bounded join, queue and age, pressure, timeouts and shutdown tested. |
| Migration | Passed upgrade, downgrade and re-upgrade, rejection with retained sandbox, fresh isolated schema checks and telemetry compatibility. No primary migration. |
| Nominal utility | Passed 100/100 measured reads on each adapter at 5/s after ten warm-ups. All matched original telemetry, replay UUID and audit records. |
| Integrated stress | Passed 65 arms of 1,000 requests each, 90 comparisons. No hard or recurring failure in either scheduling window. Worst measured synchronous step 1.210 ms, limit 10 ms. Maximum five-cycle growth 3.32 MiB, limit 5 MiB. |
| Original persistence | Passed 65,000/65,000 with zero writer loss. Separate replay shedding under stress is included in the counter tables. |
| Regression | Full ShadowAPM 466 passed in 115.27 s. Six additional negative-path tests added after collection passed separately in 6.45 s. MovieBookingAPI 21 passed in 13.92 s. No regression failure. |

The final normal paired median client p95 change was +0.540 ms versus fully disabled and +0.433 ms versus SHIELD alone. The first complete run failed recurring CPU thresholds and remains available in [matrix 2](matrix-2.txt). Final normal paired CPU increase fell from 19.510 to 8.846 points against fully disabled. Failed-response stress still crossed the first-window CPU trigger twice in five. Time spent waiting during slow or stale drain can decrease measured CPU fraction. Timing wrappers are part of the workload. The data cannot isolate all scheduling effects.

## Regression and operational checks

From ShadowAPM root, with the retained isolated cluster running. The two original listener processes were verified by parent, PID, command and port before temporarily releasing 9001/9101 for the existing isolated fixture suite. The sandbox remained separate. Existing Stage 4 regression tests ran with ECHO off. No full Stage 4 matrix repeat.

```powershell
$env:SHADOWAPM_TEST_PG='stage3'
$env:SHADOWAPM_TEST_DEMO='D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
$env:SHADOWAPM_EVALUATE='1'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no
```

Six later tests were run separately in a fresh shell. The remaining 27 in that file were already covered.

```powershell
$env:SHADOWAPM_TEST_PG='stage3'
$env:SHADOWAPM_TEST_DEMO='D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no backend/tests/test_echo.py -k 'no_response_signal or revoked_after_confirm'
```

From the independent MovieBookingAPI root

```powershell
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no
```

Existing warnings were the TestClient deprecation and, in the full ShadowAPM suite, the deprecated HTTP 422 constant. Restored the two original services after testing. All four local health endpoints reported the expected instance. No independent source, local .env or primary database changes. Verified shadowapm_stage3_test at port 64213 version 160013 and stopped it. Primary read-only revision remained c728c4191c0a.

```powershell
.venv\Scripts\python.exe -B -c "from backend.tests import stage3_cluster as c
with c.psycopg.connect(dbname=c.NAME, **c.connection_options()) as db:
    c.verify(db)
    print(c.NAME, c.connection_options()['port'],db.info.server_version)"
if ($LASTEXITCODE) {throw 'identity'}
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py stop
if ($LASTEXITCODE) {throw 'stop'}
.venv\Scripts\python.exe -B -c "from backend.app.database import SessionLocal
from sqlalchemy import text
with SessionLocal() as session:
    session.execute(text('SET TRANSACTION READ ONLY'))
    print(session.execute(text('SELECT current_database(), version_num FROM alembic_version')).one())"
git diff --check
git diff --cached --stat
git status --short --branch --untracked-files=all
```

## Limits and next boundary

- The local supervisor owns grants and fixture trust. An attacker controlling that supervisor, replacing a listener or altering the OS is outside this evidence. There is no host-wide proof of egress isolation. The demo route reviewed here is read-only. No unreviewed endpoint is covered.
- The active run and duplicate protection share one isolated schema. Independent tombstones survive attempt detail expiry, and removal of the ledger ends that protection. Retention is operator-managed. A timed-out blocking DB call can outlive the async shutdown bound. Its lane is quarantined.
- No claim of production readiness, exactly-once delivery, write replay, independent authentication of a remote server or equivalence of synthetic fixture data. No Stage 6 work. Any future write scenarios require a separate sandbox-only traffic driver.
- Only the three Stage 4 commits were pushed. Stage 5 remains in the working tree for review.

## Final checkpoint review

The owner provisionally accepted Stage 5 within the supervised local synthetic scope. Reviewed the five tracked changes and 19 new files before committing. No deployable credentials, private configuration files, raw trace exports, database files or caches were identified. Test-only synthetic values remain in the negative-path tests. Alembic reports a single head e501a170bc01 following c728c4191c0a. No migrations or performance trials were run during checkpoint review.

Recalculation from the archived arm rows reproduced both complete comparison CSVs and the published tables, including all three recurring second-run CPU failures and the final passing decision. The first attempt retains six complete arm rows plus the failed stale assertion. The earlier regression counts came from separate executions. Current collection contains 472 default tests, plus two explicitly selected utility cases and one performance runner. Offline checkpoint verification passed 58 checks with 21 fixture-dependent skips and two existing deprecations. These skips do not count as new passes.

```powershell
$env:SHADOWAPM_TEST_PG=''
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no backend/tests/test_echo.py backend/tests/test_echo_ledger.py backend/tests/test_registry.py
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no --collect-only
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no --collect-only backend/tests/echo_live.py backend/tests/echo_matrix.py
.venv\Scripts\python.exe -B -m alembic heads
.venv\Scripts\python.exe -B -m alembic history -r c728c4191c0a:head
```
