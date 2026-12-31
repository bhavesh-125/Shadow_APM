# Stage 4 — SHIELD-PII design and task breakdown

**Owner-approved v1.1 · Stage 4.1 · Baseline ea60b81**

The owner accepted integration and live privacy within the controlled synthetic scope and authorized completion through Task 4.9. See the [current acceptance record](evidence/stage-4/completion.md), [integration evidence](evidence/stage-4/task-4.7.md) and [integrated verification](evidence/stage-4/task-4.9-closure.md). The original design below is the baseline. Implementation details and actual commands are recorded separately.

## 1. Decision and scope

Build a privacy boundary for a separate, short-lived representation of an authorized request. The client must receive the same supported response, error and correlation UUID it would receive with capture disabled. A copy may be lost. Uncertainty about its safety must cause the entire copy to be discarded.

For the first release, use explicit field selection, typed synthetic substitutions and a second validation pass. Enable capture only in controlled development or test profiles after privacy tests. Keep sanitized results in memory just long enough to validate and count them. Treat durable storage as a separate decision requiring a purpose, retention period, access control and deletion policy. Stage 5 owns sandbox authorization and replay. A successful sanitization grants no permission to send a request.

This proposal covers request headers, paths, query parameters and bounded JSON objects. Response bodies, streaming, files, multipart, arbitrary text, trace ingestion, public endpoints and real customer traffic remain outside the release. Use synthetic fixtures exclusively. Keep the primary database, telemetry schema, Alembic head and MovieBookingAPI source unchanged.

## 2. Architecture review

| Reviewed source | Current behavior and consequence |
|---|---|
| [Stage 0 §§2.2, 3.2, 8.2 and 8.7](STAGE_0_ARCHITECTURE_AND_SAFETY.md) | Only the copy enters redaction. Failure discards it and produces a safe metric. The original never waits for analysis. |
| [Stage 3 v1.2 §§3–9](STAGE_3_MIRROR_PROXY_DESIGN.md) | The local forwarding attempt must begin and the candidate must be complete before submission. Use separate permissions, up to 50 copies and a provisional 64 KiB request copy limit. Stage 4 adds safe outcomes. |
| [Progress and roadmap](../PROJECT_PROGRESS.md) | The current numbering assigns SHIELD-PII to Stage 4. The older Stage 0 table numbers it differently. Stage 3 uses Alembic revision c728c4191c0a. |
| [Validation](../backend/app/proxy/validation.py) | Checks raw paths, approved numeric parameters and query bounds, rejects credential headers, and validates complete JSON object bytes up to 1 MiB. The local decoded object is discarded. ValidatedRequest still holds raw bytes, actual path, query and outgoing headers. Never enqueue it or stringify it. |
| [Router](../backend/app/routers/proxy.py), [policy](../backend/app/proxy/policy.py) | Validation precedes registry and exact destination checks. The router builds the approved upstream URL, creates an Attempt and races dispatch against disconnect. Capture permission needs a separate check following authorization. |
| [Forwarder](../backend/app/proxy/forwarder.py), [observations](../backend/app/proxy/observation.py) | Attempt.start runs immediately before the transport call. Attempt.finish records the upstream result. Attempt.start marks the beginning of a local forwarding attempt only. It does not establish upstream receipt or write completion. Waiting for finish would couple capture to upstream latency. |
| [Writer](../backend/app/proxy/persistence.py) | The 100-slot telemetry queue and dedicated database thread store metadata. Observations.latest retains one event. Neither may hold request copies. Preserve telemetry on copy failure. |
| [Stage 3 evidence](evidence/stage-3/completion.md) | The prior controlled run recorded median trial latencies of 5.529 ms direct and 12.931 ms with telemetry. CPU and scheduling overhead matter even when queue insertion never waits. Remeasure with capture on and off. |

Existing log filters and marker tests are useful starting coverage. They do not establish that all middleware, upstream applications, client logs or external exporters sanitize sensitive inputs. ShadowAPM controls its own outputs. The original application still receives authorized original data.

## 3. Proposed flow

