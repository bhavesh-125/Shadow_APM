# ShadowAPM · Stage 3.1 — MIRROR-PROXY architecture and safety design

**29 December 2026 · Design baseline v1.2 · Controlled development prototype**

The review approves the direction, scope and ten-task roadmap in principle. This revision incorporates the seven review corrections and the application-independence requirement. The subsequent review adds an enforceable overall deadline, upstream correlation and trace linkage, a read-only workload option and explicit uncertainty handling for write timeouts. It also proposes evaluating HTTPX’s lower-level asynchronous transport. The project owner approved baseline v1.2 on 29 December 2026. It defines acceptance criteria. No proxy behavior or performance has been verified. Resource values are provisional. The database migration, session handling and cookie isolation mechanism remain open.

## 1. Architecture and scope

ShadowAPM aims to support compatible HTTP APIs across backend languages. MovieBookingAPI supplies the first test profile. A second application must be onboarded by registration and operator configuration alone. Core routing, telemetry, anomaly detection and dashboard code must never dispatch on movie names, booking IDs or application-specific fields.

Stage 3 forwards approved local HTTP traffic and observes metadata. Stage 4 introduces SHIELD-PII and bounded transient copies after privacy tests. Stage 5 enables sanitized replay into an independently approved ECHO-BOX. Stage 6 confines CHAOS-FORGE to that sandbox. Later stages use observations for analysis and evidence-based diagnosis.

```mermaid
flowchart TD
    C["Client"] --> P["Validate and authorize"]
    P --> F["Forward to approved original"]
    F --> R["Supported response or gateway error"]
    R --> C
    F -. "Outcome known" .-> Q["Bounded metadata queue"]
    Q --> W["Telemetry worker"]
    W --> D[("PostgreSQL")]
    P -. "Future eligible complete copy" .-> S["SHIELD-PII"]
    S --> E["ECHO-BOX replay policy"]
    E --> B["Sandbox only"]
```

The dashed branches are best effort. Copy readiness and forward initiation are both required before submitting a copy. No analysis result gates the original response.

## 2. Component responsibilities

| Component | Responsibility |
|---|---|
| FastAPI router | Own the request lifecycle, admission, response and cleanup |
| Registry and operator policy | Resolve an active API ID and independently approve destination, routes, methods and limits |
| Path and header policies | Construct a canonical target and explicit header sets |
| HTTPX forwarder | Bound connections, bytes and time, handle upstream responses |
| Observation builder | Emit a correlation ID, route template, timing and classified outcome |
| Queue and worker | Submit without waiting, persist independently and account for loss |
| Future capture and replay | Check copy eligibility, sanitize, then validate a separate sandbox target |

Keep these responsibilities in the existing FastAPI backend. Split files as behavior grows. No broker or new service is required for Stage 3.

## 3. Request lifecycle

1. On entry to the proxy handler, increment received, generate an internal UUID and start a monotonic timer. Validate framing, method, path, query and declared size before contacting the target.
2. Resolve the active registration and independently authorize the exact destination and route. Fail closed if registration cannot be confirmed. Perform synchronous database work away from the event loop.
3. Validate bounded body bytes and content type for buffered requests. Reconstruct the upstream URL and headers from approved components, including the proxy-generated correlation UUID. Evaluate forwarding, observation, copying and replay as separate permissions.
4. Initiate the original upstream operation once. Stage 3 collects metadata without capturing bodies for analysis. Any buffering required for forwarding has its own limits.
5. In future capture mode, offer a complete eligible snapshot to the copy queue as soon as forwarding has started and capture is complete. Do not wait for the upstream response unless an explicitly reviewed experiment requires that dependency.
6. Once the upstream response is fully buffered within bounds or the attempt fails, stop the upstream timer. Build a safe observation and attempt immediate queue insertion. If full, drop the new item and increment the drop counter. If construction fails, count it separately.
7. Send the supported original response or the appropriate forwarding error. Never await telemetry storage, copy queue capacity, sanitization or replay. Release buffers and close the upstream response on success, cancellation and error.
8. The worker persists accepted observations independently. A failed write cannot replace a response. Policy rejections use counters and safe reason codes without fabricated upstream timings.

### Snapshot readiness

