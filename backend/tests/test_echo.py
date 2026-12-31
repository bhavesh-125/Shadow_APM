"""Synthetic loopback fixtures. Never print request or response content."""
import asyncio
from contextlib import asynccontextmanager
from dataclasses import replace
import json
import os
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy.orm import sessionmaker

from backend.app.config import LocalProfile
from backend.app.echo import runtime, wire
from backend.app.main import app
from backend.app.routers import proxy
from backend.app.shield.contracts import Candidate, Metadata, Object, Sanitized
from backend.tests.shield_evaluation import endpoint, workload
from backend.tests.shield_gate import fixture as payload
from backend.tests.test_echo_ledger import binding, manifest, seed
from backend.tests.test_shield_policy import config, spec


HEAD = b"HTTP/1.1 200 OK\r\nContent-Length: "
OK = HEAD + b"2\r\n\r\n{}"


@pytest.mark.parametrize("raw", [
    HEAD+b"65537\r\n\r\n", HEAD+b"00\r\n\r\n", OK+b"junk", OK[:-1],
    HEAD+b"1\r\nContent-Length: 1\r\n\r\nx", HEAD+b"0\r\nTransfer-Encoding: chunked\r\n\r\n",
    HEAD+b"0\r\nContent-Encoding: gzip\r\n\r\n", OK.replace(b"200", b"302"),
    HEAD+b"0\r\n"+b"".join(f"X{i}: v\r\n".encode() for i in range(32))+b"\r\n",
    HEAD+b"0\r\nX: "+b"x"*8192+b"\r\n\r\n", b"HTTP/1.1 200 OK\r\n\r\n",
    HEAD+b"0\r\n Bad: folded\r\n\r\n", HEAD+b"0\r\nX: a\x00\r\n\r\n"
])
def test_parser_denies(raw):
    with pytest.raises(ValueError):
        asyncio.run(parse(raw))


async def parse(raw):
    async def read(n):
        nonlocal raw
        i = min(n, 97)
        chunk, raw = raw[:i], raw[i:]
        return chunk
    return await wire.receive(read, lambda fn, *args: fn(*args))


def test_exact():
    header = HEAD+b"65536\r\n"+b"".join(f"X{i}: v\r\n".encode() for i in range(30))+b"Pad: "
    data = header + b"x"*(8192-len(header)-4) + b"\r\n\r\n" + b"x"*65536
    assert asyncio.run(parse(data)) == 200
    with pytest.raises(ValueError):
        asyncio.run(parse(data.replace(b"Pad: ", b"Pad: x")))


@asynccontextmanager
async def fixture(port, records, handler):
    async def serve(reader, writer):
        try:
            request = await reader.readuntil(b"\r\n\r\n")
            records.append(request)
            writer.write(await handler())
            await writer.drain()
        except (asyncio.IncompleteReadError, OSError):
            pass
        finally:
            writer.close()
    async with await asyncio.start_server(serve, "127.0.0.1", port):
        yield


async def healthy():
    return OK


@asynccontextmanager
async def environment(engine, writer, patch, schema, arm="C", demo=False, live=False,
                      post=None, **changes):
    profile = LocalProfile(api_id=9, port=9237, base_path="/catalog",
                           routes=("/catalog/items/{item}",), query_key="page")
    rule = spec() if demo else spec(api_id=9, template=profile.routes[0])
    rules = [rule] + (workload(post) if post else [])
    cfg = config(json.dumps(rules), enabled="false" if arm == "A" else "true",
                 telemetry_enabled=True, proxy_profiles=(profile,))
    patch.setattr(proxy, "settings", cfg)
    patch.setattr(proxy, "SessionLocal", sessionmaker(engine))
    patch.setattr(proxy, "create_writer_engine", lambda: writer)
    options = {} if demo else dict(source=9, sandbox=10, port=9337, base="/fixture",
                                  template=profile.routes[0], path="/fixture/items/7")
    if arm == "C":
        startup = runtime.Startup(manifest(**(options | changes)), engine, schema)
        patch.setattr(app.state, "echo_startup", startup, raising=False)
    async with endpoint(live) as client:
        assert bool(app.state.echo) == (arm == "C"), app.state.echo_reason
        yield client, app.state


def register(engine):
    schema = seed(engine)
    with engine.begin() as db:
        db.exec_driver_sql("INSERT INTO registered_apis(id,name,base_url,environment) VALUES "
                           "(9,'Catalog','http://127.0.0.1:9237/catalog','development'),"
                           "(10,'Replica','http://127.0.0.1:9337/fixture','sandbox')")
    return schema


async def drain(state):
    if state.shield:
        await state.shield.queue.join()
    if state.echo:
        await state.echo.queue.join()
    await state.worker.queue.join()


PATH = "/proxy/9/catalog/items/654321"


