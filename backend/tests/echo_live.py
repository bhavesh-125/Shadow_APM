"""Opt-in read-only utility and trace checks on supervised local instances.

PYTEST_DONT_REWRITE
"""
import asyncio
from contextlib import AsyncExitStack
import hashlib
import json
import os
from pathlib import Path
from time import perf_counter
from uuid import UUID, uuid4

import httpx
import pytest

from backend.tests.shield_final import workload
from backend.tests.test_echo import PATH, environment, fixture, healthy, register, drain
from backend.tests.test_proxy_live import DEMO


@pytest.mark.parametrize("demo", [False, True])
def test_utility(stage3_db, writer_engine, monkeypatch, demo, caplog):
    schema = register(stage3_db)
    marker = "probe-" + uuid4().hex
    source, copies = [], []

    async def run():
        pid = os.getpid()
        root = Path(DEMO)/"data"
        async with AsyncExitStack() as stack:
            if demo:
                pid = int(os.environ["ECHO_SANDBOX_PID"])
                files = [root/"traces"/f"movie-app-{k}.jsonl" for k in ("original", "sandbox")]
                offsets = [p.stat().st_size for p in files]
                dbs = [root/f"{k}-{m}.db" for k in ("original", "sandbox") for m in ("app", "deps")]
                def snapshot():
                    return [hashlib.sha256(p.read_bytes()).digest() for p in dbs]
                before = snapshot()
                plan = await workload()
                async with httpx.AsyncClient(trust_env=False) as control:
                    for i, name in enumerate(("original", "sandbox")):
                        for port in (9001+i, 9101+i):
                            res = await control.get(f"http://127.0.0.1:{port}/health")
                            assert res.json() == {"status": "ok", "instance": name}
                    body = (await control.get("http://127.0.0.1:9001/movies")).content
                    # Check the actual reviewed read, not just the health handler.
                    assert (await control.get("http://127.0.0.1:9002/movies")).status_code == 200
            else:
                await stack.enter_async_context(fixture(9237, source, healthy))
                await stack.enter_async_context(fixture(9337, copies, healthy))
                body = b"{}"
            client, state = await stack.enter_async_context(environment(
                stage3_db, writer_engine, monkeypatch, schema, demo=demo, live=True, pid=pid))
            echo = state.echo
            plan_ids = set()
            if demo:
                for path in plan["paths"]:
                    reply = await client.get("/proxy/7"+path)
                    assert reply.status_code == 200
                    assert (reply.content, reply.headers["content-type"]) == plan["reference"][path]
                    if path == "/movies":
                        plan_ids.add(reply.headers["x-correlation-id"])
                await drain(state)
                print("LIVE_PLAN", len(plan["paths"]), len(plan_ids), dict(echo.counts), flush=True)
                await asyncio.sleep(.25)
            ids = []
            for _ in range(110):
                start = perf_counter()
                reply = await client.get("/proxy/7/movies" if demo else PATH,
                                         headers={"x-api-key": marker, "baggage": marker})
                assert reply.status_code == 200 and reply.content == body
                ids.append(reply.headers["x-correlation-id"])
                await asyncio.sleep(max(0, .2-(perf_counter()-start)))
            await drain(state)
            print("UTILITY", demo, dict(echo.counts), echo.maximum_ms, flush=True)
            assert len(set(ids)) == 110 and echo.maximum_ms <= 10
            with stage3_db.connect() as conn:
                rows = conn.exec_driver_sql(
                    "SELECT a.original_id,a.status,a.outcome,t.correlation_id FROM replay_attempts a "
                    "LEFT JOIN telemetry_metrics t ON t.correlation_id=a.original_id").all()
                assert marker not in str(rows)
                successful = {str(uid) for uid, status, result, cid in rows
                              if status == 200 and result == "response" and uid == cid}
                assert set(ids) <= successful
                assert successful <= set(ids) | plan_ids and len(rows) == len(successful)
            assert state.worker.counts["dropped_full"] == 0
            if demo:
                await asyncio.sleep(6)
                assert before == snapshot()
                links = []
                for f, offset in zip(files, offsets):
                    with f.open("rb") as src:
                        src.seek(offset)
                        text = src.read().decode()
                    assert marker not in text
                    spans = [json.loads(line) for line in text.splitlines()]
                    servers = [s for s in spans if s["kind"] == "SpanKind.SERVER"
                               and s["attributes"].get("shadowapm.correlation_id") in ids]
                    assert len(servers) == 110
                    assert all(s["name"] == "GET /movies" and s["attributes"]["http.status_code"] == 200
                               for s in servers)
                    links.append({s["attributes"]["shadowapm.correlation_id"]: s["context"]["trace_id"]
                                  for s in servers})
                assert all(links[0][uid] != links[1][uid] for uid in ids)
            else:
                assert len(source) == len(copies) == 110
                for uid, request in zip(ids, copies):
                    assert request.startswith(b"GET /fixture/items/7 HTTP/1.1\r\n")
                    assert uid.encode() in request and marker.encode() not in request
            assert marker not in caplog.text

    asyncio.run(run())
