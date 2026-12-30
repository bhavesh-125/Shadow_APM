# ShadowAPM — PROJECT_PROGRESS.md

> **Latest state is in the 2026-12-24 update at the end.** Sections 1 and 12 are the earlier baseline, kept as history.

> **Purpose:** This is the single source of truth for the actual, verified development state of ShadowAPM. It records what has happened, not what we hope has happened. Update it after every meaningful task, test, architectural decision or interruption.
>
> **Companion:** `MASTER_PROJECT_DEVELOPMENT_PROMPT.md` defines the product specification, architecture direction, features, engineering standards and beginner-friendly teaching agreement. If the two documents appear to conflict, do not silently choose: identify the conflict and resolve it explicitly. This file owns current progress; the Master Prompt owns the intended product specification.

---

## 1. Project identity

- **Project:** ShadowAPM
- **Full title:** ShadowAPM — AI-Driven Chaos Engineering & Reliability Platform
- **Project type:** Final-year engineering project; engineered with professional, production-oriented discipline for a controlled academic demonstration.
- **Primary development environment:** Windows / PowerShell.
- **Development status:** Fresh build; application implementation has not yet started. Verify actual local files before relying on this statement.
- **Repository status:** The previous GitHub repository was deleted according to the latest project handoff. Do not assume its remote, branch or contents remain available. Create a new repository only after confirming local state, Git identity, desired repository name and visibility.
- **Previous local path to inspect (do not assume it exists):** `D:\BHAVESH\Projects\Shadow APM\shadowapm\shadowapm`
- **Working style:** Beginner-friendly, small verified increments. Do not generate the entire system at once.

## 2. How to use the two project documents

### `MASTER_PROJECT_DEVELOPMENT_PROMPT.md`
Defines:
- What ShadowAPM is intended to do.
- Product features and the eight primary modules.
- Architecture, technology direction and safety constraints.
- Beginner-friendly teaching expectations.
- Coding, testing, security and development workflow.
- Intended roadmap and project handoff rules.

### `PROJECT_PROGRESS.md` (this file)
Records:
- What has actually been completed.
- Exact files created/modified/deleted.
- Commands actually executed.
- Tests/checks actually run and their real output/result.
- Decisions made, reasons and unresolved questions.
- Bugs, blockers and risks.
- Current stage and next exact task.

**Never mark a planned feature as complete.** A generated code snippet is not an implemented feature. A command is not verified until its output has been checked. A test is not passed unless it was actually run.

## 3. Product vision and core workflow

ShadowAPM is an API observability, safe traffic-mirroring, privacy-aware telemetry, isolated replay, chaos-engineering, anomaly-detection and root-cause-analysis platform.

Core workflow:

**Register API → Observe / Mirror → Sanitize → Isolate / Replay → Inject Faults → Collect Telemetry → Detect Anomalies → Diagnose → Alert / Report → Visualize**

### Black-box versus instrumented diagnosis — critical accuracy rule

- **Black-box mode:** With HTTP/API access only, identify observable endpoints, methods, status/latency/error patterns and visible dependency symptoms. A probable component may be suggested as a hypothesis with evidence and uncertainty. Do not claim knowledge of internal function names, source lines or hidden call stacks.
- **Instrumented mode:** In the controlled movie-ticket demo app, OpenTelemetry traces/spans can expose specific operations/functions that have actually been instrumented. Function-level diagnosis is valid only when the trace provides the evidence.
- Clearly distinguish observed facts, inferred hypotheses and unknown information in the UI, RCA and reports.

## 4. Eight primary modules and scope

1. **MIRROR-PROXY:** Safe upstream forwarding, request metadata capture, correlation and controlled mirroring. Original request path must be isolated from analysis failures.
2. **SHIELD-PII:** Redact passwords, tokens, authorization/cookie headers, emails, phone numbers and configured sensitive data before storage, replay, ML, logs, dashboard or LLM processing.
3. **ECHO-BOX:** Replay eligible sanitized requests in an isolated sandbox with allowlists, deduplication and blocked/stubbed external side effects.
4. **CHAOS-FORGE:** Bounded sandbox-only fault injection and experiment lifecycle/control.
5. **PULSE-TSDB:** Store/query telemetry, experiment data, anomaly results, trace/span metadata, RCA findings and audit events.
6. **SENTINEL-ML:** Normal baseline and anomaly detection; initial model is Isolation Forest with reproducible evaluation and comparisons.
7. **ORACLE-RCA:** Evidence-based rule-driven diagnosis, trace correlation and optional Ollama explanation with deterministic fallback.
8. **PANORAMA:** Dashboard and operator experiences, including API registry, monitoring, testing console, trace explorer, alerts, reports and experiment controls.

Supporting services (for example Experiment Controller, authentication/authorization, alert evaluator and report generator) may be introduced where justified. They do not automatically become additional primary modules.

## 5. Required product features checklist

This section records scope, not implementation status. Mark implementation boxes only after the corresponding acceptance criteria have been tested.

- [ ] Dashboard / overview using real backend data.
- [ ] API management / registry: register, edit, enable/disable APIs; base URL/environment; endpoint/method allowlists; connectivity/health; safe credential handling.
- [ ] Live API monitoring: requests, throughput, latency, P50/P95/P99, errors, timeouts, endpoint filtering and correlation links.
- Cut from initial release (2026-12-24): API testing console: method, registered target, path/query, headers/body, response status/body/latency; safe write-operation safeguards.
- [ ] MIRROR-PROXY safe forwarding and asynchronous/bounded mirroring.
- [ ] SHIELD-PII sanitization and privacy tests.
- [ ] ECHO-BOX isolated replay and side-effect blocking/stubbing.
- [ ] CHAOS-FORGE four core fault types and safe experiment lifecycle.
- [ ] PULSE-TSDB persistence, migrations, queries and retention.
- [ ] SENTINEL-ML baseline, Isolation Forest, baseline comparison and reproducible evaluation.
- [ ] OpenTelemetry instrumentation and Trace Explorer.
- [ ] ORACLE-RCA evidence-based rules, endpoint/dependency localization and instrumented operation/function diagnosis.
- [ ] In-dashboard alerts and alert history; optional email/webhook later.
- [ ] Reports: performance, anomaly/incident, experiment and before/after summaries; CSV first, PDF later.
- [ ] Authentication, authorization/roles, secure password storage, protected operations and audit trail.
- [ ] End-to-end demonstration and documentation.

## 6. CHAOS-FORGE fault injection scope

### Four required core fault types

These four are sufficient for the core project and demonstration if they are implemented reliably, safely and with measurable evidence.

1. **Latency:** Add bounded delay to a selected sandbox endpoint or dependency.
2. **HTTP 503:** Inject a controlled service-unavailable response for a selected sandbox endpoint/dependency.
3. **Timeout:** Make a sandbox operation exceed a configured timeout threshold with bounded execution and cleanup.
4. **Downstream dependency failure:** Simulate failure/unavailability of a sandbox dependency, such as seat availability or the simulated payment service.

