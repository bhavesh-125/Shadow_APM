# Handoff, wire and local isolation

## Activation and trust boundary

No HTTP activation. A trusted supervisor supplies backend.app.echo.runtime.Startup on app.state.echo_startup before entering the proxy lifespan. Use a fresh UUIDv4 run, exact SHIELD revision, synthetic dataset and route keys, source/sandbox registration IDs, exact reviewed template, literal target path, base, port, approved PID, duration, budget and all three positive attestations. The manifest is held in memory with suppressed repr. The supervisor must use the same verified isolated registry database and schema for the proxy session factory, telemetry writer and Startup engine. The test composition is in [environment](../../../backend/tests/test_echo.py). No default startup grant or primary migration. An absent grant or failed initialization leaves original forwarding available. The scope is one supervisor, one active run and one approved route.

Startup checks Windows IP Helper's IPv4 TCP owner table and the isolated database and grant. The replay connection is prewarmed using a separate recreation of the verified engine pool, with one checkout and one dedicated DB worker. There are no registry pool checkouts per replay. Measured startup on this path was 56.95 ms in the final targeted run. The actual registry is read again on each reservation and just before the write. The transfer uses an unconnected fresh literal IPv4 socket, a 200 ms connect bound and a connected-peer check. Before writing, the worker checks the listener and the server's established connection to the exact client port against the pinned PID. A connect is possible before this last check. No HTTP bytes are sent before confirmed commit, authorization and ownership checks. A single nonblocking send with no reconnect or partial-write recovery prevents retransmission by ECHO. Successful local dispatch does not establish receipt.

Original authorization, response handling and SHIELD independent checks remain in place. The slot object acts as an opaque capability. Only a validated immutable bodyless query-free GET output can be retained. The second signal uses Starlette's post-body background callback, which performs only a synchronous local offer. Failed body sends cannot signal completion. Original errors abort or expire the slot. Reservation or audit uncertainty disarms the consumer. Storage initially records unknown. A lost commit acknowledgment cannot cause a retry. If nothing reached storage, only a volatile counter is available. A closed run cannot dispatch again.

## Local evidence

- MovieBookingAPI original and sandbox used separate application and dependency files and loopback ports 9001/9101 and 9002/9102. The approved /movies handler reads a fixed local SELECT without downstream calls. Reviewed the owned service startup, instance health, handler and dependencies. Digests of all four SQLite main files were unchanged across the final live test. The second adapter used listeners on 9237 and 9337 in the test process. Its fixed handler returns a constant response without egress. A dynamic catalog ID is mapped to a constant fixture item. No request values select the destination.
- Operator assertions cover the reviewed fixture code, synthetic data and absence of external side effects for those specific reads. No Docker, firewall edits, separate OS security principals or kernel-level egress sandbox. A compromised process, administrator or replacement of an approved listener outside supervision is outside the claim. These tests cannot justify attaching an arbitrary service.
- Parser tests covered a fragmented response at exactly 8,192 header bytes, 32 fields and 65,536 body bytes, plus excesses, truncation, ambiguous lengths, transfer encoding, folded lines, redirects and controls. The reader bounds header accumulation before parsing, counts fields before splitting, consumes fixed-length body chunks and requires EOF. No general HTTP client fallback. Stream and OS buffers are separate costs.
- Synthetic headers, query values and the original dynamic ID were excluded. Checked exact rebuilt wire bytes, persisted UUID/status linkage, log markers, fresh trace exports, separate original/sandbox traces and no recursive replay of replay-marked requests. Only UUID correlation is claimed. The simple catalog adapter has no span exporter.

## Utility and failures

The first utility execution passed catalog and failed demo (53.48 s). Catalog delivered 110/110 including warm-ups. The mixed demo plan recorded one unknown at 506.24 ms. In the nominal series original request 130 across the combined plan took 136.76 ms and the next finished 67.26 ms later. The completion-time rate check shed that read. Overall demo counters were 122 allocated, 111 dispatches, 110 responses, one unknown and 11 rate drops. Read-only inspection of the isolated ledger and telemetry established the timing.

The corrected consumer drops excess admissions using original admission times and independently spaces actual sends by at least 100 ms within the attempt deadline. Added a direct check of the actual reviewed sandbox read before the plan. No change to thresholds, measurement count or nominal target of 5/s. Both utility runs passed in 54.96 s. After separating the connection checkout and adding the disconnect guard, the targeted set passed 51 checks in 63.46 s with one existing warning.

| Fixture | Warm-up | Delivered measured | Joined audit and telemetry | Maximum timed sync step |
|---|---|---|---|---|
| Catalog | 10/10 | 100/100 | 100/100 | 0.1614 ms |
| Movie list | 10/10 | 100/100 | 100/100 | 0.1549 ms |

The additional seed-17 plan matched all 56 direct responses including eight warm-ups. Twelve requests matched the approved movie-list route. Five dispatched, seven were rate limited. No original observation loss. Each nominal movie UUID matched a server span on each side, with distinct trace IDs. These short live runs test function and utility only.

```powershell
$env:SHADOWAPM_TEST_PG='stage3'
$env:SHADOWAPM_TEST_DEMO='D:\ShadowAPM_Demo_Apps\MovieBookingAPI'
$owner=(Get-NetTCPConnection -LocalPort 9002 -State Listen).OwningProcess
$proc=Get-CimInstance Win32_Process -Filter "ProcessId=$owner"
if($proc.CommandLine -notmatch 'uvicorn app.main:create_app --factory --host 127.0.0.1 --port 9002'){throw 'Unexpected sandbox'}
$env:ECHO_SANDBOX_PID="$owner"
.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short --show-capture=no -s backend/tests/test_echo.py backend/tests/test_echo_ledger.py backend/tests/echo_live.py
```
