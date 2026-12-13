# ShadowAPM — Stage 0: Architecture and Safety Plan

**Project:** ShadowAPM — AI-Driven Chaos Engineering & Reliability Platform
**Stage:** Stage 0 — Foundation
**Date:** 13 December 2026
**Status:** Revised draft — approval pending

---

## 1. Project Overview

ShadowAPM is an API observability, safe traffic-mirroring, privacy-aware telemetry, isolated replay, chaos-engineering, anomaly-detection and root-cause-analysis platform.

It helps developers understand:

- Which API endpoint is experiencing a problem?
- When did the problem occur?
- Is the problem related to latency, errors or dependency failures?
- Which instrumented operation may be responsible?
- What evidence supports the diagnosis?
- How does the application behave under controlled fault conditions?

ShadowAPM must distinguish between directly observed facts, inferred hypotheses and unknown information.

## 2. Main System Modules

### 2.1 MIRROR-PROXY — API Observation

- Forwards original client requests to registered target APIs without modifying their authentication credentials, payloads or other application data.
- Captures permitted request and response metadata.
- Creates a separate copy for asynchronous observation.
- Sends the copy to a bounded processing queue.
- Never waits for telemetry processing before returning the real API response.
- Forwards requests only to registered and approved target hosts to prevent server-side request forgery (SSRF).

### 2.2 SHIELD-PII — Data Protection

- Detects configured sensitive fields in copied traffic.
- Masks or removes personally identifiable information.
- Sanitizes data before it reaches telemetry storage or replay.
- Applies configurable redaction rules.
- Discards the entire copied record if redaction fails.
- Never changes the original request or response forwarded through MIRROR-PROXY.

### 2.3 ECHO-BOX — Isolated Testing Environment

- Replays sanitized requests in an isolated sandbox.
- Maintains separation between production traffic and experiments.
- Uses registered sandbox targets and allowlists.
- Prevents real-world side effects during replay.
- Uses stubs or sandbox-only data for booking and payment operations.
- Maintains experiment-specific request and telemetry records.

### 2.4 CHAOS-FORGE — Fault Injection

Planned fault types:

- Artificial latency.
- HTTP error responses.
- Request timeout.
- Simulated dependency failure.

Safety requirements:

- Faults run only against explicitly configured sandbox targets.
- Every experiment requires explicit user confirmation.
- Experiments have bounded duration, intensity, concurrency and request volume.
- Users can stop or cancel experiments.
- Experiments expire automatically.
- Every experiment has an audit record.
- No experiment automatically resumes after an application or system restart.
- Production traffic must never be intentionally disrupted.

### 2.5 PULSE-TSDB — Telemetry Storage

Collects and stores:

- Request count.
- Response time.
- HTTP status codes.
- Error rate.
- Timeout count.
- Experiment information.
- Anomaly scores.
- Diagnostic records.

Initial storage decision: PostgreSQL.

TimescaleDB may be introduced later if actual telemetry volume justifies it.

### 2.6 SENTINEL-ML — Anomaly Detection

- Uses Isolation Forest as the initial machine-learning algorithm.
- Learns normal API behaviour from baseline telemetry.
- Identifies unusual latency, error and traffic patterns.
- Produces anomaly scores and detection results.
- Supports comparison between normal and fault-injected behaviour.

An anomaly score is an indication of unusual behaviour, not proof of the underlying cause.

### 2.7 ORACLE-RCA — Root Cause Analysis

- Analyses telemetry, anomaly results, experiment information and available traces.
- Uses deterministic diagnostic rules initially.
- May use a local Ollama model for explanations.
- Identifies suspicious endpoints and possible dependencies.
- Provides evidence, possible causes and recommended investigation steps.

RCA output must distinguish:

1. Observed evidence.
2. Inferred possible causes.
3. Unknown information requiring further investigation.

### 2.8 PANORAMA — Dashboard

Planned features:

- User login and role-based access.
- API registration and configuration.
- API health overview.
- Live monitoring and performance charts.
- Error-rate monitoring.
- Trace explorer.
- Anomaly notifications.
- API testing console.
- Chaos experiment controls and history.
- Root cause analysis reports.
- Report exports.
- System status and audit information.