### Optional fifth extension

- [ ] **Resource exhaustion simulation:** Optional bounded CPU/memory pressure in a dedicated sandbox process/container only. Implement only after the four core fault types and safety controls pass. Never exhaust the host machine or production resources. If implemented, document its relation to the design-level `ResourceFault` concept.

### Mandatory safety acceptance criteria

- [ ] Sandbox-only target allowlist; production target rejected in configuration and runtime.
- [ ] Explicit operator confirmation before experiment start.
- [ ] Bounded intensity, duration, concurrency and request count.
- [ ] Unique experiment ID and recorded configuration/target/time window.
- [ ] Start, stop, cancel and history behavior.
- [ ] Emergency stop and automatic expiry/cleanup.
- [ ] Safe behavior on application restart or controller failure.
- [ ] Audit trail for experiment/control actions.
- [ ] Tests for invalid target, invalid/excessive values, stop, expiry and failure paths.

## 7. Demonstration application

Build a separate movie-ticket-booking sample application using synthetic data only. No real payment gateway or real booking service.

Candidate routes:
- `GET /movies`
- `GET /movies/{movie_id}`
- `GET /shows`
- `GET /shows/{show_id}/seats`
- `POST /bookings`
- `GET /bookings/{booking_id}`
- `POST /payments` (simulated only)
- `GET /health`

Candidate instrumented operations:
- `get_movies()`
- `get_movie_details()`
- `get_shows()`
- `check_seat_availability()`
- `create_booking()`
- `process_payment()` (simulated)
- `validate_booking()`

Required scenarios:
- Normal traffic/baseline.
- Slow movie/show endpoint.
- Booking endpoint 503.
- Simulated payment dependency timeout.
- Seat-availability dependency failure.

Expected demo chain:
**Normal requests → baseline → sandbox fault experiment → telemetry change → anomaly detection → affected endpoint → trace/span localization in instrumented mode → evidence-based RCA → dashboard/alert/report.**

## 8. Provisional technology direction

Validate in Stage 0; do not add all dependencies at once.

- Python 3.11+ / FastAPI.
- httpx for HTTP client/proxy work.
- PostgreSQL; evaluate TimescaleDB only if justified.
- SQLAlchemy 2.x and Alembic.
- OpenTelemetry.
- scikit-learn Isolation Forest initially.
- Python rules for RCA; optional local Ollama.
- React + Vite + TypeScript.
- Recharts or maintained equivalent.
- Docker / Docker Compose.
- pytest and appropriate frontend tests.
- FastAPI OpenAPI/Swagger.
- GitHub Actions after repository setup.
- Free/open-source/local-first options preferred for the academic project.

## 9. Roadmap and exit criteria

| Stage | Work | Exit criteria |
|---|---|---|
| 0 | Architecture, requirements, threat model, safety boundaries (reported approved; do not redo) | `docs/STAGE_0_ARCHITECTURE_AND_SAFETY.md` approved |
| 1 | Backend foundation: 1.1 settings, 1.2 native PostgreSQL on Windows, 1.3 secure DB config, 1.4 SQLAlchemy session, 1.5 models/schemas, 1.6 Alembic, 1.7 API registry, 1.8 registry tests | Each task verified; an API can be registered and retrieved |
| 2 | Independent MovieBookingAPI (`D:\ShadowAPM_Demo_Apps\MovieBookingAPI`) with synthetic data, simulated seat and payment services, OpenTelemetry; separate original and sandbox instances (e.g. ports 9001/9002); reproducible traffic generator | Endpoints and traces work; instances have independent config and state; no real side effects; traffic is repeatable |
| 3 | MIRROR-PROXY: forwarding, target validation and SSRF protection, bounded queue with drop, correlation IDs, metadata-only persistence | Original request works; safe metadata recorded; no raw bodies or sensitive URL data logged or stored |
| 4 | SHIELD-PII: header, URL, query and JSON sanitization; fail closed | Redaction tests pass; only then may sanitized copies be persisted |
| 5 | ECHO-BOX: approved sandbox registration and validation, sanitized replay, result capture, history | Replay reaches only the approved sandbox |
| 6 | CHAOS-FORGE: latency, HTTP 503, timeout, dependency failure; operator confirmation; audit log; bounds; emergency stop; cleanup; no resume after restart | Faults affect only the sandbox path; safety tests pass |
| 7 | PULSE-TSDB: historical queries, experiment links, indexes, retention, aggregation, comparison; anomaly alerts (see open question) | Experiment metrics persist and can be queried |
| 8 | SENTINEL-ML: features, threshold baseline, Isolation Forest, split by experiment run | Precision, recall, F1 and false-positive rate measured on held-out runs |
| 9 | ORACLE-RCA: evidence, rules, trace analysis, confidence; optional Ollama | Reports separate observed facts, inferences and unknowns |
| 10 | PANORAMA: API Registry, Monitoring (shows alerts), Experiments, RCA/Trace Explorer (includes reliability reports) | Four workflows work against real backend data |
| 11 | Authentication, roles, backend authorization, session/token validation | Unauthorized sensitive actions rejected |
| 12 | Integration, security tests, failure isolation, regression, Docker Compose, deployment config | End-to-end checks pass |
| 13 | README, architecture docs, config examples, demo scenarios, evaluation evidence, viva preparation | Runnable, demonstrable project |

Each stage ends with a small end-to-end check and a Git commit at a suitable milestone.

## 10. Mandatory beginner-friendly task workflow

For every development task, the assistant must:
1. Read this progress file and inspect the actual repository/environment.
2. Explain the task goal and why it is the next step.
3. List exact files to create/change and acceptance criteria.
4. Explain what the technology/concept does and why the selected approach is appropriate.
5. Explain important code logic, functions/classes, parameters, return values and file communication.
6. Provide exact Windows PowerShell commands and the directory in which to run them.
7. Run or ask me to run relevant checks and show expected output.
8. Diagnose errors before adding more features.
9. Mark completion only after actual verification.
10. Update this file with exact changes, commands, tests, results, decisions, blockers and next task.
11. Wait for my output/confirmation before proceeding when the next step requires action on my computer.

Do not generate the whole project at once. Do not silently change architecture or add major dependencies. Preserve working code. Ask only for information genuinely needed.

## 11. Context-limit / interruption protocol

At the end of EVERY completed task, update this file with:
- Current stage and task.
- Status: Not started / In progress / Blocked / Verified complete.
- Goal and work completed.
- Exact files created, modified or deleted.
- Exact commands executed and working directory.
- Tests/checks run and their actual results.
- Current Git branch and latest commit, if Git is initialized.
- Decisions and reasons.
- Known bugs, blockers, risks and unverified items.
- Next exact task.
- Exact resume command/instruction, if applicable.