def test_join_and_privacy(stage3_db, writer_engine, monkeypatch, caplog):
    schema = register(stage3_db)

    async def run():
        calls, copies = [], []
        async with fixture(9237, calls, healthy), fixture(9337, copies, healthy), environment(
            stage3_db, writer_engine, monkeypatch, schema
        ) as (client, state):
            echo = state.echo
            reply = await client.get(PATH, headers={"X-API-Key": "private-key-probe"})
            await drain(state)
            assert reply.content == b"{}" and len(calls) == len(copies) == 1, dict(echo.counts)
            uid = UUID(reply.headers["x-correlation-id"])
            rid = UUID(copies[0].split(b"X-Replay-ID: ")[1].split(b"\r")[0].decode())
            assert copies[0] == wire.request_bytes(echo.grant, uid, rid)
            assert b"654321" not in copies[0] and b"private-key-probe" not in copies[0]
            assert (await client.get(PATH+"?page=6")).status_code == 200
            assert (await client.get(PATH, headers={"X-Replay-ID": "incoming"})).status_code == 200
            assert (await client.post(PATH, json={})).status_code >= 400
            await drain(state)
            assert len(copies) == 1 and echo.counts["allocated"] == 1
            with stage3_db.begin() as c:
                row = c.exec_driver_sql("SELECT original_id,id,outcome,status FROM replay_attempts").one()
                assert tuple(row) == (uid, rid, "response", 200)
                c.exec_driver_sql("UPDATE registered_apis SET is_active=false WHERE id=10")
            await asyncio.sleep(.12)
            assert (await client.get(PATH)).status_code == 200
            await drain(state)
            assert len(copies) == 1 and echo.counts["audit_stop"] == 1
        assert "private-key-probe" not in caplog.text

    asyncio.run(run())


def test_signals_and_caps():
    async def run():
        g, cfg, policy = binding(manifest())
        shield = type("Ready", (), dict(ready=True, configuration=type("C", (), dict(policies=[policy]))))
        echo = runtime.Echo(g, policy, None, shield)
        echo.active, echo.task = True, asyncio.current_task()
        for index in range(19):
            uid = uuid4()
            meta = Metadata(policy.route, uid, None, Object(()))
            cand, out = Candidate(meta, None), Sanitized(meta, None)
            slot = echo.admit(cand)
            if index == 0:
                echo.output(cand, replace(out, body=Object(())))
                echo.complete(uid, slot)
                assert echo.queue.empty()
                continue
            if index % 2:
                echo.complete(uid, slot)
            echo.output(cand, out)
            echo.complete(uid, slot)
            echo.output(cand, out)
        assert echo.queue.qsize() == 16 and echo.counts["full"] == 2
        job = echo.queue.get_nowait()
        await echo.process(replace(job, run=uuid4()))
        echo.queue.task_done()
        assert echo.counts["denied"] == 1
        for _ in range(65):
            echo.admit(Candidate(replace(meta, correlation=uuid4()), None))
        assert len(echo.slots) == 64
        echo.revoke()
        assert not echo.pending and not echo.slots and echo.queue.empty()

    asyncio.run(run())

@pytest.mark.parametrize("mode", ["reserve", "final", "wire", "pause", "revoked", "redirect"])
def test_fault_boundaries(stage3_db, writer_engine, monkeypatch, mode):
    schema = register(stage3_db)

    async def run():
        calls, copies = [], []
        entered, release = asyncio.Event(), asyncio.Event()

        async def handler():
            entered.set()
            if mode == "wire":
                return HEAD+b"2\r\n\r\n?"
            if mode == "redirect":
                return OK.replace(b"200", b"302")
            if mode == "pause":
                await release.wait()
            return OK

        async with fixture(9237, calls, healthy), fixture(9337, copies, handler), environment(
            stage3_db, writer_engine, monkeypatch, schema
        ) as (client, state):
            echo = state.echo
            if mode in ("reserve", "final"):
                fn = echo.db.reserve

                def fail(*args):
                    if mode == "reserve":
                        assert fn(*args)  # Simulate loss of commit acknowledgement.
                    raise OSError("simulated")

                monkeypatch.setattr(echo.db, "reserve" if mode == "reserve" else "finish", fail)
            if mode == "revoked":
                echo.revoke()
            assert (await client.get(PATH)).content == b"{}"
            if mode == "pause":
                await asyncio.wait_for(entered.wait(), 2)
                assert (await client.get(PATH)).content == b"{}"
                release.set()
            await drain(state)
            assert len(copies) == (0 if mode in ("reserve", "revoked") else 1)
            if mode in ("reserve", "final", "wire", "redirect"):
                with stage3_db.connect() as db:
                    assert db.exec_driver_sql("SELECT outcome FROM replay_attempts").scalar_one() == "unknown"
                assert echo.counts["unknown"] == 1
            if mode in ("reserve", "final"):
                assert not echo.active

    asyncio.run(run())