```mermaid
flowchart TD
    A[Validate complete request] --> B[Authorize registry and exact destination]
    B --> C[Construct original HTTP request]
    C --> H[Check capture eligibility and bounded source projection]
    H --> D[Attempt.start: local forwarding attempt]
    D --> I{Eligible with complete candidate?}
    I -->|Yes| S[One put_nowait attempt]
    I -->|No| T[Await existing single transport send]
    I -. Candidate rejected .-> K[Discard and count]
    S --> T
    S -. Accepted .-> J[Independent 50-item queue]
    S -. Full or submission failure .-> K
    T --> E[Bounded original response or gateway outcome]
    E --> F[Client]
    E -. Safe observation .-> G[Existing telemetry queue and PostgreSQL]
    J --> L[One async consumer on event loop]
    L --> M{Output contract passes?}
    M -->|No or stale| K
    M -->|Yes| N[Count and release]
```

1. Keep the original UUID, validation, authorization, body bytes, deadline and single-send behavior. Invalid or denied requests create no candidates and make zero submission attempts. Check capture by deployment environment, API ID, exact approved binding, method, template and policy version. A new registration starts with capture disabled.
2. For an eligible GET, build a candidate from the trusted template and policy constants. For JSON, reuse the validated parse only for an eligible small body. A possible implementation is a short-lived, non-printable parse result retained locally through authorization, released immediately after projection. Never retain the request or parse tree in a queued item. Test retention under slow registry reads. The source step must never modify original values. Measure the additional lifetime of parsed objects under concurrency. If the cost is excessive, skip capture and review the design.
3. Project only a small fixed set of reviewed fields before queueing. Check every field at each inspected schema node, omit explicitly declared remove fields and discard the entire candidate on any undeclared field. This synchronous work is bounded and measurable. No recursive scan, deep copy of arbitrary input, regex search over raw values, logging or I/O in the dispatch path. Any optional projection error disables that copy alone. Keep the original byte sequence for HTTPX.
4. Prepare the complete immutable candidate before Attempt.start. Eligibility requires capture permission, a current valid policy, a successful bounded projection and an available consumer accepting submissions. A request cancelled or disconnected before the local forwarding attempt makes zero submission attempts. Queue fullness alone does not change eligibility.
5. Immediately after Attempt.start and before awaiting the existing transport, make exactly one nonblocking put_nowait submission attempt for each eligible request. Make zero attempts for ineligible, invalid or denied requests and at most one attempt per request overall. No await, scheduled callback, capacity wait or retry is introduced by submission. Catch queue-full and other submission failures, discard the candidate and count the safe outcome while continuing original forwarding. Attempt.start represents the beginning of a local forwarding attempt, not confirmed upstream receipt. A transport that fails immediately may therefore still produce a submitted candidate. Preserve the existing single-send, timeout, disconnect and uncertain POST guarantees.
6. One asynchronous consumer on the existing event loop processes one item at a time. Recheck policy identity and queue age, sanitize and independently check the output. Release item references after the terminal outcome. A submitted candidate cannot trigger replay, fault injection or any downstream business operation. Stage 4 ends with an in-memory outcome and safe counters.

## 4. Capture policy and privacy contract

**Default off.** Proposed settings are SHADOWAPM_SHIELD_ENABLED=false and SHADOWAPM_SHIELD_POLICIES with an empty raw string default. The main Settings model reads the policy setting as a raw string, without automatic JSON decoding or schema validation. Parse and validate policy JSON separately in the SHIELD configuration boundary. Operators supply versioned rules separately from registry data. A rule binds a unique profile, environment, method and template to an explicit input schema, fixed output schema and allowed transformations. Reject duplicate, overlapping or conflicting policies, unknown selectors, arbitrary executable expressions, wildcard pass-through and any attempt to relax mandatory exclusions. Missing, empty, malformed or invalid optional SHIELD configuration disables capture for the process, including invalid activation values. Read optional activation safely as well, so invalid values cannot fail main Settings initialization. Invalid optional configuration must neither prevent FastAPI startup nor alter Stage 3 behavior. Report only fixed safe reason codes, with no raw configuration, secrets or exception text. An empty parsed policy list also disables capture. A valid nonempty policy set and explicit enablement are both required. Apply changes by restart. Recheck version on consumption.