If a conversation is approaching a context or usage limit:
1. Stop starting new implementation work.
2. Update this file with the latest verified state.
3. Provide a concise handoff summary.
4. Do not mark unfinished work complete.
5. Do not rely on chat history as the only record.

At the beginning of a new conversation, read this file completely. Compare it with the actual repository and reproducible test results. If there is a disagreement, trust the actual repository/test evidence and correct this file.

Resume instruction:

> Read `PROJECT_PROGRESS.md` completely. Inspect the current repository and verify the recorded state. Do not repeat completed work or assume unverified work succeeded. Summarize the current stage, blockers and next task, then continue with only the next small verified task. Teach me the relevant concepts and explain why each decision is being made.

## 12. Current verified progress — baseline

**Last updated:** 2026-12-24  
**Current stage:** Stage 1 — Backend foundation (Task 1.1 completed; uncommitted).  
**Current task:** Verify the local environment and decide the clean project location/repository setup.

### Verified planning/documentation status

- [x] Project identity and vision documented.
- [x] Eight primary modules and responsibilities documented.
- [x] Black-box versus instrumented function-localization distinction documented.
- [x] Movie-ticket demonstration scenario selected.
- [x] Four core chaos fault types defined.
- [x] Sandbox safety requirements documented.
- [x] Professional engineering expectations and beginner-friendly workflow documented.
- [x] Product-level features (API management, monitoring, testing console, alerts, reports, accounts/security) included in the specification.
- [x] Previous repository deletion / fresh-build status recorded from the latest handoff; verify local and remote state before acting.

### Not yet verified / not completed

- [ ] Confirm whether the previous local folder exists and inspect its contents safely.
- [ ] Check Python version and availability.
- [ ] Check Node.js and npm versions/availability.
- [ ] Check Git version, user identity and configuration.
- [ ] Check Docker Desktop/Engine and Compose availability.
- [ ] Confirm final clean local project directory.
- [ ] Confirm new GitHub repository name and visibility before creation.
- [ ] Finalize Stage 0 architecture, data flow, threat model and implementation plan.
- [ ] Create the new project directory/repository only after the above decisions.

### Known blockers / cautions

- No current working repository has been confirmed in this baseline.
- Previous local path may or may not exist; inspect before creating, deleting or overwriting anything.
- Previous GitHub repository was reported deleted; do not reuse an old remote without verification.
- No application feature should be marked implemented until code and tests exist and are checked.

### Next action — Stage 0, Task 0.1

Ask me to run environment and path checks in PowerShell. Start with read-only checks; do not create, delete, move or overwrite project files yet. Explain each command and ask me to paste the output. After inspecting the output, decide the next small task.

Suggested first read-only PowerShell commands (run separately or as a block):

```powershell
Write-Host "--- Previous project path ---"
Test-Path "D:\BHAVESH\Projects\Shadow APM\shadowapm\shadowapm"

Write-Host "--- Python ---"
python --version
py --version

Write-Host "--- Node.js and npm ---"
node --version
npm --version

Write-Host "--- Git ---"
git --version
git config --global user.name
git config --global user.email

Write-Host "--- Docker ---"
docker --version
docker compose version
```

If a command is not recognized or returns an error, record the exact output; do not assume the tool is installed. Do not ask me to expose passwords, access tokens or other secrets.

## 13. Task update template

Append a new dated update after each completed task. Keep this baseline intact and do not rewrite history to make progress appear greater than it is.

```text
### Update — YYYY-MM-DD — Stage X / Task Y

- Status: Not started / In progress / Blocked / Verified complete
- Goal:
- Work completed:
- Files created:
- Files modified:
- Files deleted:
- Working directory:
- Commands executed:
- Tests/checks run:
- Actual results/output:
- Git branch/latest commit:
- Decisions and reasons:
- Known bugs/blockers/risks:
- Next exact task:
- Resume command/instruction:
```

---

**Rule:** This file records verified progress, not planned progress. Keep plans in the roadmap and completed work in dated updates. Never fabricate completion, test results, metrics or implementation status.

---

### Update — 2026-12-24 — Stage 1 / Task 1.1

- Status: In progress (uncommitted)
- Goal: Pydantic Settings with `app_name` and `environment` (development, test, production), keeping `/health` and `/about`.
- Previously reported, not re-checked in this update: Stage 0 approved; environment setup verified; on 2026-12-13 `/health` passed (pytest 1 passed, uvicorn served `/health` and `/docs`), commit `eda15e6` pushed to `bhavesh-125/Shadow_APM`, branch `main`. Project folder `D:\ShadowAPM`.
- Work completed in this update: documentation only (roadmap and decisions).
- Files modified: `PROJECT_PROGRESS.md`, `MASTER_PROJECT_DEVELOPMENT_PROMPT.md`
- Tests run on application code: none.
- Latest commit and working-tree state: to be confirmed from `git status`.
- Decisions: see below.
- Next exact task: confirm repository state, then verify settings defaults, environment overrides and invalid-environment rejection.

#### Architectural decisions — 2026-12-24 (these override conflicting text elsewhere in this document)

1. **Stage 3 persists metadata only.** Request/response copies stay in a bounded in-memory queue (full queue: drop). No unsanitized body is logged, written to disk or stored. URL paths and query parameters can be sensitive: store a route template or masked path, and no raw query string or headers. Sanitized copies may be persisted only after SHIELD-PII is operational and verified. Redaction fails closed.
2. **Paths.** Original: Client → MIRROR-PROXY → original API → client. It never passes through CHAOS-FORGE or waits for observation. Experiment: MIRROR-PROXY → SHIELD-PII → ECHO-BOX → CHAOS-FORGE → sandbox API.
3. **CHAOS-FORGE** provides latency, HTTP 503, timeout and dependency failure; explicit operator confirmation; audit logging of creation, approval, start, stop, failure and cleanup; bounded limits; emergency stop; no automatic resumption after restart. Dependency failure uses simulated services in the instrumented demo and is not a black-box capability.
4. **Scope.** Anomaly alerts: Stage 7, shown in Monitoring. Reliability reports: Stage 10, in the RCA/Trace screen. The dedicated API testing console is cut from the initial release; a traffic generator is built in Stage 2.
5. **Sandbox.** MovieBookingAPI runs as two instances (original and sandbox, e.g. 9001 and 9002) with independent configuration and isolated state, synthetic data and simulated services.
6. **ML.** Split labelled data by experiment run, never randomly by request. Evaluate a threshold baseline and Isolation Forest with precision, recall, F1 and false-positive rate. Report only measured results.

