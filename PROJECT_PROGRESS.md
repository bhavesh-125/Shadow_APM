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