| Surface | Mandatory action | Example |
|---|---|---|
| Headers | Keep existing forwarding checks. Construct new metadata from trusted constants only. Explicitly declare the mandatory header exclusions, including Authorization, proxy credentials, cookies, API keys, tracing baggage, forwarding identity, user agent and Accept. Declare any other permitted header names for removal or safe derived metadata. An undeclared header field rejects the candidate without affecting Stage 3 admission or forwarding. | A supported POST may carry a derived JSON media category. The internal UUID travels separately. |
| URL and path | Use the approved route template. Exclude host, authority, fragments, original URL, actual IDs and path segments. Reject any ambiguous mapping. | /movies/42 becomes /movies/{movie_id}. |
| Query | Carry only a configured key-presence flag or a fixed synthetic value. Never copy the raw query string, key supplied by the caller or its value. Preserve Stage 3 admission rules. | A declared page parameter becomes a policy-defined page of 1 or is omitted under a remove rule. |
| Passwords and credentials | Explicitly declared remove fields, including nested secret fields, session IDs, access and refresh tokens, payment credentials and configured aliases, are omitted at source. Any undeclared secret or credential field discards the entire candidate. | A token in an allowed JSON request never enters a queue slot or exception message. |
| Email, phone, names and identifiers | Treat all caller strings and unconstrained numbers as sensitive. Omit explicitly declared remove fields or substitute reviewed synthetic constants for declared replace fields. Reject undeclared fields including identifiers. Use fixed policy keys only. | Replace a declared email with a constant under example.invalid. Explicitly declare phone and user ID for removal. |
| JSON objects and arrays | Validate expected types, permitted fields and bounded structure. Build fresh containers. Any undeclared key, including unknown secret, credential or identifier fields, discards the entire candidate. Ambiguous aliases, type mismatches, unexpected arrays and excessive structure also discard the candidate. | Dynamic object keys can themselves contain PII. Never return them in diagnostics. |
| Free text, encoded data and unknown formats | Omit a field explicitly designated for removal. Otherwise reject the candidate. Do not decode opaque tokens or rely on pattern detection to establish safety. | A notes field containing multiple identifiers cannot pass through. |

**Rule precedence.** Check schema membership before applying any transformation. Undeclared fields discard the entire candidate, even when sensitive-key detection identifies a secret, credential or identifier. Explicitly declared remove fields are omitted. Mandatory exclusions constrain all declared transformations, followed by configured removal, synthetic replacement and the limited typed allowlist. Candidate rejection never changes original request forwarding. Reject contradictory rules at load time. Use exact schema matches, with Unicode normalization and case folding for sensitive-key detection. Check key length before normalization and reject keys over 64 UTF-8 bytes or over the same limit after normalization. Reject normalized collisions and unsupported names. Patterns for common email or phone forms can trigger an extra veto. They cannot authorize retention. Avoid user-supplied regexes. No stable hashes, reversible mappings or original-value lookup tables.

**Credentials at source.** The queue can contain unverified data even after projection. For declared replacement fields, use policy-owned markers before enqueueing. Only explicitly enumerated, non-identifying values may survive source projection. Use a bounded walk of approved schema nodes and check container sizes before traversal. An explicitly declared remove field may omit its entire subtree as a unit, with no inspection or retention of its contents. At every inspected schema node, an undeclared field discards the entire candidate. A sensitive-key match alone cannot authorize removal. This field contract applies to governed header names, path parameters, query fields and JSON fields, as well as candidate and output schemas. Inspect only bounded names and schema nodes. Stage 3 remains responsible for original admission, and SHIELD constructs header metadata solely from trusted constants. Keep caller-derived arbitrary strings, raw keys and body bytes out of the candidate. The asynchronous consumer performs final replacements, constructs the allowed output and rejects any residual marker or unexpected value.

### Proposed example policies

| Profile and operation | Initial setting | Allowed representation once explicitly enabled |
|---|---|---|
| Movie catalog and show GETs | First integration cohort | GET, safe template and policy-generated synthetic path placeholders |
| Health endpoint | Off | No capture benefit for this release |
| Catalog fixture GET | Second integration cohort | Safe template plus optional constant page. Verify isolation from the movie profile. |
| POST /bookings | Off except isolated synthetic tests | Replace show ID and seats with approved constants. No original seat list or identifiers. |
| POST /payments | Off for live capture | Exercise isolated sanitizer fixtures for credential exclusion. No real payment data or replay. |

A synthetic fixture may include a nested customer object with email, phone and a credential. With email declared for replacement and phone and credential explicitly declared for removal, its expected output contains only the configured replacement email. Separate fixtures add undeclared fields, including unknown secrets, credentials and identifiers, and must produce no candidate or partial output. Two inputs differing solely in private values must yield identical sanitized content after removing generated envelope identifiers. Substitution may change business semantics. Stage 5 must decide whether a sanitized shape can be replayed safely.