**Retained:** SSRF protection from the first proxy/replay implementation; sensitive controls on localhost only until authentication and authorization are tested; RCA separates observed facts, inferences and unknowns. Localhost demo targets need explicit registration and are not a general bypass.

**Open question:** anomaly detection arrives in Stage 8 and the Monitoring screen in Stage 10, so Stage 7 cannot yet raise or display anomaly alerts. Proposed, not yet approved: Stage 7 builds alert storage, Stage 8 generates alerts, Stage 10 displays them.


Stage 1 / Task 1.1: Application Settings

Status: In progress — implementation and tests verified; changes not yet committed.

Goal: Implement centralized application settings using Pydantic Settings, with validated application name and environment configuration.

Work completed:

Installed pydantic-settings==2.16.4 in the project virtual environment.

Created centralized settings using BaseSettings and SettingsConfigDict.

Configured the SHADOWAPM_ environment variable prefix.

Configured .env loading with UTF-8 encoding and ignored extra settings.

Added app_name with default ShadowAPM.

Added validated environment values: development, test, and production.

Updated the FastAPI application title to use the configured application name.

Preserved the existing /health and /about endpoints.

Added automated tests for defaults, environment-variable overrides, and invalid environment rejection.

Files created:

backend/app/config.py

backend/tests/test_config.py

Files modified:

backend/app/main.py

backend/requirements.txt

Files deleted: None.

Working directory: D:\ShadowAPM

Commands executed: Configuration checks, environment override checks, FastAPI application inspection, python -m pytest backend/tests -v, and git diff --check.

Tests/checks run:

Default settings — passed.

Environment-variable override — passed.

Invalid environment rejection — passed.

Existing health endpoint test — passed.

Total: 4 passed.

git diff --check — no whitespace errors.

Actual results/output: 4 passed, 1 warning. The warning is a Starlette deprecation warning concerning the use of httpx with starlette.testclient; it did not cause test failures.

Git branch/latest commit: Branch main; latest commit 6a927c4 (docs: approve architecture and configure pytest), matching origin/main.

Git working-tree state: Four intended uncommitted changes:

Modified backend/app/main.py

Modified backend/requirements.txt

New backend/app/config.py

New backend/tests/test_config.py

Decisions and reasons: Keep application settings centralized. Restrict environment values to the three explicitly supported environments. Do not introduce database settings until the database configuration task.

Known bugs/blockers/risks: Stage 1.1 has not yet been committed. The Starlette/httpx deprecation warning remains non-blocking.

Next exact task: Review the four changed application files, verify the final Git diff, and commit Stage 1.1 after approval.

Resume command/instruction: cd D:\ShadowAPM followed by git status --short.


### Update — 2026-12-27 — Stage 1 / Tasks 1.2–1.8

- Status: Implementation and tests verified; consolidated Git review and commit pending.
- Goal: Complete the backend foundation, including PostgreSQL configuration, SQLAlchemy, database models and schemas, Alembic migrations, API registry, and automated registry tests.

#### Work completed

- Stage 1.1 application settings were committed separately.
- Stage 1.2 native PostgreSQL setup was completed and verified locally.
- Stage 1.3 secure database configuration implemented using environment variables and SecretStr.
- Stage 1.4 SQLAlchemy engine, session handling, and database dependency implemented.
- Stage 1.5 ORM models and Pydantic schemas implemented.
- Stage 1.6 Alembic migrations created and applied.
- Stage 1.7 API registry endpoints implemented.
- Stage 1.8 automated API registry tests implemented.

#### Files created

- `.env.example`
- `alembic.ini`
- `backend/app/database.py`
- `backend/app/models/` — model definitions and package exports.
- `backend/app/routers/` — registry router and package exports.
- `backend/app/schemas/` — request/response schemas and package exports.
- `backend/migrations/` — Alembic environment, templates and migration revisions.
- `backend/tests/conftest.py`
- `backend/tests/test_database.py`
- `backend/tests/test_models.py`
- `backend/tests/test_registry.py`
- `backend/tests/test_schemas.py`

#### Files modified

- `backend/app/config.py`
- `backend/app/main.py`
- `backend/requirements.txt`
- `backend/tests/test_config.py`

#### Database and migration verification

- PostgreSQL 16.13 is installed locally.
- Database: `shadowapm`.
- Application role: `shadowapm_app`.
- Alembic current revision: `b975ddffbd13` (head).
- `python -m alembic check`: No new upgrade operations detected.
- `python -m pip check`: No broken requirements found.

#### Tests and checks

- Full automated test suite: 60 passed, 2 warnings.
- API registry automated tests: 19 passed.
- Schema tests: 26 passed.
- Manual Swagger registry workflow was reported completed, including registration, retrieval, update, enable/disable, duplicate handling and validation.
- `git diff --check`: no whitespace errors; a line-ending warning was observed for `backend/app/config.py`.
- `.env` ignore rule verified with `git check-ignore -v .env`.
- Accidental file `-files --others --exclude-standard` deleted and its absence verified.

#### Git state

- Branch: `main`.
- Latest existing Stage 1.1 commit: `abd77e6` (`feat: add centralized application settings`).
- Stage 1.3–1.8 changes remain uncommitted.
- No files have been staged for the consolidated commit.
- `.env` is ignored and does not appear in the working-tree status.
- Accidental file is no longer present.

#### Decisions and reasons

- Database credentials are loaded from `.env`; secrets are not stored in source control.
- Database engine creation is lazy, avoiding unnecessary connections during imports and tests.
- SQLite in-memory fixtures isolate automated tests from the local PostgreSQL database.
- Database uniqueness constraints provide protection against duplicate API base URLs, including concurrent registration attempts.
- API registry deactivation is preferred over permanent deletion to preserve records and history.
- URL validation in the registry is syntactic validation, not a substitute for the SSRF protections required in Stage 3.
- Keep Stage 1.3–1.8 in one consolidated commit after the complete review and explicit approval.

#### Known issues and limitations

- Two non-blocking test warnings remain: Starlette/httpx TestClient deprecation and the deprecated HTTP 422 constant.
- URL canonicalization currently removes trailing slashes but does not fully normalize equivalent scheme/hostname casing.
- Registry URL validation does not implement the full SSRF protections planned for Stage 3.
- Manual Swagger results were user-reported; their original command output is not retained in this update.
- `.env.example` and all newly created files still require final content review before staging.

#### Next exact task

Complete the final source/configuration review, verify `.env.example` contains placeholders only, inspect the complete untracked-file contents, and rerun final repository checks. Then present the proposed consolidated file list and wait for explicit approval before staging or committing.

#### Resume instruction

Read this update and inspect the actual repository. Do not redo verified Stage 1 work. Finish the consolidated Stage 1 review, but do not stage or commit without explicit approval. After Stage 1 is finalized, begin Stage 2 by creating the independent MovieBookingAPI outside the ShadowAPM repository.

---

