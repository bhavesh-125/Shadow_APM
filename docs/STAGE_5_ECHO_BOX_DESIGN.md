# Stage 5 — ECHO-BOX

**Approved corrected architecture. All three batches authorized. Migrations restricted to isolated PostgreSQL.**

## Purpose and prerequisites

[Stage 0 §2.3](STAGE_0_ARCHITECTURE_AND_SAFETY.md) requires isolated registered targets, side-effect prevention and experiment-specific records. Follow the sequence in [MIRROR-PROXY](STAGE_3_MIRROR_PROXY_DESIGN.md) and the current roadmap. ECHO-BOX is Stage 5 despite the older Stage 0 schedule. CHAOS-FORGE is separate future work. [SHIELD-PII](STAGE_4_SHIELD_PII_DESIGN.md) validates output and discards it by default. An active grant permits a bounded handoff of a validated read. Its submission after Attempt.start proves only local intent. Successful sanitization confers no replay authority.

Can controlled reads run against separate synthetic state without exposing original values or materially degrading original service? Compare availability, status and timing by route class. A synthetic fixture key need not represent equivalent data. No inference of payload equality, business equivalence or production capacity.

The owner accepted [Stage 4](evidence/stage-4/completion.md). Require an isolated test database, owned synthetic traffic, independent fixture state and verified egress restrictions. Assume one local process, one event loop and one operator-controlled experiment. Default off. Exclude external endpoints, production traffic, durable request storage, public run controls, write simulation, response copying and fault injection.

## Flow and contracts

```mermaid
flowchart TD
  P[MIRROR authorization and validation] --> A[One local attempt]
  A --> F[Existing original transport]
  F --> R[Original response and observation]
  A -->|Existing bounded offer| S[SHIELD independent validation]
  S -->|Validated Sanitized only| J[Bounded join by local token]
  R -.->|Eligible completion signal| J
  J -->|One nonblocking offer| Q[Volatile replay queue]
  Q --> W[One async consumer]
  W --> D[Revalidate policy and registrations]
  D --> L[Reserve unique attempt on isolated storage]
  L -->|Recheck authority and expiry| B[Single sandbox GET]
  B --> M[Bounded metadata only]
```

All ECHO hooks are optional, exception-contained, bounded synchronous offers with no I/O or await. Neither original forwarding nor SHIELD drain waits for replay. Original observations and SHIELD counters remain independent. A consumer failure disables replay and leaves both predecessors running.

1. At admission an active local grant can allocate one slot for an exact opted-in route. Bind an internal opaque token to the proxy-generated UUIDv4, run ID, source binding, method, template, policy revision, monotonic birth time and generation. Never retain Request, raw Candidate, parsed JSON, headers, concrete path, query values or response. Associate the token outside the Stage 4 envelope.
2. A successful SHIELD output may fill only that pre-existing slot. Call validate_output with the pinned policy. Require exact frozen Sanitized type, route and correlation, depth ≤8, width ≤32, nodes ≤128 and encoded size ≤64 KiB. Require GET, no media, no body and empty query fields. Also check **no original query** at admission since sanitization can erase it. Discard unknown, stale, ambiguous or superseded objects. Reduce to typed route metadata immediately.
3. Require a second signal after successful final ASGI body send for an approved, fully buffered **200** response with no observed cancellation, disconnect, timeout or validation error. Use a Starlette post-body signal with no I/O on the proxy response. It never inspects content or overrides an existing callback. This means local completion only. Abort invalidates the slot. Either half may arrive first. A missing half expires. Reject late, unsolicited and duplicate signals.
4. Atomically consume a matched slot before one put_nowait. Drop the new job on full. The immutable job contains run UUID (also the generation), original UUID, admission time and the exact frozen bodyless Sanitized projection. Its fixed route metadata and the pinned grant supply profile keys and revision. Expiry is derived from admission and run limits. Recheck job identity and independently validate the empty GET projection against current policy before dispatch. Never accept a caller-supplied URL, callback, header or serialized body.
5. Require independently reviewed, side-effect-free **reads** at both ends. Deny even GETs that mutate state, trigger exports, call external providers or need credentials. Reject every other method including HEAD, POST, PUT, PATCH and DELETE. Both a confirmed booking and an uncertain POST yield zero replays. Preserve the original unknown-outcome header and single send. No reconciliation or compensating operation.