## 5. Data contracts and resource limits

| Object | Permitted contents and lifetime |
|---|---|
| Candidate | Internal correlation UUID, registration ID, method, trusted template, policy revision, monotonic enqueue time and bounded projected fields. Immutable or privately owned. Suppress sensitive representations. No request, HTTPX object, ORM instance, raw input or exception. |
| Sanitized request | Newly constructed immutable representation with fixed field names, typed approved values and synthetic placeholders. Validate with a distinct output schema and final size check. A test-only sink may inspect validated examples in memory. The normal consumer immediately releases them. |
| Discard result | One fixed reason code. No original input, dynamic field name, exception text, stack locals or failed partial output. |
| Operational summary | Process-local counts, queue depth, peak and aggregate timing. No UUID, path, user value or arbitrary key as a label. Keep the existing Stage 3 UUID in its normal telemetry record. |

| Limit per process | Proposed initial setting | On excess |
|---|---:|---|
| Original request and response | Existing 1 MiB and 5 MiB | Existing forwarding rules |
| Eligible body, candidate and sanitized output | 64 KiB each, inclusive, measured as bytes | Skip the whole copy. Never truncate or capture a prefix. |
| Independent waiting queue | 50 maximum, configurable downward | Drop newest immediately |
| In-flight sanitizer jobs | 1, one asynchronous consumer | Keep pending work only in the bounded queue |
| Projection and output complexity | 8 levels, 128 visited nodes, 32 elements per array, 32 fields per object | Drop before unbounded traversal |
| Candidate queue age | 2 s maximum before processing begins | Expire stale items |
| Shutdown | Stop submissions, discard queued candidates immediately and allow up to 1 s for the active item at cooperative event-loop boundaries | Cancel at a cooperative boundary and count unresolved work separately |

The waiting queue holds at most 3.125 MiB of encoded candidate data at the ceiling. Python objects, temporary allocations, active requests, the in-flight job and multiple processes add memory. Bound size before retaining a candidate, including multibyte data. Measure process working set, CPU usage, event-loop blocking and forwarding latency under maximum-size and saturated loads during Tasks 4.6 and 4.9. These figures describe the proposed budget. Actual memory usage must be measured.

The consumer uses bounded algorithms and explicitly yields between items to limit the scheduling impact of a saturated queue. No blocking network I/O, disk I/O, database calls or arbitrary recursive traversal is allowed in SHIELD projection or consumption. There is no dedicated SHIELD executor, per-item processing timeout or late-result path. Asynchronous execution does not automatically prevent synchronous sanitization from blocking the event loop. A synchronous section also delays cancellation and shutdown timers, so the 1 s shutdown allowance depends on the loop remaining responsive. Release references on success, failure, consumer exit and shutdown. Tasks 4.6 and 4.9 must measure event-loop blocking, forwarding latency, CPU and memory with maximum-sized candidates and a saturated queue. If measured blocking materially affects forwarding, stop and request an architecture review before proceeding. If hard memory-erasure or execution-time guarantees become necessary, request a separate isolation review. Python cannot guarantee immediate memory zeroization or control OS dumps.

## 6. Failure isolation and evidence

Keep counters on the event loop. Use fixed safe reason codes for disabled, missing policy, empty policy, malformed policy, invalid policy, policy conflict, invalid activation, ineligible, oversize, unknown field, unsafe input, consumer unavailable, build failure, full, submission failure, stale, sanitizer failure, output rejected, success, consumer exit, discarded at shutdown and unresolved in flight. Configuration diagnostics must never include raw configuration, secrets or exception text. Count submission attempts, accepted items, queue waits and sanitizer durations separately. After a drain, reconcile accepted items with terminal outcomes and outstanding work. Each accepted item has exactly one terminal outcome or is counted as outstanding. Counts distinguish submission attempts from accepted items and from pre-submission discards. Zero denominators are unavailable.

A sanitizer outage must preserve forwarding, status, supported headers, correlation, original body bytes and the existing telemetry worker. A telemetry outage must leave copy admission independent. Registry failures continue to deny forwarding. No new database table, request payload column, public metrics endpoint, retry path, broker or sandbox client is proposed.