### Update — 2026-12-27 — Stage 1 Finalized and Stage 2 Completed

#### Stage 1 — Backend Foundation

- Status: Complete, tested, and committed.
- Branch: `main`.
- Latest commit: `96891dd` (`feat: complete Stage 1 backend foundation`).
- `git status --short`: clean working tree.
- `git diff --check`: passed with no reported errors.
- `.env.example` reviewed: database password is a replacement placeholder, not a real credential.
- Previously verified Stage 1 database, migration, registry, and automated test results remain documented in the earlier Stage 1 update.

The previous Stage 1 update's statement that final review and commit were pending is superseded by this update.

#### Stage 2 — Independent MovieBookingAPI

- Status: Complete and verified.
- Location: `D:\ShadowAPM_Demo_Apps\MovieBookingAPI`.
- The demo application remains outside the main ShadowAPM repository.
- Original instance:
  - Application API: `http://127.0.0.1:9001`
  - Dependency service: `http://127.0.0.1:9101`
- Sandbox instance:
  - Application API: `http://127.0.0.1:9002`
  - Dependency service: `http://127.0.0.1:9102`

#### Verification results

- Automated tests: 17 passed, 1 non-blocking Starlette/httpx deprecation warning.
- `pip check`: no broken requirements.
- All four health endpoints passed.
- Expected API routes were checked on both application instances.
- Movie and show catalog retrieval verified.
- Booking and payment workflow verified on the original instance.
- Seat-state isolation verified: a booked seat in the original instance remained available in the sandbox.
- Traffic generator executed against the sandbox with a count of 100.
- OpenTelemetry JSONL trace output was generated for both application and dependency instances.
- Distributed trace propagation checked: 44 application client spans and 46 dependency server spans, with 44 matching trace IDs.
- Reset script inspected; it checks that the instance is stopped and requires explicit instance-name confirmation before deleting database files.
- All four service processes were stopped and listener checks confirmed that ports 9001, 9101, 9002, and 9102 were no longer listening.
- Database and trace files were preserved.
- No Git repository was initialized inside MovieBookingAPI.

#### Stage 2 decisions and reasons

- Keep MovieBookingAPI independent of the ShadowAPM repository so it behaves as a separately operated application.
- Maintain separate original and sandbox instances, databases, ports, and dependency services to verify isolation.
- Keep generated databases and trace files available for later integration work.
- Do not spend additional time expanding the demo application unless a later integration test identifies a concrete need.

#### Known issues and limitations

- One non-blocking Starlette/httpx TestClient deprecation warning remains.
- The traffic generator's reported response counts include requests generated by the booking/payment workflow.
- The reset script was reviewed but not executed.
- Stage 2 does not implement ShadowAPM's proxy or replay functionality.

#### Current overall status

- Stage 0: Approved.
- Stage 1: Complete and committed (`96891dd`).
- Stage 2: Complete and verified.
- Stage 3: Not started — MIRROR-PROXY.

#### Next exact task

Begin Stage 3 — MIRROR-PROXY.

First define and review the proxy request flow, isolation boundary, target allowlisting and SSRF protections, bounded in-memory mirror queue, metadata-only persistence, and failure behavior. Do not begin implementation until the design and task breakdown are agreed.

#### Resume instruction

Read this latest update first. Do not repeat Stage 1 or Stage 2. Continue with Stage 3 MIRROR-PROXY using small verified tasks, exact PowerShell commands, explanations for technical decisions, and progress-file updates based only on verified results.

### 29 December 2026 — Stage 3 MIRROR-PROXY, Tasks 3.1 and 3.2

**Verified complete for the design and policy scope.** The owner finalized v1.2. Checked all 15 sections and ten roadmap entries and updated approval in docs/STAGE_3_MIRROR_PROXY_DESIGN.md. This supersedes the Stage 2 handoff. Branch main, latest commit 96891dd.

- Updated backend/app/config.py and .env.example with an optional positive registration ID. Leaving SHADOWAPM_PROXY_ORIGINAL_API_ID unset denies every destination. Verify the local ID before enabling it.
- Created backend/app/proxy/__init__.py and backend/app/proxy/policy.py. lookup_registration reads fresh data and returns an immutable Registration or None. RegistryUnavailable distinguishes a database failure. authorize_destination requires an active development row, matching operator ID, development/test runtime and exact approved root at http://127.0.0.1:9001. It returns the fixed origin. Extend the binding to explicit profiles for 3.10.
- Created backend/tests/test_proxy_policy.py and updated PROJECT_PROGRESS.md. Verified denial cases, fresh lookup after disablement and event-loop progress during a blocked lookup. No outbound transport or migration introduced.

**Database design.** SessionLocal uses a cached synchronous PostgreSQL engine with pre-ping and default pooling. Existing get_db yields a request session that FastAPI can hold through response delivery. The proxy instead opens, reads and closes one session inside an AnyIO worker thread. At integration, supply a shared per-process registry limiter and bound admission before scheduling reads. For 3.7 give the single telemetry consumer a separate limiter and dedicated one-connection pool with zero overflow to preserve lookup capacity. Perform session creation, insert, commit or rollback and close in one worker call. Bound pool wait, connect and database statement times independently. Verify delayed-write isolation and shutdown against PostgreSQL at integration. Live database behavior and forwarding remain unverified.

PowerShell verification from D:\ShadowAPM using the virtual environment

```powershell
git branch --show-current
git log -1 --oneline
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m pytest backend/tests/test_proxy_policy.py -q -o faulthandler_timeout=10
.venv\Scripts\python.exe -m pytest -q --tb=line
.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --tb=line
git diff --check
git status --short
```

Initial runs hit Windows access denial for pytest temporary storage and cache. Switched to in-memory SQLite with StaticPool and disabled the cache for verification. Final full suite passed 85 tests with two deprecation warnings (Starlette TestClient/httpx and HTTP 422 constant).

Resume at Task 3.3 in docs/STAGE_3_MIRROR_PROXY_DESIGN.md. Verify typed paths, query keys, methods, framing and header rules including rejection cases before 3.4 forwarding.

### 29 December 2026 — Task 3.3 verified complete

Reviewed AGENTS.md, progress, Stage 0 and approved Stage 3 v1.2. Reproduced 85 baseline passes on main at 96891dd. Earlier Stage 2 handoff predates approval. The current binding accepts exactly the root local original. Its literal comparison is narrower than general structural URL normalization. Stage 3.3 uses the approved bodyless subset and explicit header policy from v1.2.

Created backend/app/proxy/profiles.py (five demonstration templates), backend/app/proxy/validation.py (raw ASCII path and numeric IDs, deny all query keys, GET only, declared and streamed body checks, header and framing policies, response size declaration) and backend/tests/test_proxy_validation.py. Updated PROJECT_PROGRESS.md. The shared matcher rejects conflicting templates. Separate request and response allowlists replace correlation values, strip connection-nominated fields and suppress cookies. No network dispatch in this task.