@pytest.mark.parametrize("size", ["normal", "largest", "boundary"])
def test_sanitized_post_never_replayed(stage3_db, writer_engine, monkeypatch, size):
    schema = register(stage3_db)

    async def run():
        copies, sent = [], []
        async with fixture(9337, copies, healthy), environment(
            stage3_db, writer_engine, monkeypatch, schema, post=size
        ) as (client, state):
            _, body = payload(size)

            async def mock(request):
                assert request.content == body
                sent.append(request.method)
                if len(sent) == 2:
                    raise httpx.ReadTimeout("fixture")
                return httpx.Response(200, stream=httpx.ByteStream(b"ok"))

            monkeypatch.setattr(state.transport, "handle_async_request", mock)
            for code in (200, 504):
                response = await client.post("/proxy/7/bookings", content=body,
                                             headers={"content-type": "application/json"})
                assert response.status_code == code
                if code == 504:
                    assert response.headers["x-shadowapm-write-outcome"] == "unknown"
            await drain(state)
            assert sent == ["POST", "POST"] and state.shield.counts["success"] == 2
            assert not copies and not state.echo.counts["allocated"]

    asyncio.run(run())


def test_sandbox_registry(client):
    path = "/api-registry"
    data = dict(name="Local demo", environment="sandbox", base_url="http://127.0.0.1:9002")
    result = client.post(path, json=data)
    assert result.status_code == 201
    for url in ("http://127.0.0.1:9001", "http://localhost:9002", "https://example.invalid"):
        assert client.patch(path+"/"+str(result.json()["id"]), json={"base_url": url}).status_code == 422
        assert client.post(path, json=data | {"base_url": url}).status_code == 422


def test_refuse_wrong_listener_and_shutdown(stage3_db, writer_engine, monkeypatch):
    schema = register(stage3_db)

    async def run():
        calls, copies, entered = [], [], asyncio.Event()
        release = asyncio.Event()

        async def hang():
            entered.set()
            await release.wait()
            return OK

        async with fixture(9237, calls, healthy), fixture(9337, copies, hang):
            with pytest.raises(ValueError):
                wire.verify_owner(binding(manifest(port=9337, pid=1))[0])
            async with environment(stage3_db, writer_engine, monkeypatch, schema) as (client, state):
                assert (await client.get(PATH)).status_code == 200
                await asyncio.wait_for(entered.wait(), 2)
                echo = state.echo
                start = asyncio.get_running_loop().time()
            release.set()
            assert asyncio.get_running_loop().time()-start < 1
            assert not echo.slots and not echo.pending and echo.task.done()
            assert len(copies) == 1
            with stage3_db.connect() as db:
                assert db.exec_driver_sql("SELECT outcome FROM replay_attempts").scalar_one() == "unknown"

    asyncio.run(run())

@pytest.mark.parametrize("mode", ["disconnect", "cancel", "send_error", "non200", "deadline"])
def test_no_response_signal(stage3_db, writer_engine, monkeypatch, mode):
    schema = register(stage3_db)

    async def run():
        entered = asyncio.Event()
        block = asyncio.Event()
        copies = []

        async def transport(request):
            entered.set()
            if mode not in ("non200", "send_error"):
                await block.wait()
            return httpx.Response(503 if mode == "non200" else 200, stream=httpx.ByteStream(b"ok"))

        pending = True

        async def receive():
            nonlocal pending
            if pending:
                pending = False
                return {"type": "http.request", "body": b"", "more_body": False}
            await entered.wait()
            if mode != "disconnect":
                await block.wait()
            return {"type": "http.disconnect"}

        statuses = []

        async def send(message):
            if message["type"] == "http.response.start":
                statuses.append(message["status"])
            elif mode == "send_error":
                raise OSError("synthetic closure")

        async with fixture(9337, copies, healthy), environment(
            stage3_db, writer_engine, monkeypatch, schema
        ) as (_, state):
            monkeypatch.setattr(state.transport, "handle_async_request", transport)
            if mode == "deadline":
                state.upstream_deadline = .05
            task = asyncio.create_task(app({
                "type": "http", "method": "GET", "path": PATH, "raw_path": PATH.encode(),
                "headers": [(b"host", b"localhost")], "query_string": b"", "scheme": "http",
                "http_version": "1.1", "server": ("127.0.0.1", 8000),
            }, receive, send))
            await asyncio.wait_for(entered.wait(), 2)
            if mode == "cancel":
                task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await task
            elif mode == "send_error":
                with pytest.raises(OSError):
                    await task
            else:
                await task
                assert statuses == [{"deadline": 504, "non200": 503, "disconnect": 400}[mode]]
            await drain(state)
            assert state.echo.counts["allocated"] == 1
            assert not copies and not state.echo.counts["enqueued"]

    asyncio.run(run())


def test_revoked_after_confirm(stage3_db, writer_engine, monkeypatch):
    schema = register(stage3_db)

    async def run():
        copies = []
        async with fixture(9237, [], healthy), fixture(9337, copies, healthy), environment(
            stage3_db, writer_engine, monkeypatch, schema
        ) as (client, state):
            echo = state.echo
            call = echo.db.call

            async def revoke_before_write(fn, *args):
                result = await call(fn, *args)
                if fn == echo.db.confirm:
                    echo.revoke()
                return result

            monkeypatch.setattr(echo.db, "call", revoke_before_write)
            assert (await client.get(PATH)).content == b"{}"
            await drain(state)
            assert not copies and echo.counts["denied"] == 1
            with stage3_db.connect() as db:
                assert db.exec_driver_sql("SELECT outcome FROM replay_attempts").scalar_one() == "denied"

    asyncio.run(run())