## Independent authorization

Use a startup-only, versioned operator manifest capped at 16 KiB, one pair and one exact route per grant (within eight pairs and 32 routes overall). Reject duplicate keys, overlapping templates, wildcard permissions, conflicting IDs or ambiguous paths as a whole. Missing or invalid settings disable ECHO with fixed reason codes. Require a short-lived local grant naming the exact revision, isolated dataset, time window, rate and count budget. No activation by inbound headers or registry rows alone.

| Check | Required before each send |
|---|---|
| Source | Development/test process only. Fresh active development registration still passes Stage 3 authorization for original pinned ID, origin and base path. Exact SHIELD revision and run grant still active. |
| Sandbox | Separate active sandbox registration with distinct ID, literal origin and canonical base path matching independent approval. Never route through original authorization or derive a destination from source inputs. |
| Network | Only explicit HTTP loopback bindings on 127.0.0.1. Reserve 9002 for one approved fixture and propose 9300–9399 for individually reviewed adapters. No blanket port permission. Exclude originals including 9001 and 9200–9299, dependencies, proxy, admin, metadata and storage. |
| Request | Precompiled literal path or typed placeholder from a fixed sandbox fixture table. Reject missing mappings, traversal, encodings, userinfo, DNS, aliases, alternate numeric forms, extra slashes, fragments and absolute URLs. Compare assembled scheme, authority and raw path to the pinned target. |
| Isolation | Check grant expiry, revocation, process liveness and pinned loopback peer. Stop on detected drift. |

### Windows isolation without Docker

- **Automated per send.** Validate the fresh source and sandbox rows, pinned origin, route, revision, generation, age, replay ID, rate and confirmed reservation. Connect only to the literal IPv4 endpoint. Check peer and process lifetime before emitting any request bytes. No DNS, proxy, redirects, connection reuse or ambient credentials.
- **Automated at run start.** A trusted local supervisor checks exclusive loopback listeners and owning PIDs with the Windows TCP owner table, inspects process bindings, probes fixture readiness outside measured traffic and records the approved PID. Verify database identity and lease before admission. For in-process test adapters verify the actual bound socket and ownership. Repeat with a new grant after restart.
- **Operator attestations.** Require positive run-specific evidence for synthetic state, safe reads, blocked external effects and constrained downstream egress. Record those assertions and fixture identity in the grant. Review application routes, config, database separation and stub implementations, including all downstream calls. Use service-account and outbound firewall isolation where available. No Docker or machine firewall edits. The application enforces its own egress. It cannot establish OS-wide isolation, authenticate a hostile local listener, detect every PID reuse race or guarantee the behavior of compromised fixture code. For trusted local tests use audited fixed read paths with no external call capability. Deny if evidence is absent.

For example, a reviewed GET template `/catalog/items/{id}` maps to a fixed sandbox item `/fixture/items/7`. No original placeholder value participates. Keep mappings declarative outside core routing. Use an independent async transport with one connection, no environment proxies, redirects, retries, cookies, cached authentication or automatic decompression. Generate canonical Host, fixed Accept and identity encoding, the verified correlation UUID and a new replay UUID. Exclude Authorization, Cookie, trace baggage and caller IDs. Prevent loops by topology and deny replay-marked requests for ECHO.

Loopback plus a registration cannot authenticate a service. Require trusted local supervision and exclusive port ownership for the duration of a run. If rebinding or downstream isolation cannot be controlled, disable replay. Host compromise, hostile local operators or remote targets require separately reviewed authentication and isolation.

## Resource limits and failure handling

Approved ceilings. All Stage 3 and 4 limits remain unchanged.