PowerShell in D:\ShadowAPM

- .venv\Scripts\python.exe -m pytest backend/tests/test_proxy_validation.py backend/tests/test_proxy_policy.py -q -p no:cacheprovider --tb=line — 74 passed including 51 new cases, FastAPI test-only integration and negative cases. One deprecation warning.
- .venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --tb=line — 136 passed, two existing deprecation warnings.
- git diff --check — exit 0, line-ending warnings. git status --short --untracked-files=all reviewed.

Next task 3.4 requires transport verification before enabling forwarding and separate authorization before changing the independent demo generator and server instrumentation. Live forwarding and security checkpoint pending.

### 29 December 2026 — Task 3.4 in progress, blocked pending separate demo approval

Read-only inspection confirmed two required changes outside this repository. scripts/traffic.py has a seed option but lacks the required read-only option. common/tracing.py installs FastAPI instrumentation without a correlation server hook. Per the owner's stopping condition, request separate approval for each before proceeding. No demo, database or trace edits. Only PROJECT_PROGRESS.md changed during this inspection.

Commands from D:\ShadowAPM
- .venv\Scripts\python.exe -c "import httpx,inspect; print(httpx.__version__,inspect.signature(httpx.AsyncHTTPTransport)); print(inspect.getsource(httpx.AsyncHTTPTransport.handle_async_request))"
- rg -n 'cookies.extract_cookies|_send_handling_redirects' .venv/Lib/site-packages/httpx/_client.py
- rg -n 'read-only|read_only|correlation_id|server_request_hook|X-Correlation-ID|FastAPIInstrumentor|--seed' D:\ShadowAPM_Demo_Apps\MovieBookingAPI -g '*.py' -g '!**/.venv/**' | Select-Object -First 20

HTTPX 0.29.0 direct transport delegates to the connection pool below client cookie extraction and redirect handling. Candidate only. No transport behavior verified. Resume 3.4 with offline transport and security tests before enabling outbound requests. Approval needed for the four-pattern read-only generator and canonical correlation UUID server-span hook. Live integration, transport isolation, resource limits, deadlines, log privacy and 3.5 remain pending.

### 29 December 2026 — Task 3.4 verified for the original development profile

User approved both demo modifications. Created backend/app/proxy/forwarder.py, backend/app/routers/proxy.py, backend/tests/test_proxy_forwarding.py, backend/tests/test_proxy_transport.py and backend/tests/test_proxy_live.py. Updated backend/app/main.py and PROJECT_PROGRESS.md. In D:\ShadowAPM_Demo_Apps\MovieBookingAPI updated scripts/traffic.py, common/tracing.py and app/main.py. Only the app opts into the UUID hook. The original mixed workload remains the default. Tests used only --read-only on live services.

Before registering the router, 31 offline tests passed and a real two-origin loopback transport test passed. The sole GET dispatch uses a fixed authorized URL, fresh headers, a shared HTTPX 0.29 transport without a client cookie jar, redirects, retries or environment proxies, eight connections and four registry workers. The 10-second outer deadline covers dispatch through full bounded reads. Phase limits are 2/5/5/1 seconds. Uvicorn proxy access records mask the target. A temporary test registry used real SQLAlchemy sessions in SQLite. The read-only PostgreSQL check timed out in the sandbox and returned zero matching registrations on retry outside it. No PostgreSQL changes. Tests used temporary synthetic original data with the approved original and its seat dependency, preserving existing databases and trace files.

PowerShell in D:\ShadowAPM
- .venv\Scripts\python.exe -c "from backend.app.database import SessionLocal; from sqlalchemy import text; s=SessionLocal(); print(s.execute(text('select id,is_active,environment from registered_apis where base_url=:url'),{'url':'http://127.0.0.1:9001'}).all()); s.close()"
- .venv\Scripts\python.exe -m pytest backend/tests/test_proxy_forwarding.py -q -p no:cacheprovider --tb=line
- .venv\Scripts\python.exe -m pytest backend/tests/test_proxy_transport.py -q -p no:cacheprovider --tb=short
- $env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
- .venv\Scripts\python.exe -m pytest -q -s -p no:cacheprovider --tb=short
- git diff --check

Full suite 169 passed, two existing deprecation warnings. Diff check exited 0 with line-ending warnings. Live run shadowapm-original-27bah2w5 matched five direct and proxied responses, plus 16/16 HTTP 200 per seeded generator run. 42 GET application server spans, 21 with UUIDs. Two isolated HTTP fixture origins verified cookie isolation across destinations. Second registered application onboarding remains 3.10. Deployment registry integration remains untested. Next task 3.5 matches observations to spans and verifies timing, counters and failure semantics.

### 29 December 2026 — Task 3.5 verified complete for the controlled GET profile

Created backend/app/proxy/observation.py. Updated backend/app/proxy/forwarder.py, backend/app/proxy/validation.py, backend/app/routers/proxy.py, backend/tests/test_proxy_forwarding.py, backend/tests/test_proxy_transport.py, backend/tests/test_proxy_live.py and PROJECT_PROGRESS.md. Branch main, HEAD 96891dd. No staged changes.

Attempt starts at authorized dispatch and stops before cleanup. The frozen Observation carries registration ID, internally generated UUID, original source, GET, safe template, monotonic duration in ms, UTC time, optional actual upstream status and bounded failure category. The process stores only the latest event (4 KiB maximum) and aggregate counters. Test-only collection compares a complete run against exported spans. Disconnect cancels the upstream operation and triggers bounded cleanup. HTTP core debug filtering is scoped to dispatch. The development response media allowlist accepts JSON, problem JSON and plain text when declared. Unsupported declared media produce 502.

PowerShell from D:\ShadowAPM (matrix command keys)
- P — .venv\Scripts\python.exe -m pytest backend/tests/test_proxy_validation.py backend/tests/test_proxy_policy.py -q -p no:cacheprovider --tb=line
- F — .venv\Scripts\python.exe -m pytest backend/tests/test_proxy_forwarding.py -q -p no:cacheprovider --tb=line
- T — .venv\Scripts\python.exe -m pytest backend/tests/test_proxy_transport.py -q -p no:cacheprovider --tb=short
- L — $env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
  followed by .venv\Scripts\python.exe -m pytest -q -s -p no:cacheprovider --tb=short
- git diff --check
- git diff --cached --stat
- git status --short --untracked-files=all
- git log -1 --oneline