## 3. High-Level Architecture

### 3.1 Request and Observation Flow

The original request path and the observation path must remain separate.

```text
                 CLIENT
                   |
                   | Original request
                   v
              MIRROR-PROXY
                   |
                   | Original request, unchanged
                   v
                TARGET API
                   |
                   | Original response
                   v
              MIRROR-PROXY
                   |
                   | Original response
                   v
                 CLIENT


       MIRROR-PROXY creates a separate copy
                   |
                   v
          BOUNDED OBSERVATION QUEUE
                   |
                   | Queue full? Drop the copy.
                   | Never delay the real response.
                   v
               SHIELD-PII
                   |
                   | Redaction failure? Discard copy.
                   |
                   v
             SANITIZED COPY
                   |
             +-----+------+
             |            |
             v            v
          PULSE-TSDB   ECHO-BOX
          Telemetry    Controlled replay
             |            |
             |            v
             |        SANDBOX API
             |
             v
        SENTINEL-ML
             |
             v
          ORACLE-RCA
             |
             v
          PANORAMA


       CHAOS-FORGE
             |
             v
         SANDBOX API ONLY
```

### 3.2 Critical Request Isolation Rules

1. The original request is forwarded directly to the registered target API.
2. The original request is never passed through SHIELD-PII.
3. MIRROR-PROXY creates a separate observation copy.
4. The copy enters a bounded, non-blocking queue.
5. If the queue is full, the copy is dropped and a safe drop metric is recorded.
6. The real API response must never wait for queue processing, redaction, telemetry storage or replay.
7. SHIELD-PII sanitizes the copy before storage or replay.
8. If redaction fails, the copy is discarded and must not reach PULSE-TSDB or ECHO-BOX.
9. Sandbox responses, metrics and traces are sanitized by SHIELD-PII and stored in PULSE-TSDB, tagged with the experiment ID.
10. Unsanitized copies in the queue stay in memory only and are never logged or written to disk.

**Primary design objective:** Fail open for the original API request path while failing closed for copied telemetry and replay data.

## 4. End-to-End Workflow

1. Developer logs in to PANORAMA.
2. Developer registers an API and its approved target host.
3. MIRROR-PROXY validates the registered target.
4. Client sends a request through MIRROR-PROXY.
5. MIRROR-PROXY forwards the original request unchanged to the target API.
6. MIRROR-PROXY independently creates a copy for observation.
7. The copy enters a bounded queue without blocking the original request.
8. SHIELD-PII sanitizes the copy.
9. Unsafe or unsuccessfully redacted copies are discarded.
10. PULSE-TSDB stores permitted telemetry.
11. ECHO-BOX may replay sanitized requests against an isolated sandbox.
12. CHAOS-FORGE may inject an approved fault into the sandbox.
13. SENTINEL-ML analyses collected telemetry.
14. ORACLE-RCA evaluates anomalies and available evidence.
15. PANORAMA displays monitoring results, traces, diagnostics, experiments and reports.

## 5. Movie-Ticket Booking Demo Application

A synthetic movie-ticket booking application will demonstrate monitoring and diagnostic capabilities.

### Planned API endpoints

| Method | Endpoint                 | Purpose                     |
| ------ | ------------------------ | --------------------------- |
| GET    | `/movies`                | List movies                 |
| GET    | `/movies/{movie_id}`     | Get movie details           |
| GET    | `/shows`                 | List available shows        |
| GET    | `/shows/{show_id}/seats` | Check seat availability     |
| POST   | `/bookings`              | Create a simulated booking  |
| GET    | `/bookings/{booking_id}` | Retrieve booking details    |
| POST   | `/payments`              | Simulate payment processing |
| GET    | `/health`                | Check application health    |

No real payments or real customer bookings will be processed.

### Instrumented operations

The demo application may include:

- `get_movies()`
- `check_seat_availability()`
- `create_booking()`
- `process_payment()`
- `validate_booking()`

OpenTelemetry instrumentation will connect API requests to these operations where possible.

Booking and payment operations must use synthetic data and simulated processing.

## 6. Black-Box Monitoring vs. Instrumented Tracing