| Resource | Bound and behavior |
|---|---|
| Run | One active process and generation, ≤15 minutes or 5,000 sends, whichever comes first. Hard 10 sends/s with burst one. Drop excess admissions based on monotonic admission times. Space actual sends again if completions bunch. Never catch up with a burst. |
| Join | 64 slots, ≤1 KiB encoded metadata each, two seconds from admission including both signals and waiting. Bounded expiry sweep and explicit abort cleanup. Slow originals can forfeit replay. |
| Queue | FIFO 16 waiting plus one active, ≤1 KiB per job. At 10/s a full queue represents 1.6 seconds of nominal work. Recheck age on dequeue and before sending. No spill or producer wait. |
| Consumer | One cooperative async task. Separate transport and one database slot independent of original admission, registry limiter and writer. Bound SQL to an approved off-loop adapter with one outstanding operation, isolated pool of one, no overflow. No new service. |
| Attempt | One second total from dequeue including authorization and reservation, clamped to remaining age. 100 ms per warm database operation (Batch 1 maximum 8.33 ms, contended lock failed closed in 57.11 ms), ≤200 ms connect and ≤500 ms response, all subject to remaining budget. Reject on insufficient time. |
| Response | Headers ≤8 KiB including the status line and terminator and ≤32 fields. Body ≤64 KiB. Reject redirects, conflicting framing and unexpected encodings. Check length and count streamed raw bytes up to 64 KiB. Close on excess, discard chunks immediately. A dedicated HTTP/1.1 reader bounds reads before parsing, counts fields before normalization and requires a single canonical Content-Length. Reject chunking, compression, oversized lines and malformed framing. Exercise exact and plus-one boundaries including fragmentation. Kernel and stream buffers are separate from logical parser limits. |
| Stop | Revoke grant and stop admission first. Clear slots and queue, cancel active I/O and close resources within one second cooperatively. Keep unresolved reservations terminal for dispatch. |

Use monotonic deadlines, server statement and lock limits and driver timeouts. Cancelling an await cannot guarantee a stopped blocking call. Hold its slot until completion, suppress late sends by generation and disable the run on overrun. No detached per-request tasks. Measure synchronous validation time, object overhead, parser allocations and buffers separately from encoded limits.

## Persistence, correlation and duplicate prevention

Use a reversible Alembic revision tested only on isolated PostgreSQL during implementation. Existing RegisteredAPI schemas expose development, staging and production. Add a distinct sandbox value for create/update with strict canonical validation. Preserve original destination authorization. Reject downgrade while sandbox registrations or retained evidence depend on it.

| Relation | Minimal fields and constraints |
|---|---|
| replay_runs | Generated run UUID primary key, distinct source and sandbox registration FKs with restricted deletion, immutable profile and policy revisions, dataset key, start, expiry, stop time, budget and checked state. One active lease. |
| replay_attempts | Generated replay UUID primary key, run FK, original UUID, route key, GET only, timestamps, queue and transport duration, nullable numeric status, terminal class and fixed reason. Unique original UUID across runs. Restrict ranges, transitions and deletion during retention. |

Use one pre-warmed dedicated connection to the **same isolated database and schema** as the registry. Verify identity, schema revision and both bindings before admission. Use a single off-loop DB lane, no sharing with original telemetry. Benchmark cold open separately from warm reservation, recheck and terminal writes under contention in Batch 1. Select the database timeout from those results before integration. Enforce lock and statement timeouts and a wall-clock deadline. A timed-out call retains the lane until the driver returns. Quarantine it, never use its late result to authorize a send and close on its owning lane. Stop on ambiguity. Persist the reservation initially as unknown so a lost commit reply, crash or failed final update cannot enable retry. A lost uncommitted reservation can only be counted locally if storage is unavailable.

Keep Experiment's required fault fields and TelemetryMetric source constraints intact. This separate experiment ledger supports PULSE analysis. No raw endpoint values or durable job queue. No distributed transaction with original telemetry. Link by proxy UUID where an original row exists. Report missing joins. Keep sandbox traces distinct with safe links only when supported, otherwise claim UUID correlation alone. Verify template names and fixed events across client, server, dependency, access, application and SQL diagnostics.