First 3.5 full run passed 172 tests. Final full run passed 175 with two existing deprecation warnings (Starlette TestClient and HTTP 422 name). F passed 37. git diff --check exited 0 with line-ending warnings. No skips or failures in L. L invokes scripts/traffic.py --read-only --seed 17 --count 16 --rate 20 --base-url for both original and proxy. Evidence directory C:\Users\HP\AppData\Local\Temp\shadowapm-original-qdkiblks. Independent final PowerShell checks

    $evidence = 'C:\Users\HP\AppData\Local\Temp\shadowapm-original-qdkiblks\data\traces'
    $spans = Get-Content -LiteralPath (Join-Path $evidence 'movie-app-original.jsonl') | ConvertFrom-Json
    $spans | Where-Object kind -eq 'SpanKind.SERVER' | Group-Object { $_.attributes.'http.method' } | Select-Object Name,Count
    ($spans | Where-Object { $_.attributes.'shadowapm.correlation_id' } | Select-Object -ExpandProperty attributes | Select-Object -ExpandProperty shadowapm.correlation_id -Unique).Count
    @(Get-NetTCPConnection -State Listen | Where-Object LocalPort -in 9001,9101,9002,9102).Count

Results were 42 GET server spans, 21 distinct correlation IDs and zero listeners.

| Task | Acceptance criterion | Test or evidence | Command executed | Actual result | Verification status |
|---|---|---|---|---|---|
| 3.3 | Typed raw paths, numeric IDs and profile boundaries | test_profile_paths, test_noncanonical_paths, test_independent_template_and_conflicts | P, L | Five allowed patterns, conflicting and malformed routes denied | Passed |
| 3.3 | Queries, method and body restrictions | test_denied_requests, test_fastapi_request_boundary | P, L | Query, wrong method, encoded separator and body rejected | Passed |
| 3.3 | Framing, credentials and headers | test_bad_headers, test_request_allowlist, test_filtered_response, test_unsupported_response | P, L | Ambiguities rejected and allowlists enforced | Passed |
| 3.4 | Exact independent authorization and async registry | test_no_send_on_mismatch, test_zero_dispatch, test_registry_failure_leaves_event_loop_responsive | P, F, L | Zero sends on denial, event loop responsive during delayed lookup | Passed |
| 3.4 | GET fidelity and safe 4xx/5xx | test_original_only, test_supported_response | F, L | Five live byte/status/content-type matches, synthetic 404 and 503 preserved | Passed |
| 3.4 | Lower-level transport, cookies and capacity | test_cookie_isolation_and_connection_bounds, test_admission_limit | T, F, L | Two fixture origins, both orders, sequential and concurrent, no cookie transfer, ninth blocked send returned 503 | Passed |
| 3.4 | No redirects, retries or environment proxy | test_transport_configuration, test_single_attempt, test_response_limits and loopback transport | T, F, L | One send, redirect rejected, invalid environment proxy ignored | Passed |
| 3.4 | Phase limits, total deadline and resource release | test_single_attempt, test_trickle_deadline, test_disconnect_closes_upstream | F, L | Simulated phase errors classified, trickle hit outer deadline, stream closed | Passed |
| 3.4 | Size, encoding and media | test_response_limits, test_unsupported_response, test_bad_headers | P, F, L | 5 MiB accepted, excess denied, unsupported media rejected | Passed |
| 3.4 | Read-only generator and prefix | test_original_only | L | 100-item deterministic plan, four patterns, 16 successes per live run, GET only | Passed |
| 3.4 | UUID replacement, upstream and server hook | test_supported_response, test_original_only | F, L | Caller value replaced, invalid/duplicate UUIDs ignored, 21 server UUIDs | Passed |
| 3.5 | Exact trace linkage | test_original_only | L | All 21 UUIDs matched, seat lookup client and dependency server shared application trace ID | Passed |
| 3.5 | Timing, safe event contract and limits | test_timing_and_privacy, test_observation_limit | F, L | Controlled 125 ms interval, UTC timestamp, template only, oversized event skipped | Passed |
| 3.5 | Outcome and counter semantics | test_single_attempt, test_trickle_deadline, test_zero_dispatch, test_original_only | F, L | Absent status before headers, known 200 retained on timeout, 21 received/forwarded/observed | Passed |
| 3.5 | Privacy and independent failure handling | test_sensitive_inputs, test_observation_failure_preserves_response | F, L | Synthetic markers filtered in tested log paths, build failure preserved response | Passed |
| Integration | Configured PostgreSQL registration for original | Read-only query in 3.4 | See 3.4 | No matching row, live tests used SQLite registry | Not tested |
| Later | Independent registered second application, queue persistence and migration | Outside authorized tasks | None | Deferred to 3.10, 3.7 and 3.6 | Not tested |

No live timeout fault injection, production performance evaluation or persistence claims. Stop for owner review. Next only after approval is Task 3.6 review of live historical rows, ORM, schemas, tests, indexes, relationships and migration compatibility. Task 3.7 depends on those decisions.

### Batch 2 — Task 3.6 preflight, blocked pending provisioning approval

Owner accepted the controlled GET profile. Created docs/evidence/stage-3/verification.md with exact regression and read-only diagnostic commands, the prior correlation evidence, results and proposed schema. Updated PROJECT_PROGRESS.md. On main at 96891dd, git diff --check passed with line-ending warnings. git diff --cached --stat was empty. MovieBookingAPI has no Git repository. Its 17 tests passed with one warning and eight data files matched by SHA-256. Linked PostgreSQL 16.13 is at b975ddffbd13 with zero telemetry rows. The active movie entry uses localhost instead of the required IP literal and the ID binding is unset. The linked role cannot provision databases. Next request approval for an isolated PostgreSQL 16 cluster and synthetic test database, then verify 3.6 before starting 3.7. No application or database changes in this preflight.

### Task 3.6 — Verified on isolated PostgreSQL after owner approval

On main at 96891dd. Created backend/tests/stage3_cluster.py, backend/tests/test_telemetry_postgres.py and backend/migrations/versions/a2c4f68db731_extend_telemetry.py. Updated backend/app/models/telemetry_metric.py, backend/app/schemas/telemetry_metric.py, backend/app/proxy/observation.py, backend/migrations/env.py, backend/tests/conftest.py, backend/tests/test_proxy_live.py and PROJECT_PROGRESS.md. Owner accepted the demo activation change.

Extended telemetry_metrics with nullable API FK, UUID, original source, bounded failure and selected client status. Legacy fields stay intact. Added outcome check and API/time and correlation indexes. Upgrade b975ddffbd13 to a2c4f68db731 preserves legacy rows. Downgrade locks the table and refuses correlated data. Verified two historical fixtures, round trip, valid outcomes and failed lossy rollback. Live proxy used a PostgreSQL synthetic registration with an explicit binding and matched 21 UUIDs. Test connections verify database, role, directory, loopback address and port. Each run uses fresh schemas and injects the verified connection into Alembic. No migration on the linked database.