- **Bodyless request.** Validated route, allowed query and approved headers can form a complete snapshot.
- **Buffered body.** Capture only after successful full read and validation within the copy limit. A larger valid original may still be forwarded.
- **Future streaming.** Forwarding may start before the body is complete. A bounded side buffer may collect bytes without slowing the original for analysis. Discard it on overflow, disconnect, truncation or uncertainty. Only confirmed end-of-body permits submission. Never replay a prefix.
- **Privacy.** Transient input to SHIELD-PII stays in bounded process memory. Exclude credentials at source. Discard unsupported or failed sanitization results. Only approved sanitized copies may reach replay or future copy storage.

## 4. Forwarding authorization

The client uses `/proxy/{api_id}/{path}`. The API ID is a lookup key, never a credential. A registry entry alone grants no outbound permission.

Each deployment-controlled profile binds an API identity to an environment, canonical origin, base path, route templates, methods, allowed query keys and types, content rules, limits and separate capture/replay permissions. Compare the current registry destination to that binding on every request. A changed registration cannot expand permission. Missing, conflicting or ambiguous rules deny access. The existing registry need not store the whole profile.

The first development profile authorizes only `http://127.0.0.1:9001/` for the registered original. Reject the sandbox on 9002, dependencies on 9101/9102, ShadowAPM itself, infrastructure endpoints and any unapproved destination. A second local fixture requires a separate exact approval. Loopback is never a blanket exception.

- Parse scheme, host, effective port and base path structurally. Normalize scheme and hostname case and default ports. Reject credentials, fragments, base queries, malformed hosts, ambiguous addresses and authority changes. Initial profiles use explicit loopback IP literals.
- Inspect raw path bytes before routing normalization. Reject invalid or ambiguous encoding, encoded separators, repeated encoding, dot traversal, control characters, backslashes and authority-like forms. Reject if safe interpretation cannot be established. Construct the path from validated components, enforce base-path segment boundaries and recheck the final destination.
- Disable automatic redirects, retries and environment proxy inheritance. Do not follow an upstream Location. Return redirect information only when safely mapped to an approved client route. Unsupported redirects receive a controlled gateway error.
- Future public HTTPS onboarding requires operator permission, verified TLS, rate and quota controls, safe credential handling and provider permission for the intended use. Validate all resolved IPv4 and IPv6 addresses against egress policy, bind the connection to a validated address, verify the connected peer and repeat checks on re-resolution. Preserve TLS hostname verification. Keep DNS targets disabled until rebinding protections are tested.

## 5. Endpoint allowlists and portability

These examples belong in the demonstration profile. The shared engine interprets templates and typed parameters without embedding domain rules.

| Movie profile route | Forwarding | Metadata | Future read-only replay |
|---|---|---|---|
| GET /movies | 3.4 | Yes | Eligible |
| GET /movies/{movie_id} | 3.4 | Yes | Eligible |
| GET /shows | 3.4 | Yes | Eligible |
| GET /shows/{show_id}/seats | 3.4 | Yes | Eligible |
| GET /health | 3.4 | Yes | Disabled |
| GET /bookings/{booking_id} | Deferred | Deferred | Disabled |
| POST /bookings and POST /payments | 3.8 | Yes when enabled | Disabled |
| Other routes and direct dependencies | Denied | Rejection counts only | Disabled |

Require numeric movie and show IDs. The initial profile permits no query keys. Other profiles can declare typed keys, multiplicity, length and value constraints. Never store raw query values. GET alone never implies replay safety. All Stage 3 copying and replay remain off.

**Portability test.** Register a second locally controlled API with a different approved port, base path and route such as GET /v1/items/{id} with an optional bounded page parameter. Verify the correct destination, query handling, response and safe template. Reject cross-profile paths, disabled registrations and mismatched destinations. Demonstrate onboarding with configuration changes only. A restart to reload policy is acceptable.

Free and paid APIs are subject to operator permission, provider terms and rate limits. External observation does not authorize duplication, load testing or fault injection. Stateful replay requires isolated state, identifier mapping, ordering, duplicate protection and blocked external side effects. Keep domain-specific mappings in adapters. GraphQL semantics, WebSockets and gRPC require separate review.

## 6. Header policy

Default to explicit allowlists in both directions. Reject conflicting framing before forwarding.