### 6.1 Black-Box API Monitoring

Without source-code access or internal instrumentation, ShadowAPM can observe:

- API endpoint and HTTP method.
- Response status.
- Request duration.
- Timeout and connection errors.
- Traffic patterns.
- Observable dependency failures.

It cannot reliably identify hidden function names, exact source-code lines or internal call stacks from API behaviour alone.

### 6.2 Instrumented Application Monitoring

When the application includes OpenTelemetry instrumentation, ShadowAPM can potentially identify:

- Instrumented operations.
- Distributed trace spans.
- Operation duration.
- Parent-child span relationships.
- Instrumented dependency calls.
- Errors recorded in spans.

Exact source-code locations require suitable additional instrumentation and source mapping.

The dashboard must never present an inferred function as a confirmed root cause.

## 7. Technology Stack

| Component               | Planned Technology            |
| ----------------------- | ----------------------------- |
| Backend                 | Python, FastAPI               |
| API communication       | HTTPX                         |
| Database                | PostgreSQL                    |
| ORM                     | SQLAlchemy 2                  |
| Database migrations     | Alembic                       |
| Monitoring              | OpenTelemetry                 |
| Anomaly detection       | Scikit-learn Isolation Forest |
| RCA                     | Python diagnostic rules       |
| Optional AI explanation | Local Ollama                  |
| Frontend                | React, Vite, TypeScript       |
| Charts                  | Recharts                      |
| Testing                 | Pytest                        |
| Containerization        | Docker Compose                |
| Version control         | Git and GitHub                |

The stack is provisional. Package compatibility and actual requirements will be checked during implementation.

## 8. Safety, Security and Reliability Plan

### 8.1 Original Request Protection

- Forward the original request and response without PII redaction or application-payload modification.
- Keep observation processing separate from the original request path.
- Use a bounded queue for copied traffic.
- Drop copied records when the queue is full.
- Never wait for copied traffic processing before returning the real response.
- Record safe counters for dropped copies without recording sensitive content.

### 8.2 Redaction Failure Protection

- SHIELD-PII must sanitize copies before storage or replay.
- If redaction fails, discard the complete copy.
- Never send an unsuccessfully redacted copy to PULSE-TSDB or ECHO-BOX.
- Record a safe redaction-failure metric without exposing the original sensitive data.

### 8.3 SSRF and Target Protection

- MIRROR-PROXY forwards only to registered and approved hosts.
- Reject unregistered destinations.
- Validate destination scheme, host and port against the configured registration.
- Prevent requests from being redirected to unapproved destinations.
- Apply appropriate network and IP-range restrictions to prevent access to internal or metadata services.
- Keep sandbox and production target configurations separate.

### 8.4 Chaos Experiment Protection

Every experiment must define:

- Target sandbox API.
- Fault type.
- Fault intensity.
- Maximum duration.
- Maximum affected requests or concurrency.
- Experiment ID.

Additional controls:

- Require explicit user confirmation.
- Provide stop and cancel functionality.
- Automatically expire experiments.
- Restore normal sandbox behaviour after completion.
- Record experiment start, stop and completion status.
- Provide an emergency stop mechanism.
- Do not automatically resume experiments after restart.
- Require a new explicit confirmation to start another experiment.

### 8.5 Replay and Side-Effect Protection

- Replay only sanitized request copies.
- Keep replay targets restricted to approved sandbox hosts.
- Use stubs or sandbox-only data for booking and payment operations.
- Never initiate real payments, send real payment credentials or create real customer bookings through replay.
- Prevent replay from reaching production services.

### 8.6 Authentication and Authorization

- Dashboard access requires login.
- Chaos experiment controls require authenticated users with appropriate roles.
- Role-based access control must distinguish ordinary viewers from users permitted to register APIs, manage experiments and administer the platform.
- Sensitive actions must be recorded in an audit trail.
- Backend APIs must enforce authorization independently of frontend controls.

### 8.7 Data and Secret Protection

- Mask sensitive information before storage.
- Avoid storing unnecessary request bodies.
- Never store real payment credentials.
- Keep secrets outside source code.
- Use environment variables for sensitive configuration.
- Exclude `.env`, virtual environments and database files from Git.