PowerShell from D:\ShadowAPM
```powershell
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py provision
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py status
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short backend/tests/test_telemetry_postgres.py
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short
git diff --check
```
Isolated shadowapm_stage3_test on 127.0.0.1 port 64213. Focused 12 passed, full 187 passed, two existing warnings, diff check exit 0 with line-ending warnings. Next Task 3.7 bounded worker and persistence. Keep isolated cluster for testing and stop after verification.

### Task 3.7 — Verified complete for the isolated PostgreSQL development profile

Branch main, HEAD 96891dd. Created backend/app/proxy/persistence.py and backend/tests/test_observation_worker.py. Updated .env.example, backend/app/config.py, backend/app/proxy/observation.py, backend/app/routers/proxy.py, backend/app/schemas/telemetry_metric.py, backend/tests/conftest.py, backend/tests/test_proxy_forwarding.py, backend/tests/test_proxy_live.py, backend/tests/test_telemetry_postgres.py, docs/evidence/stage-3/verification.md and PROJECT_PROGRESS.md.

Bounded queue, drop-new insertion, one consumer and dedicated one-thread PostgreSQL pool. Fresh sessions per event, safe templates only, no automatic retry. Separate counters for commit uncertainty and shutdown losses. Five-second drain. Default capacity 100. Persistence requires explicit activation because the linked database awaits separate migration approval.

See docs/evidence/stage-3/verification.md for the exact PowerShell commands in D:\ShadowAPM, full matrix and cluster procedure. L passed 1, W passed 6, F passed 194, expanded C passed 20 and final F passed 196 with two known warnings. Normal live run matched all 21 PostgreSQL rows to observations and traces. Blocked writer run completed 21 proxied GETs before release and retained the first three with capacity two plus one in flight. Default saturation retained 101 of 102. Forced refusal and recovery, transaction rollback, unknown acknowledgement, drain timeout and worker exit tests passed. git diff --check passed with line-ending warnings, no staged diff.

Verified isolated loopback-only PostgreSQL with SCRAM and no other sessions, stopped the instance and confirmed all five ports closed, data retained. No changes to existing linked PostgreSQL or MovieBookingAPI in this implementation. Queue and counters are volatile. Test schemas remain on disk. Stop for owner review. Task 3.8 and any linked migration require further authorization.

### Stage 3.8 — Verified complete

Activated primary shadowapm at 127.0.0.1:5432, authorized URL correction for ID 1 and local .env binding and persistence. Two private full archives restored and checked on isolated cluster before respective Alembic upgrades b975ddffbd13 → a2c4f68db731 → c728c4191c0a. New revision expands GET-only constraint. Primary GET row matched server span. See docs/evidence/stage-3/completion.md for recovery details, commands and results. Changed proxy profiles, validation, router, observation, telemetry schema/model, migration and related tests. Strict JSON-object POST, no retries, unknown write outcomes reported. 64 focused and 210 full tests passed, git diff --check clean apart from line-ending notices. Synthetic booking and payment succeeded and a committed delayed booking produced 504 once. Next Task 3.9 security and isolation. No demo source changes.

### Task 3.9 — Security and failure isolation verified

In D:\ShadowAPM with SHADOWAPM_TEST_PG=stage3 and SHADOWAPM_TEST_DEMO=D:\ShadowAPM_Demo_Apps\MovieBookingAPI, ran .venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short (228 passed, two existing warnings, 49.54 seconds) and git diff --check (exit 0 with line-ending warnings). Updated backend/app/proxy/validation.py and tests test_proxy_validation.py, test_proxy_forwarding.py and test_observation_worker.py. Verified split body at and over 1 MiB, header casing and framing, invalid numbers, POST denial and redirect, isolated registry refusal with zero dispatch and subsequent recovery. Repeated destination, cookie isolation, timeout, cancellation, pool, metadata, saturation, failure and shutdown tests. Next 3.10 independent profile and evaluation.

### Task 3.10 and Stage 3 — Verified complete for controlled development

On main at 96891dd. Created backend/tests/fixtures/catalog.py, backend/tests/test_proxy_profiles.py, backend/tests/test_stage3_evaluation.py and docs/evidence/stage-3/completion.md in this completion batch. Updated backend/app/config.py, backend/app/proxy/policy.py, backend/app/proxy/validation.py, backend/app/routers/proxy.py, validation and worker tests, and PROJECT_PROGRESS.md. Additional loopback-only GET bindings use distinct approved ports 9200–9299, registered base paths, typed templates and an optional bounded numeric query. The two-application integration test registered both services in isolated PostgreSQL. Six concurrent/interleaved requests matched distinct UUIDs and correct application templates. No second binding in primary.

From D:\ShadowAPM the dedicated profile tests passed 10, the separate evaluation passed, and final complete suite passed 239 with two existing deprecation warnings, no failures or skips.
```powershell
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

See docs/evidence/stage-3/completion.md for the acceptance matrix, commands, onboarding, recovery, measurement methodology and full trial results. Dedicated evaluation 720 successful measured GETs. Median of trial medians 5.529 ms direct, 10.203 ms forward only, 12.931 ms with persistence (133.9% above direct). Normal saved 144/144. Delayed and saturated eight-slot trials dropped 45 and 117 respectively. Development results only.

Final audit confirmed primary c728c4191c0a, two registrations and one linked GET observation. Both backup hashes verified. Fixture server stopped with data retained. Of the checked ports only 5432 remained listening. Git diff check clean with line-ending notices. Credential-pattern scan matched the example placeholder. No staged changes, commits or pushes. Owner review is next. Stage 4 SHIELD-PII has not started.

### Stage 3 local commit review

The owner approved seven local commits. Architecture 659e5e3, GET forwarding 0e05245, schema dff132a, persistence f7e25a8, JSON POST e3e9a79 and application profiles and evaluation d49f400 are on main. The seventh commit collects the Stage 3 progress and evidence. The combined implementation matches the verified working files. Push and Stage 4 remain outside this approval.

### Stage 3 GitHub synchronization

The owner subsequently approved the two remaining documentation commits and GitHub synchronization. Committed the historical Stage 2 handoff in b636899 and the repository guidelines in 88dc265. After git fetch origin, main was 11 commits ahead and zero behind. Reviewed all 95 outgoing file versions across 61 paths. The credential scan found placeholders and synthetic test cases. The outgoing history included the Stage 3 design, implementation, migrations, tests and sanitized evidence. The full diff reported five pre-existing Stage 1 whitespace findings.

From D:\ShadowAPM, git push origin main fast-forwarded https://github.com/bhavesh-125/Shadow_APM from 6a927c4 to 88dc265. Verified git rev-parse HEAD origin/main returned 88dc265dc8a9732b7ec93d39100a509ef6ae62a5 twice and git status --short --branch showed a clean working tree. Stage 3 is complete for controlled development. Await separate owner authorization before starting Stage 4 SHIELD-PII.