| Header or group | Handling and reason |
|---|---|
| Host, Content-Length | Regenerate from approved authority and actual bytes to keep routing and framing consistent |
| Connection and named fields, Keep-Alive, TE, Trailer, Transfer-Encoding | Strip hop-specific metadata and let the transport frame the message |
| Upgrade, Proxy-Authorization, Proxy-Authenticate | Reject unsupported upgrades and prohibit proxy credential propagation |
| Content-Type, Accept | Preserve supported media semantics |
| Accept-Encoding, Content-Encoding | Request identity initially and reject unsupported encodings. Keep returned bytes and headers consistent |
| Authorization, Cookie, Set-Cookie | Disabled by default. Reject unsupported credential-bearing requests and suppress upstream cookies. Future use requires explicit session policy |
| Forwarded, X-Forwarded-* | Strip untrusted identity and routing claims |
| User-Agent, Accept-Language | Use controlled defaults or explicit profile approval |
| X-Correlation-ID | Generate a UUID internally, replace incoming values, send the same UUID to the approved upstream and return it to the client. Never trust an arbitrary client value |
| traceparent, tracestate, baggage | Disabled initially. Future trace context needs trust checks and privacy review |
| Cache-Control, ETag, Last-Modified | Preserve valid response metadata for unchanged representations |
| Location, Server | Validate redirects and suppress unnecessary infrastructure details |

**Task 3.4 release gate.** Inspect the pinned HTTPX behavior before selecting a cookie strategy. Reuse connections only if request state is isolated. Have an upstream set a unique cookie for client A, then inspect what it receives from unrelated client B. Repeat with overlapping requests in both orders and across profiles. Verify no automatic cookie return, cross-client leakage or unsolicited Set-Cookie delivery. Clearing shared mutable state between requests cannot establish concurrent isolation. Future session support requires deliberate per-session boundaries and new tests.

**Transport candidate for Task 3.4.** Evaluate `httpx.AsyncHTTPTransport` directly as an alternative to `AsyncClient` request handling because it operates below the client's cookie jar and redirect logic. Inspect the installed version and verify behavior using the two-client tests above, including concurrent requests. If selected, explicitly own connection pooling, transport timeouts, message framing, body streaming and response closure, and disable environment-proxy use, redirects and retries. Choosing this transport is contingent on evidence. No specific implementation is approved yet.

## 7. Request and response handling

| Provisional limit | Behavior |
|---|---|
| Original body 1 MiB | Enforce declared and actual bytes incrementally. Reject excess with 413 |
| Original buffered response 5 MiB | Bound reads before sending headers. Close upstream and return 502 on excess |
| Future request copy 64 KiB | Skip oversized copy and continue eligible original forwarding |
| Response copy disabled | No response-body analysis. A future 64 KiB cap requires separate approval |
| Metadata 4 KiB per item | Skip invalid or oversized metadata without changing forwarding |
| Connect / read / write / pool | 2 / 5 / 5 / 1 seconds, with a 10-second overall upstream deadline |

**Enforce the overall upstream deadline.** Use asynchronous HTTPX I/O, whether through an approved AsyncClient configuration or AsyncHTTPTransport. Phase timeouts alone do not bound the entire operation. Start a single outer deadline immediately before dispatch, covering pool acquisition, connection, sending, receiving headers and the complete bounded body read, for example using `asyncio.timeout(10)` with the configured default of 10 seconds. Keep the individual limits as additional safeguards. On expiry return 504 before client response headers are sent, classify it as an overall upstream deadline failure, retain any known upstream status and safely close the response and release resources. Cleanup has its own bounded handling. Test an upstream that delivers chunks frequently enough to avoid the read inactivity timeout but whose total response time exceeds the overall deadline. Use a smaller configured deadline for deterministic tests.

Begin with bodyless GET. Task 3.8 adds approved JSON POST with bounded reads. Reject unsupported media, bodies on bodyless routes, malformed framing and unsupported upgrades. Multipart uploads, streaming APIs and binary transfers remain deferred. Bound concurrent admission and HTTP connections before load tests. Queue bounds alone cannot cap process memory.

**Response guarantee.** Preserve status, body and permitted headers for supported responses within forwarding limits. A copy or observation failure must never replace that response. An otherwise valid oversized upstream response can still produce 502 because buffering is a forwarding limitation. Buffering adds memory and time to first byte. Future streaming can remove the full-buffer requirement but needs explicit handling of errors after headers have been sent.

## 8. Queue architecture and database work