1. Check grant, registrations and revision. Conditionally decrement a live lease with remaining budget and insert a unique original UUID tombstone and unknown attempt in one short transaction. Roll back the entire transaction on conflict. Confirm commit before dispatch. Deny on duplicate, unavailable storage or failed or uncertain commit. Never send before confirmed reservation.
2. Reconfirm grant, bindings, live registrations, budget reservation, rate and age immediately before one transport invocation. Serialize local revocation with dispatch. A denial after reservation consumes the unit. Never hold a transaction over network traffic. Require registration changes under a stopped run since external mutation can race the last check.
3. Record one terminal outcome. Timeout, crash, cancellation or persistence failure after possible dispatch means unknown. Halt admission on loss of auditability. Orphan reservations are unknown on recovery and never resent. Restart only with a new grant. No exactly-once delivery guarantee.
4. Reconcile allocated slots to aborted, expired, dropped and enqueued counts. Reconcile queue entries to pre-send exits, sends and outstanding work. Reconcile reservations to denied, terminal and unresolved. Track fixed reasons including ineligible, missing signal, invalid output, full, rate, duplicate, authorization, timeout and audit loss. Keep SHIELD and original writer losses separate.
5. Restrict access to experiment operators. Retain detailed closed-run records for seven days pending approved export and controlled removal. Keep a minimal unique UUID tombstone independently of detail expiry for the lifetime of this ledger. Never reissue grants or import jobs. No automatic purge. Destruction of the ledger ends this deduplication guarantee. No reconstruction or dispatch from records. Review trace retention before enabling any fixture.

## Threats and tests

| Threat | Required demonstration |
|---|---|
| Forgery and drift | Malformed manifest, duplicate keys, stale policy, swapped ID, disabled registration, production setting, tampered job and wrong UUID all yield zero sends. Try both signal orders, duplicate and late delivery. |
| Exfiltration or recursion | Trap forbidden destinations, malformed URL corpus, hostile proxy environment, redirect chains, poisoned headers and sandbox-to-proxy attempts. Assert exact wire method, path, authority and headers and zero unauthorized hops. |
| Side effects | Deny every write and unsafe GET including delayed committed POST with unknown result. Compare separate fixture state and stub counters. Prove zero production, booking, payment, mail and external calls. |
| Privacy | Seed distinct markers in identifiers, queries, headers, JSON and hostile responses. Inspect wire, logs, exceptions, span names, events and attributes, counters, persisted columns and discarded work. Zero unauthorized values. |
| Duplicate or missing evidence | Race duplicate reservations, simulate uncertain commits, restart, revoke between checks, disconnect, fail terminal updates and omit original records. Assert at most one send and no recovery replay. Rehearse migration up/down and restricted deletion. |
| Resource exhaustion | Independently hold queues, writer, registration, stream and dispatch. Test exact and plus-one sizes, slow trickle, cancellation and shutdown. Prove original completes while replay is held. Verify references, limits and counters. |

## Research protocol and final acceptance

Freeze versions, settings, seed, traffic plan, devices, timer mode and data before trials. Run a short ECHO-off Stage 4 regression only. Each latency-gated arm has at least 1,000 measured requests. Short live fixture runs establish functionality and utility only. Before live integration benchmark the ledger and bounded synchronous steps. Any synchronous ECHO step over 10 ms fails even once. Separately compare A (both off), B (SHIELD only) and C (both enabled) on identical plans. Require both C−B and C−A guardrails to expose incremental and cumulative costs. Rotate order over five matched blocks. Keep every trial and failed run.

- Use the owned demo and a second independent adapter. Repeat the Stage 3 live plan with eight warm-ups and 48 reads and report actual eligibility. Add a nominal run of 100 eligible reads at 5/s after ten warm-ups on a healthy local fixture with ≤50 ms service time. Half the rate budget and one request per 200 ms leave room for serial authorization and audit. Require successful nominal runs on both adapters. Report setup misses separately.
- Stress a synthetic replay-eligible GET with four clients, 20 warm-ups and five cycles of 200 reads. Include normal, slow, failed, saturated, stale, unauthorized, hostile response, audit failure and simultaneous queue pressure. Repeat Stage 4 JSON and size controls as ineligible traffic, with zero sandbox writes. Hold the consumer before rate checks to exercise full drops and release it for accounting.
- Preserve the original combined probe through SHIELD drain. Add a second timeline through ECHO drain including reservation and finalization. Same 5 ms cadence, CPU for both windows, client latency, throughput, p95/p99/max lag, peak and settled RSS, queue residence, eligibility, sends and delivery. Include empty waits. Assess observer sensitivity separately. Report linked span coverage, paired differences, ranges and per-trial breaches. Keep synthetic and live results separate. Shared hosts, storage contention, sparse tails, selection by drops and unmatched fixture content limit inference.