Test logs at the actual application boundary, Uvicorn access and error handling, HTTP client debug output, validation failures, exception formatting, telemetry rows, controlled trace exports and test reports. Use distinct synthetic markers for each surface. Keep raw canaries and traces out of committed evidence. If a third-party exporter retains a marker, record the affected boundary and block that profile until resolved. Ask before changing an independent demo.

## 7. Sequential tasks and acceptance gates

Proposed files are relative to the repository. Create a module only when its task needs it.

| Task | Work and likely files | Gate before proceeding |
|---|---|---|
| 4.1 Review and design | This document and PROJECT_PROGRESS.md | Owner approves scope, defaults, integration timing and verification plan. |
| 4.2 Policy and types | backend/app/config.py, backend/app/shield/policy.py and contracts.py, .env.example | Default off, immutable contracts, raw string policy setting, separate JSON parsing. Missing, empty, malformed, invalid, duplicate, overlapping or conflicting policies disable capture with safe codes. Deliberately broken environment policy value must allow normal FastAPI initialization and Stage 3 forwarding with capture disabled. No change to authorization. |
| 4.3 Header and URL handling | shield/projection.py and backend/tests/test_shield_projection.py | Table-driven tests cover declared header removal, undeclared header and query rejection, credentials, encoded paths, aliases, dynamic IDs, duplicate keys and bounded queries. Inspect queue input directly. |
| 4.4 JSON projection and sanitizer | shield/sanitizer.py and test_shield_json.py | Nested arrays, escaped keys, mixed case, Unicode collisions, nulls, unexpected types, private values, numeric boundaries, multibyte sizes and malformed input. Separate future tests for declared remove fields omitted with valid output and undeclared fields (including secrets, credentials and identifiers) rejecting the whole candidate. Check source exclusion and exact expected output. |
| 4.5 Independent privacy gate | shield/contracts.py and test_shield_privacy.py | Reject deliberately corrupted candidates and outputs. No raw markers in any allowed sink, no partial output on injected errors. Pass offline tests before connecting live capture. |
| 4.6 Queue and lifecycle | shield/worker.py and test_shield_worker.py | Verify 50 waiting plus one in flight, one async consumer, drop-new, expiry, no retries, consumer exit, cooperative shutdown and counter reconciliation. No raw request references retained by consumer tasks. Evaluate event-loop blocking, forwarding latency using a controlled concurrent forwarding workload, CPU and memory under maximum-size and saturated workloads. Stop for architecture review if blocking materially affects forwarding. |
| 4.7 Proxy integration | proxy/validation.py, proxy/forwarder.py and routers/proxy.py | Enable only synthetic opted-in profiles. Prove zero submission attempts for ineligible, invalid or denied requests, exactly one put_nowait after Attempt.start before awaiting transport for eligible requests, and at most one overall. Exercise queue-full and submission errors, immediate transport failure with a submitted candidate, a held transport response and pre-start disconnect. Verify whole-candidate rejection leaves original forwarding unchanged. Preserve single-send, timeout, disconnect and uncertain POST behavior. Assert no replay, fault injection or downstream business operations from candidates. |
| 4.8 Live privacy and regression | test_shield_live.py and existing proxy suites | Two controlled profiles, isolated PostgreSQL, fresh demo data, safe logs, spans and rows. Verify original bytes and UUIDs. Pause the asynchronous consumer at a cooperative test barrier while client and telemetry finish. Test actual synchronous sanitizer cost separately. Test independent queue failures both ways. |
| 4.9 Evaluation and handoff | test_shield_evaluation.py, docs/evidence/stage-4/ and PROJECT_PROGRESS.md | Repeat matched workloads including maximum-size and saturated runs. Evaluate event-loop blocking, forwarding latency, CPU and memory. Stop for architecture review if blocking materially affects forwarding. Publish sanitized counts, limitations and complete verification matrix. Review Git diff and wait for owner review before Stage 5. |

### Required experiments

