# Stage 4 Batch 1 verification

Owner-approved v1.1, offline only. The [Stage 3 record](../stage-3/completion.md) reports 239 passes and primary revision c728c4191c0a. Fresh checks at ea60b81 found that repository head and repeated the full baseline with 239 passes in 79.87 s. The head command reads migration files. It does not query the primary. No primary migration was requested or executed.

## Reproduction

PowerShell from D:\ShadowAPM. The sandbox redirected LOCALAPPDATA so the first status lookup failed. The normal user profile reported a stopped retained fixture. Start and identity verification succeeded for shadowapm_stage3_test at 127.0.0.1 port 64213. The existing helper verifies role, directory and loopback binding and repeats identity checks on test connections. Tests use temporary synthetic demo state and isolated test schemas.

```powershell
git status --short --branch
git rev-parse --short HEAD
.venv\Scripts\python.exe -B -m alembic heads
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py status
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py start
.venv\Scripts\python.exe -B -c "from backend.tests import stage3_cluster as c
with c.psycopg.connect(dbname=c.NAME, **c.connection_options()) as db:
    c.verify(db)
    print(c.NAME, c.connection_options()['port'])"
```

Full run F, repeated at baseline and after each task. The environment assignments apply to the full run process. The existing evaluation exercises Stage 3 only.

```powershell
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
$env:SHADOWAPM_EVALUATE = '1'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short
```

Focused commands run separately in task order. Each task also runs git diff --check and F.

```powershell
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short backend/tests/test_shield_policy.py
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short backend/tests/test_shield_projection.py
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short backend/tests/test_shield_json.py
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short backend/tests/test_shield_privacy.py
git diff --check
```

## Configuration contract

Use the two default-off settings in .env.example. The raw policy string accepts a JSON list of up to 64 policies within 65536 UTF-8 bytes. Each entry requires api_id, deployment environment, method, exact template, positive integer revision, query and body. The Stage 3 binding supplies the origin and approved query key and maximum. Repeated route selectors conflict across revisions. Health and payment routes stay disabled. Policy compilation confers no authorization.

Each body object maps required field names to single-action rules. GET uses null. Query actions are remove, presence or one. The latter two require an approved profile query key. The offline vocabulary restricts enum retention to reviewed fields and constants. No arbitrary replacement literals are accepted. Example synthetic policy for a test binding with ID 7 follows.

```json
[{"api_id":7,"environment":"test","method":"POST","template":"/bookings","revision":1,"query":"remove","body":{"object":{"email":{"replace":"email"},"phone":{"remove":true},"token":{"remove":true}}}}]
```

## Execution log

Counts below are passes. Successful focused runs have one Starlette TestClient deprecation warning. Successful full runs have that warning plus the existing HTTP 422 deprecation. Each successful run has zero failures and zero skips. Git checks report line-ending notices separately from whitespace errors.

Task 4.2 — Added offline policy compilation, immutable contracts, raw optional settings and example defaults. Broken environment startup and mock forwarding passed. Focused 28 passed, full 267 passed (76.14 s), zero failures or skips, one focused and two full deprecation warnings. git diff --check exited 0 with line-ending notices.

Task 4.3 — Added offline metadata projection. Verified header exclusions, binding checks, path and query rejection and direct candidate inspection. Focused 24 passed, full 291 passed (74.00 s), zero failures or skips, one focused and two full deprecation warnings. git diff --check exited 0 with line-ending notices.

Task 4.4 — Added bounded JSON projection and typed substitutions. Both focused runs passed including the refined post-normalization key boundary. Focused 32 passed, full 323 passed (71.68 s), zero failures or skips, one focused and two full deprecation warnings. git diff --check exited 0 with line-ending notices.

Task 4.5 — Independent candidate and output validation, fault-path tests and direct privacy checks passed. No observed sensitive marker leakage in the tested offline sinks. Focused 27 passed, full 350 passed (71.71 s), zero failures or skips, one focused and two full deprecation warnings. git diff --check exited 0 with line-ending notices.

## Proposed Task 4.6 criteria for owner review

These are proposed investigation and stop thresholds. No SHIELD performance data has been collected. Use five paired trials per condition with matched request mix, machine, concurrency, telemetry and warm-up. Alternate the disabled baseline and the offline consumer workload alongside Stage 3 forwarding. Repeat after integration at 4.9. Use at least 1,000 measured requests per condition, fresh synthetic writes and a 5 ms periodic monotonic loop probe. Record median, p95 and worst lag and synchronous projection and sanitization times separately. Include maximum body size, maximum structural complexity, a 64 KiB encoded boundary fixture and sustained full-queue pressure with one active item. Distinguish artificial size fixtures from reachable valid policy outputs.

Propose architecture review if any paired threshold recurs in three of five trials.

- Loop p95 lag increases by 2 ms or more, or either synchronous phase exceeds 2 ms p95.
- Client median increases by both 10% and 1 ms, or client p95 by both 15% and 2 ms.
- Process CPU increases by 15 percentage points of one core, peak working set grows by 32 MiB above baseline, or working set grows by over 5 MiB across five identical fill and drain cycles after warm-up.