### 8.8 Reliability and Failure Isolation

- Use bounded timeouts.
- Do not allow telemetry processing failures to interrupt the original API response.
- Drop copied traffic when the observation queue is full.
- Discard copies when sanitization fails.
- Handle API connection failures safely.
- Avoid uncontrolled request replay.
- Log safe operational errors.
- Ensure experiment cleanup is performed even after failures.
- Ensure experiments remain stopped after an application restart.

## 9. Known Limitations

- Black-box monitoring cannot reveal hidden source-code functions.
- RCA initially provides evidence-based hypotheses, not guaranteed diagnoses.
- Isolation Forest depends on suitable baseline data.
- Synthetic demo results may not represent production workloads.
- AI-generated explanations may be incorrect and must be checked against evidence.
- Full distributed tracing requires application instrumentation.
- Bounded observation queues may drop telemetry during high load; this is preferable to delaying real API responses.
- Source-code line-level diagnosis requires additional instrumentation and source mapping.

## 10. Development Roadmap — Master Prompt Alignment

The following roadmap follows the authoritative Master Project Development Prompt. Stages must be completed incrementally and verified before moving forward.

| Stage | Work                                                                                                           | Exit Criteria                                                                                          |
| ----- | -------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------ |
| 0     | Foundation: environment audit, inspect old paths, requirements, architecture, threat model and repository plan | Verified environment, approved architecture and clean project baseline                                 |
| 1     | Repository/backend foundation: structure, configuration, logging, health/readiness, tests and CI               | Application starts; health checks, foundational tests and CI pass                                      |
| 2     | Movie-ticket demo API, safe synthetic data and database                                                        | API tests pass; seed data and simulated operations work                                                |
| 3     | OpenTelemetry instrumentation                                                                                  | Correlated traces and spans visible for instrumented operations                                        |
| 4     | MIRROR-PROXY                                                                                                   | Safe forwarding, metadata capture and failure isolation verified                                       |
| 5     | SHIELD-PII                                                                                                     | Redaction tests pass; sensitive data absent from persisted telemetry and downstream data               |
| 6     | ECHO-BOX                                                                                                       | Replay isolated; allowlists and side-effect stubs/blocking verified                                    |
| 7     | CHAOS-FORGE                                                                                                    | Four core fault types work only in sandbox; lifecycle, stop, expiry and safety tests pass              |
| 8     | PULSE-TSDB                                                                                                     | Migrations, telemetry persistence, queries, indexes and retention verified                             |
| 9     | SENTINEL-ML                                                                                                    | Reproducible baseline and model; evaluation metrics and comparisons recorded                           |
| 10    | ORACLE-RCA                                                                                                     | Evidence-based endpoint/dependency and instrumented trace/span diagnosis verified                      |
| 11    | PANORAMA core                                                                                                  | Dashboard, API registry, monitoring and trace explorer connected to real backend data                  |
| 12    | Product workflows                                                                                              | API testing console, experiment controls/history, alerts and report exports verified                   |
| 13    | Security, integration and hardening                                                                            | Authentication/roles, audit, end-to-end tests, negative tests and reliability checks pass              |
| 14    | Release/demo/documentation                                                                                     | Reproducible local deployment, demonstration, user guide, architecture docs and viva preparation ready |

Optional resource-exhaustion simulation is not required for the core Stage 7 release.

## 11. Stage 0 Completion Criteria

Stage 0 will be considered complete when:

- [ ] Environment and installed tools have been checked.
- [ ] Previous project paths have been inspected.
- [ ] Project requirements and scope have been finalized.
- [ ] All eight modules have defined responsibilities.
- [ ] Correct original-request and observation-copy architecture is documented.
- [ ] End-to-end workflow is documented.
- [ ] Demo API scope is defined.
- [ ] Black-box and instrumented tracing limitations are documented.
- [ ] Threat model and safety requirements are documented.
- [ ] SSRF, authentication, authorization and replay protections are specified.
- [ ] The Master Prompt's Stage 0–14 roadmap is aligned.
- [ ] Architecture is reviewed and approved before proceeding.

**Current status:** Revised architecture drafted. Verification and approval pending.
