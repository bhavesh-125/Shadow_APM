# Stage 4 acceptance record — Complete for controlled synthetic use

**All mandatory development gates passed in two complete post-correction runs.** Capture remains off by default. [Stage 5 architecture](../../STAGE_5_ECHO_BOX_DESIGN.md) awaits owner approval. No replay implementation or production authorization.

| Task | Status | Evidence |
|---|---|---|
| 4.1 Design | Accepted | [v1.1](../../STAGE_4_SHIELD_PII_DESIGN.md) |
| 4.2 Policy and contracts | Accepted offline | [Startup, bindings and safe configuration](batch-1.md) |
| 4.3 Source metadata | Accepted offline | [Headers, templates and queries](batch-1.md) |
| 4.4 JSON | Accepted offline | [Projection, replacements and bounds](batch-1.md) |
| 4.5 Independent validation | Accepted offline | [Corruption and failure tests](batch-1.md) |
| 4.6 Worker | Accepted after optimization | [Original failure](batch-2.md) and [repeat](task-4.6-reevaluation.md) |
| 4.7 Integration | Owner accepted within controlled synthetic scope | [Submission and forwarding](task-4.7.md) |
| 4.8 Live privacy | Owner accepted the corrected controlled synthetic scope | [Initial failure, rerun and cleanup](task-4.8.md) |
| 4.9 Evaluation | Passed after corrections | [Original stop](task-4.9.md), [investigation](task-4.9-investigation.md), [recorder](task-4.9-measurement.md), [failed matrix](task-4.9-final.md), [attribution](task-4.9-latency.md), [closure](task-4.9-closure.md) |

## Historical research record

The original controlled worker experiment exceeded the CPU trigger in 5/5 largest-valid, 4/5 artificial-boundary and 3/5 saturated pairs. Each matrix used four concurrent clients, 20 warm-ups and five cycles of 200 measured requests per arm, with five pairs per condition. The synthetic transport ran alongside actual isolated PostgreSQL telemetry. The largest candidate validation microbenchmark took 224.0 µs before and 5.5 µs after compiling immutable policy shapes and fixed encoded sizes. Generic variable-shape size counting could cost more.

The median paired CPU increase in points of one core fell from 24.29 to 0.66 for largest valid, 18.56 to 6.72 for artificial boundary and 18.83 to 6.96 for saturation. Largest-valid enabled telemetry losses fell from 1,042/5,000 to 0/5,000. Reduced synchronous work is consistent with less contention. Writer scheduling, database variability and the lack of original writer timing detail prevent a conclusive causal attribution.

These experiments predate proxy integration. The initial live privacy gate found a path marker in two exported attributes of one movie lookup. After the owner authorized a narrow demo tracing and logging correction, the unchanged gate and expanded checks passed. The small synthetic sample and the Catalog fixture's limited instrumentation cannot establish broader privacy rates.

In the original Task 4.9 run the integrated proxy sanitized 150/150 eligible seeded records and rejected 50/50 unknown-field records. All 720 measured GETs preserved responses and produced persisted observations. Delayed processing raised scheduling p95 by 2.238, 2.773 and 2.715 ms. The third breach triggered the approved stop. The probe includes post-response drain time. These results cannot identify a single cause or quantify forwarding-only lag.

Task 4.9C reduced the fixed GET validation chain from 105.201 to 12.807 µs median across five timing blocks and removed redundant yields on empty queues. The unchanged reference arm then completed all planned workloads. The [86 final trial rows](task-4.9-final-trials.csv) account for 61,400 measured responses and persisted observations. The seeded outcomes repeated. All five-cycle growth measurements stayed below 5 MiB. Delayed GET scheduling and client p95 each breached in 3/5 pairs. Injected failure stress also breached client p95 in 3/5. At that checkpoint Stage 4 remained open and Stage 5 was deferred.

## Final decision after 4.9D

The 4.9C stop above was superseded by autonomous corrective authorization. The configured local proxy requests higher Windows timer resolution during its lifespan. Fresh registry reads and validated single-row writes use SQLAlchemy Core. See [before/after results, all thresholds and accounting](task-4.9-closure.md), [full repeat output](task-4.9-closure-matrix.txt) and [verification commands](task-4.9-closure-commands.md).

| Mandatory check | Result |
|---|---|
| Privacy and fidelity | Passed. Per run 450 markers excluded, 150 exact projections and 50 whole-record denials. Original traffic preserved. |
| Forwarding and isolation | Passed. Single dispatch, deadlines, uncertain writes, disconnect, cancellation and independent failure checks. |
| Performance | Passed twice. No metric recurred in three of five comparisons under any condition, including combined lag, largest valid, artificial 64 KiB boundary, delay, saturation and injected failure. |
| Memory | Passed. Maximum five-cycle growth 2.67 and 2.83 MiB. Temporary parsed slots cleared. |
| Telemetry | Passed. 61,400/61,400 measured persisted per complete run. Full SHIELD queues intentionally shed copies. |
| Regression | Passed. 412 ShadowAPM, 21 independent demo, 169 focused SHIELD (overlapping), 36 targeted checks. |
| Safety | Verified isolated test database and stopped it. Primary revision unchanged. No configuration, demo source or migration needed for the correction. |

The first run's individual archive is partial after a session reset. The failed listener setup attempt is retained. The complete repeat used identical code and thresholds. Variability, timer availability, power cost and limited fixture coverage preclude a production claim.