Stop immediately on material forwarding impact even outside these thresholds. A changed deadline outcome, delayed disconnect cleanup beyond the existing bound, duplicate send, incorrect uncertain POST result or altered response is sufficient on its own. Record queue age, depth, drops, throughput, CPU sampling interval, memory after drain and shutdown time. Separate cooperative test pauses from measured synchronous blocking. Owner approval is pending.

## Offline verification matrix through JSON projection

| Criterion | Evidence and scope |
|---|---|
| Default off, explicit activation, nonempty raw policy, safe errors | test_defaults_and_valid_binding, test_bad_json and test_existing_app_with_broken_environment. Fresh processes import the real app, check health, replace registry and transport with synthetic fixtures and forward a GET. Both malformed activation and malformed policy are exercised. |
| Identity, exact binding, revision, duplicate and conflicting selectors, wildcard and exclusion rules | test_invalid_set_disables_all and test_binding_and_boundary. The complete set is rejected on any invalid member. |
| Header declarations, credentials, host, URL, dynamic IDs, trusted templates, query presence and synthetic one | test_candidate_exclusion inspects frozen fields directly. test_bad_path, test_query_rejection and test_undeclared_or_duplicate cover aliases, duplicates, encoded and unknown inputs. Only policy metadata and a generated UUID are retained. |
| Declared removal and replacement | test_declared_removal checks input preservation, excluded subtrees, markers and equal sanitized content. Two different private fixtures produce only the email constant user@example.invalid. |
| Unknown fields, malformed JSON, collisions, type and numeric boundaries | test_undeclared_rejects_whole, test_invalid_json_or_type, test_escaped_and_numeric_limits and test_arrays_enum_and_types cover nested keys, duplicate escapes, case, Unicode, nonfinite values, signed 64-bit integers, boolean and null handling. |
| Size and structure | test_body_multibyte_limit, test_encoded_envelope_limit, test_depth_fields_and_key_bytes and test_nodes_and_array_width. Inclusive and next-unit cases for 65536 bytes, 8 levels, 128 visited nodes, 32 array elements, 32 object fields and 64 UTF-8 key bytes before and after normalization. Impossible schema shapes fail during compilation. |
| Original behavior | F includes existing GET and POST, original bytes, response and correlation, destination and registry checks, cancellation, timeouts, uncertain writes, telemetry, two applications, isolated migration tests and controlled evaluation. No live SHIELD hook is exercised. |

The offline source adapter decodes complete bounded JSON with duplicate detection. Only the schema-directed walk counts visited nodes. Root depth is one. A removed field consumes one node and its descendants are skipped by projection. Compact UTF-8 JSON includes the full envelope. Artificial multibyte fixtures isolate the candidate and output size guards because the restricted value vocabulary limits achievable valid sizes. Memory and timing await future measurements. Enqueue time belongs to the future submission boundary.

## Independent privacy verification matrix

| Criterion | Direct verification |
|---|---|
| Separate candidate and output gate | test_corrupt_candidate, test_output_shape_and_binding, test_output_value and test_corrupt_array_structure reject forged values, unexpected fields, residual markers, malformed containers, duplicate fields, changed revision, invalid metadata and incorrect envelope type. |
| Strict scalar identity and approved query representation | test_get_query_contract distinguishes boolean presence from integer one. test_invalid_activation_and_sensitive_query verifies invalid activation with a valid policy and blocks presence for credential-like keys. |
| Independent byte enforcement | test_independent_size_checks lowers the runtime limit after producing valid objects and verifies both gates reject them. test_encoded_envelope_limit separately exercises exact and excess UTF-8 sizes. |
| Failure isolation | test_injected_failures and test_corrupt_render_has_no_partial_result exercise projection, rendering and contract failures. Only fixed rejection codes escape. |
| Source exclusion and permitted sinks | test_distinct_surfaces checks candidate fields before sanitization and inspects output, representations, logs and captured streams. test_existing_app_with_broken_environment inspects subprocess streams. No sensitive markers observed in tested sinks. Finite fixtures cannot establish perfect anonymization. |

Initial privacy run passed 26 tests. The expanded privacy run passed 27 after tightening activation handling and mandatory query exclusions. The combined offline command passed 111, with 239 deselected, one deprecation warning, zero failures and zero skips. Activation defaults to false. Only explicit true activates a valid policy set. Invalid activation produces a disabled configuration with a fixed diagnostic.

```powershell
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short -k shield
.venv\Scripts\python.exe -B -c "from backend.app.database import SessionLocal
from sqlalchemy import text
with SessionLocal() as session:
    session.execute(text('SET TRANSACTION READ ONLY'))
    print(session.execute(text('SELECT current_database(), version_num FROM alembic_version')).one())"
```

A separate read-only transaction returned shadowapm and c728c4191c0a. The fixture tests use their own verified database. No primary writes, demo source edits, live queue, replay, fault operations or durable payload sink were introduced. Live exporter, telemetry and traffic privacy checks belong to future integration. The gate validates the declared schema and bound policy. It cannot establish upstream receipt or authenticate the origin of a syntactically valid generated UUID.

## Shutdown and handoff

```powershell
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py stop
git diff --check
git diff --cached --stat
git status --short --branch --untracked-files=all
```

The isolated server reported successful shutdown. Batch 1 ends with the offline gates. Scheduled evaluation, queue lifecycle, disconnect testing under SHIELD load and live integration await future authorization.