| Area | Proposed pass condition |
|---|---|
| Authorization and privacy | Zero forbidden sends, leaks, unapproved outputs, recursive replays, business side effects or persistent payloads. One violation stops the run. |
| Original behavior | Exact direct-response controls, correlation and single send. No change to deadline, cancellation, disconnect or uncertain-write outcomes. Original response independent of replay. |
| Replay utility | Each healthy nominal run delivers and records 100/100 eligible reads exactly once to the intended fixture. No duplicate in any arm. No delivery minimum during injected faults or overload. Every loss classified. |
| Latency and scheduling | Apply recurrence independently per metric, comparison and condition. Fail at ≥3/5 breaches of median increase ≥10% and ≥1 ms, p95 increase ≥15% and ≥2 ms, or p95 lag increase ≥2 ms in either combined window. Keep recurring >2 ms p95 trigger for projection and sanitization and apply it to synchronous handoff work. |
| Resources | Same recurrence for CPU increase ≥15 percentage points of one core, peak increase ≥32 MiB or five-cycle settled growth >5 MiB. Zero queue, age, rate, timeout or shutdown bound violations. Check lingering tasks and references independently. |
| Observability | Zero original telemetry loss under normal nonsaturated load. Added stress loss >1 percentage point in ≥3/5 pairs fails. Healthy audit joins complete. Injected audit failure prevents unreserved calls, records uncertainty where recoverable and halts admission. |
| Release | Full regression suites, isolated migration rehearsal, security review, individual measurements and limitations published. Verify and stop test database. Preserve primary and independent source. |

The original-service budget stays fixed because original traffic must never await experiments. The nominal run tests usefulness separately from intentional overload shedding. The additional drain probe detects costs displaced beyond the earlier window. A shorter window cannot override a combined failure.

## Authorized autonomous implementation batches

1. **Contracts, isolation and audit.** Finalize fixture ownership, egress evidence and retention. Implement strict optional configuration, independent authorization, migrations, atomic reservation and offline state tests. Exit with isolated schema rehearsal, denial corpus and concurrent uniqueness passing. No live dispatch.
2. **Handoff and execution.** Integrate bounded signals, lifecycle, transport and ledger in a default-off path. Use fake transports and traps before owned fixtures. Exercise shutdown, revocation, privacy, failure and independent queue pressure. Exit with exact wire and state assertions on both adapters.
3. **Evaluation and release.** Run paired trials, reconcile counters and traces, correct bounded defects and repeat affected gates plus the complete final matrix. Publish evidence and limitations. Keep replay off by default. No chaos work.

The owner authorized all three batches. Advance automatically when exit gates pass. Escalate trust-boundary, infrastructure, destructive, security or performance requirement changes or persistent blockers with measured alternatives. ECHO never generates writes. Stage 6 will need its own sandbox-only traffic driver for write scenarios and is outside this authorization.

## Verified implementation scope

See [acceptance](evidence/stage-5/completion.md), [database rehearsal](evidence/stage-5/batch-1.md), [supervisor contract and Windows checks](evidence/stage-5/batch-2.md) and [performance evidence](evidence/stage-5/evaluation.md). Activation is explicitly programmatic for one supervised fixture pair and one exact read. The grant asserts synthetic state, reviewed safe read and constrained downstream egress. These are operator assertions. Windows TCP owner checks independently verify the concrete listener and established server connection before the HTTP write. A TCP handshake is possible before the second check. Any uncertain application write is never retried.

The ledger uses a separate connection to shadowapm_stage3_test restricted to an isolated run schema. Startup verifies the revision, bindings and lease. Each reservation uses a single PostgreSQL statement, locking matching registrations, decrementing budget and inserting the uniqueness tombstone and initially unknown attempt atomically. A separate statement rechecks live bindings, reservation and lease. No automatic retention purge. A blocked driver is quarantined until cleanup, with no future use of its return value. Failure counters and shutdown outcomes remain local. There is no primary deployment.