Use one bounded asyncio.Queue of 100 observations and one consumer per process. A future, independent queue of up to 50 transient copies prevents replay work from occupying telemetry slots. Offer once without waiting. Drop the newest on full and release references. Do not retry automatically in Stage 3.

- **Startup.** Validate policy, initialize bounded HTTP resources and counters, start the consumer and expose readiness.
- **Processing.** Dequeue, validate and persist in a worker-owned session. Commit or roll back, close and mark processing finished even after failure. Count worker faults and signal degraded health. Stop accepting submissions to an unavailable consumer and count those skips.
- **Shutdown.** Stop admission and new submissions, allow up to five seconds for draining, then account for pending items and cancel remaining tasks. Distinguish unstarted items from in-flight writes whose commit result is unknown. Cancellation cannot guarantee a running database thread stopped. Bound database operations independently. Close resources in ownership order.
- **Database rule.** Neither synchronous registry reads nor telemetry writes may block the forwarding event loop. In 3.2 inspect get_db, SessionLocal, engine pooling and FastAPI dependency lifetime. Choose a bounded offloading approach only after inspection. Keep each session's creation, work and cleanup in one execution context. Return plain registration data and never pass a request session to a worker. Reserve capacity for authorization and test it under delayed writes.

A process crash can lose queued work and counters. Processes share neither queue nor ordering. CPU, memory, event-loop time and database capacity can still couple foreground and background work. A durable queue would improve recovery. Separate processes would improve resource separation. Neither is justified without measurements or stronger delivery requirements.

## 9. Observation requirements and measurement definitions

The existing TelemetryMetric stores id, optional experiment_id, http_method, endpoint, required status_code, duration_ms and recorded_at. The schema currently requires HTTP status 100–599. These are the starting constraints.

| Period | Information required |
|---|---|
| Stage 3 | Registered application identity, internal correlation UUID, original source, method, safe route template, upstream duration, UTC observation time, actual upstream status when known and bounded failure category |
| Stage 4 | Safe sanitization outcomes and skip counters. No raw copied data in telemetry |
| Stages 5–7 | Sandbox source, replay linkage, experiment relationships and trace context when available |
| Later | Span evidence, anomaly scores and diagnosis records only where justified |

Candidate fields are registered_api_id, correlation_id, source, error_type and nullable status_code. **Only the information requirements are settled.** Task 3.6 must inspect live rows, ORM, schemas, tests and migrations. Decide historical null handling, source constraints, relationships, indexes and validation after reviewing the 3.5 observation contract. Never invent historical API IDs. Review upgrade, rollback and existing-row preservation before applying any migration.

If no upstream response exists, record absent status and a classified transport error. The proxy-generated 502 or 504 belongs to the client outcome. An actual upstream 503 remains 503. Retain a known status alongside a later read failure. Record event time at observation creation so queue delay cannot shift the event.

A correlation UUID links the investigation across original and sandbox work. An OpenTelemetry trace ID groups spans in a distributed execution. Future replay may use a separate linked trace under the same correlation ID. Never infer hidden operations from black-box HTTP observations.

**Trace correlation contract.** During 3.4 the proxy sends its internally generated UUID as X-Correlation-ID to the approved original and returns the same UUID to the caller. In the controlled MovieBookingAPI, add a narrowly scoped OpenTelemetry instrumentation hook to validate the UUID received and record it as a custom server-span attribute, for example `shadowapm.correlation_id`. Record only the canonical UUID and ignore invalid or missing values. In 3.5 verify that a safe proxy observation and the exported application server span share that exact value, while existing trace IDs still link application and dependency spans. Do not export arbitrary headers or use the UUID as a metric label. This is a demo instrumentation change outside the generic core. Trace ingestion and querying remain later-stage work. APIs without cooperative instrumentation can still be observed, but operation-level trace linkage cannot be guaranteed. Timestamp proximity alone is insufficient evidence of a match.

### Measurement contract

Use monotonic clocks for intervals and UTC for event timestamps. Keep process, run and scenario boundaries explicit. Use aggregate counters with bounded labels and no raw identifiers.