- Compare forwarding with Stage 3 telemetry enabled and capture disabled, enabled, delayed, saturated and failed. Hold constant the seed, targets, request mix, warm-up and concurrency. Repeat the Stage 3 baseline of three rotated trials with eight warm-ups and 48 measured GETs each. Add a separately reported synthetic JSON suite and concurrent stress run. Use fresh fixture state for writes. Never replay an uncertain operation.
- Record sample size, successful responses, exact fidelity where deterministic, single upstream dispatch, median and p95 client latency, throughput, CPU, working set, queue depth, drops, original transport timeouts and telemetry delivery. Measure event-loop scheduling lag and synchronous projection and sanitization durations, including maximum-size and saturated workloads in 4.6 and 4.9. Compare like-for-like trials. Report overhead and variability. No production threshold is inferred from Stage 3.
- Use cooperative asynchronous barriers to pause the consumer, transport and telemetry writer independently. Verify the original response finishes while the consumer is paused. Separately exercise real bounded synchronous sanitization and projection under load to detect blocking. At 4.6 use controlled forwarding workloads before live integration; at 4.9 repeat with the integrated proxy. Compare against capture-disabled baselines and stop for architecture review if measured blocking materially affects forwarding. Agree a material-impact criterion with the owner before the evaluation, using observed scheduling lag, latency and existing deadline/disconnect guarantees. Confirm valid requests above 64 KiB through 1 MiB still forward when eligible under Stage 3. Include exact limits, one byte above, truncated input and disconnects.
- Use seeded generated fixtures with ground truth. Count leaks, over-redaction and whole-record discards separately. Require zero observed sensitive markers, zero unapproved outputs, zero duplicate sends and zero changes to supported original responses attributable to sanitization. A single leak blocks release. Finite test coverage cannot prove perfect anonymization.

### Future verification commands

Planned PowerShell commands from D:\ShadowAPM after implementation approval. Use the retained isolated PostgreSQL instance and the existing test-only bindings. Confirm fixture identity and stop it after the run. Never run the migration CLI against the linked database for this stage.

```powershell
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py start
$env:SHADOWAPM_TEST_PG = 'stage3'
$env:SHADOWAPM_TEST_DEMO = 'D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
$env:SHADOWAPM_EVALUATE = '1'
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short -k shield
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short
git diff --check
.venv\Scripts\python.exe -B backend/tests/stage3_cluster.py stop
```

### Approval scope

The owner accepted Batch 1 within its offline scope, including the conservative vocabulary, signed 64-bit integers and 64 policies within 64 KiB. Subsequent approvals covered the 4.6 repeat, 4.7 integration, 4.8 live verification and autonomous Stage 4 completion after 4.9D. Stage 5 planning is separate. No replay authority follows from Stage 4.

### Approved development review criteria

Compare five paired trials per condition. Stop for architecture review when a trigger recurs in at least three pairs. These development criteria carry no production guarantee.

- Loop p95 lag increase ≥ 2 ms, synchronous projection or sanitization p95 > 2 ms.
- Client median increase ≥ 10% and ≥ 1 ms, or client p95 increase ≥ 15% and ≥ 2 ms.
- CPU increase ≥ 15 percentage points of one core, peak working-set increase ≥ 32 MiB, or retained growth > 5 MiB over five settled fill-and-drain cycles.

Report p99 and maximum lag, absolute and relative latency changes, variability and candidate liveness separately from allocator retention. Stop immediately on privacy, correctness, single-send, deadline or disconnect regression or a severe isolated stall materially affecting forwarding.

### Implemented refinements and evaluation

- The existing Stage 3 parser can expose the approved test POST object to projection through a temporary request-local slot. Clear the reference before awaiting forwarding and on all exits. Raw values never enter the queue. Compile immutable fixed policy shapes and encoded sizes, retaining independent input and output validation. Check variable shapes and sizes at runtime.
- The single consumer yields explicitly on a backlog. An empty queue suspends at the next get. There is no second worker, retry, queue expansion, callback submission or change to the one-second cooperative stop.
- A configured development/test proxy on Windows build 19041+ requests 1 ms timer resolution for its lifespan, independent of SHIELD activation, and balances successful requests at exit. This best-effort process setting can cost power. No change to requested waits or deadlines. Reuse bound SQLAlchemy statements while retaining fresh authorization reads, the existing dispatch limiter and one validated insert and commit per original metric.
- The original combined 5 ms scheduling probe includes post-response SHIELD drain. Split timelines remain diagnostic. Require zero normal nonsaturated telemetry loss and review additional concurrent stress loss above one percentage point recurring in three of five pairs. Collect all performance arms before deciding recurrence. Privacy and forwarding failures remain immediate stops.
- Use the [executed commands](evidence/stage-4/task-4.9-closure-commands.md) and [actual matrix](evidence/stage-4/task-4.9-closure.md) for reproduction. The opt-in runner is backend/tests/shield_final.py with the original backend/tests/shield_evaluation.py arm. Earlier planned commands and module names describe the proposal.