| Measure | Exact counting boundary |
|---|---|
| Received | One entry into the proxy handler, including policy rejections. Exclude requests rejected before handler entry |
| Rejected | Local policy or validation denial before outbound dispatch. Count registry outages separately |
| Forwarded | One invocation of the authorized outbound send, including attempts that later fail. This does not prove upstream receipt |
| Upstream duration | Outbound send start to full supported body receipt or terminal failure |
| End-to-end duration | Load client begins request to final byte or terminal error, measured identically for direct and proxy trials |
| Queue wait | Successful insertion to dequeue. Exclude items never dequeued |
| Persistence duration | Start of database work to commit or terminal failure. Report successes and failures separately |
| Build failure / skipped | Observation construction failed or delivery disabled before insertion. Exclude from insertion attempts |
| Attempted / enqueued / dropped full | Each immediate insertion call, its successful acceptance, or rejection for capacity. Count other insertion errors separately |
| Persisted / write failed | Confirmed commit or failed write attempt. No automatic retry. A failed acknowledgement can leave commit outcome unknown |
| Shutdown loss / unknown | Count discarded pending items separately from in-flight items with unresolved outcomes |
| Worker health | Track unexpected exits, current readiness, current queue depth and peak depth per run |

Queue-full drop rate = 100 × full rejections / insertion attempts. Report unavailable for zero attempts. Reconcile attempts with enqueued, full and other insertion errors. Report confirmed commits, known discarded items, outstanding work and unknown outcomes separately. Avoid counting the same item as both lost and unknown. A crash can prevent final reconciliation.

## 10. Failure-handling matrix

| Event | Client outcome | Observation action |
|---|---|---|
| Unknown registration or route | 404 | Safe rejection count |
| Disabled or unapproved destination | 403 | Deny without contacting upstream |
| Invalid path or framing / method / size / media | 400 / 405 / 413 / 415 | Reject before forwarding |
| Registry unavailable / local pool exhausted | 503 | Classify local failure separately |
| Connection refusal or invalid protocol | 502 | Absent upstream status if unknown |
| Upstream deadline exceeded | 504 | Classify timeout and retain status if known. For a dispatched booking or payment, the write outcome can be unknown |
| Unsupported or oversized buffered response | 502 before headers | Record forwarding limitation |
| Supported upstream 4xx or 5xx | Preserve upstream response | Record actual status |
| Metadata build, queue or database failure | Preserve forwarding outcome | Count exact failure stage |
| Future capture overflow, incomplete body or sanitization failure | Preserve forwarding outcome | Discard copy without replay |
| Sandbox timeout or analysis outage | Preserve forwarding outcome | Bound and classify analysis failure |
| Client disconnect | Release resources | Never infer that a write was undone or retry it automatically |

**State-changing requests in Task 3.8.** A 504 after dispatch of POST /bookings or POST /payments does not establish whether the original application committed the operation. The operation might have completed before its response was lost, or may still complete after cancellation. Neither the proxy nor the client or traffic generator should automatically retry. Where available, reconcile via an authorized status lookup or operator inspection before any further action. Only an explicitly supported idempotency contract can justify a later controlled retry policy. Test a commit followed by a delayed response and verify that the proxy returns 504 without issuing a second write.

## 11. Security boundaries

Bind ShadowAPM to loopback during local testing, use synthetic data and prohibit public exposure. Destination policy controls where the proxy can connect. It does not authenticate callers. Local processes may still invoke the proxy. Review client authentication and authorization before any deployment outside this environment, even if Stage 11 has yet to begin.

Use structured logs with safe templates and bounded reason codes. Exclude bodies, raw paths and queries, tokens, cookies, credential-bearing configuration, arbitrary exception messages and identifying attributes. Inspect server access logs, validation errors, HTTP client logs and exported trace attributes as well as application logs. Fail closed for authorization and sanitization. Keep all faults off the original path.

## 12. Proposed repository layout

All paths are relative to the ShadowAPM repository. Introduce modules only when their task requires them.

| Path | Purpose |
|---|---|
| backend/app/config.py and .env.example | Validate operator-controlled profiles and bounds |
| backend/app/database.py | Inspect existing session lifecycle before choosing integration |
| backend/app/main.py and routers/proxy.py under backend/app | Lifespan and HTTP entry point |
| backend/app/proxy/ | Policy, headers, forwarder, observation and worker responsibilities |
| backend/app/services/telemetry.py | Independent persistence operations if needed |
| backend/app/models/telemetry_metric.py and backend/app/schemas/telemetry_metric.py | Review together in 3.6 |
| backend/migrations/versions/ | Approved migration only |
| backend/tests/test_proxy_*.py | Policy, forwarding, privacy, isolation and integration verification |

## 13. Testing and research evidence

1. **Policy tests.** Reject disabled, unknown, recursive, mismatched and unauthorized destinations, noncanonical paths and unapproved methods. Verify zero outbound sends on denial. Test configuration changes and profile separation.
2. **Transport tests.** Use deterministic mock transports before live applications. Compare supported bytes, status and allowed headers. Test repeated headers, cookies sequentially and concurrently, redirects, phase timeouts and the overall deadline with a slow trickle response, body boundaries, disconnections and absence of retries.
3. **Isolation tests.** Hold a telemetry write behind a synchronization barrier. Require a supported response to finish before releasing it. Delay a registry lookup and verify unrelated event-loop activity continues. Saturate the queue, verify exact counter changes and test worker failure, cancellation and drain expiry.
4. **Privacy and database tests.** Use synthetic markers in inputs and errors. Inspect actual logs and database rows for leakage. Verify existing tests, isolated SQLite tests and PostgreSQL migration behavior with historical rows.
5. **Live integration.** Compare MovieBookingAPI and a second independent local profile with their direct responses. Verify no sandbox calls. Check traffic-generator path-prefix handling before workload trials. Before running the 3.4 live workload, update the independent MovieBookingAPI traffic generator at scripts/traffic.py to accept an explicit --read-only option that produces only the four approved GET endpoint patterns. Preserve the existing default workload for later 3.8 tests. Verify seed reproducibility, requested sample count, correct direct/proxy base paths and no booking or payment calls in read-only mode. Use matched read-only workloads in 3.4–3.7 so intentionally rejected writes cannot distort latency or error measurements. For 3.8, verify a simulated committed booking with a delayed response produces a 504 without any repeat write. Verify proxy UUID-to-server-span matching before claiming trace correlation.
6. **Evaluation.** Compare direct, proxy without observation, observation enabled, delayed storage and saturation. Match workloads, seeds, state, concurrency and warm-up. Repeat trials and record sample sizes, errors, throughput, latency distributions, CPU, memory, queue depth, drops and unknown outcomes. Report p99 only with adequate data. Compare like-for-like client latency statistics. Relative overhead is 100 × (proxied − direct) / direct for a positive direct baseline. Never infer proxy overhead from upstream duration alone.

These are planned experiments. No measurements, performance thresholds or test passes are asserted here.

## 14. Known limitations

The prototype supports a bounded HTTP subset and explicitly approved local targets. It has no general authentication, durable delivery, complete infrastructure isolation, streaming support or comprehensive privacy evaluation. Registry availability remains a forwarding dependency. Two test applications can demonstrate reuse within the tested subset only. No claims of universal compatibility, zero overhead, perfect masking, guaranteed diagnosis or production readiness follow from this design.

## 15. Implementation roadmap and exit criteria

| Task | Deliverable and verification gate |
|---|---|
| 3.1 | Record architecture, corrections and open decisions. Verify document structure and handoff |
| 3.2 | Inspect database session lifecycle and settings. Design nonblocking reads and writes. Test independent destination policy before enabling outbound traffic |
| 3.3 | Verify typed paths, query rules, methods, framing and headers with negative cases |
| 3.4 | Forward approved GETs. Evaluate AsyncHTTPTransport and verify cookie isolation, overall deadline, connection bounds and no redirects. Send the generated UUID upstream, add the demo server-span hook and verify the read-only generator option before live traffic |
| 3.5 | Validate correlation including matching the observation UUID to the exported demo server span, timing, failure categories, counters and the in-memory observation contract |
| 3.6 | Review schema and live data. Approve only necessary changes and verify migration compatibility |
| 3.7 | Verify bounded queue, independent persistence, drop accounting, barrier test and shutdown using the approved read-only workload |
| 3.8 | Add supported JSON POST forwarding. Treat post-dispatch 504 as potentially unknown write outcome. Verify neither proxy nor test client retries or replays state changes |
| 3.9 | Verify privacy, denial, resource limits, worker faults and regression suites |
| 3.10 | Demonstrate configuration-only onboarding of a second API and collect reproducible evaluation evidence |

Close Stage 3 only after the gates pass, results and limitations are recorded, and the Git diff is reviewed. No sandbox replay, fault injection or ML implementation belongs in this stage.
