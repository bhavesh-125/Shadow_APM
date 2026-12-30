"""Opt-in original-only integration. Run with the external demo directory configured."""
import asyncio
import json
import os
import sqlite3
import time
from pathlib import Path
import subprocess
import tempfile
from threading import Event
from uuid import UUID

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker
from sqlalchemy import event as sql_event, select
import uvicorn

from backend.app.config import Settings
from backend.app.main import app
from backend.app.models.registered_api import RegisteredAPI
from backend.app.models.telemetry_metric import TelemetryMetric
from backend.app.routers import proxy


DEMO = os.getenv("SHADOWAPM_TEST_DEMO")
ORIGIN = "http://127.0.0.1:9001"
# Runs under the demo's own interpreter in a fresh directory. Both servers
# bind before readiness is signalled, so an existing listener cannot be used.
SERVERS = """
import asyncio, sys, uvicorn
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from app.main import create_app
from app.config import Settings
from deps.main import create_app as dependencies
from deps.config import Settings as DependencySettings

async def run():
    original = create_app(Settings(instance_name="original", db_path="data/app.db",
                                   deps_url="http://127.0.0.1:9101"))
    # Test-only response barrier after the demo has committed its transaction.
    async def controlled(scope, receive, send):
        async def respond(message):
            if message["type"] == "http.response.start" and Path("delay").exists():
                await asyncio.sleep(1.5)
            await send(message)
        await original(scope, receive, respond)

    deps = dependencies(DependencySettings(instance_name="original", db_path="data/deps.db"))
    servers = []
    for app, port in [(deps, 9101), (controlled, 9001)]:
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port,
                                access_log=False, log_level="warning", proxy_headers=False))
        server.config.load()
        server.lifespan = server.config.lifespan_class(server.config)
        await server.startup()
        assert not server.should_exit
        servers.append(server)
    Path("ready").touch()
    while not Path("stop").exists():
        await asyncio.sleep(0.05)
    for server in reversed(servers):
        await server.shutdown()

asyncio.run(run())
"""
CHECK = r"""
import re, sys
sys.path.insert(0, sys.argv[1])
from scripts.traffic import build_plan
from common.tracing import record_correlation
from unittest.mock import Mock
from uuid import uuid4
plan = build_plan(17, 100, read_only=True)
assert len(plan) == 100 and plan == build_plan(17, 100, read_only=True)
assert all(op == 'GET' and re.fullmatch(r'/movies(?:/[1-3])?|/shows(?:/[1-6]/seats)?', path)
           for op, path in plan)
assert len({re.sub('[0-9]', '#', path) for _, path in plan}) == 4
assert any(x[0] == 'BOOK' for x in build_plan(17, 100))
span = Mock()
value = str(uuid4()).encode()
for values in [[], [b'private'], [b'x'*36], [b'\xff'*36], [value, value]]:
    record_correlation(span, {'headers': [(b'x-correlation-id', v) for v in values]})
span.set_attribute.assert_not_called()
"""


@pytest.mark.skipif(not DEMO, reason="requires independent MovieBookingAPI")
@pytest.mark.parametrize("stalled", [False, True], ids=["normal", "blocked-writer"])
def test_original_only(monkeypatch, stage3_db, writer_engine, stalled):
    demo = Path(DEMO).resolve()
    python = demo / ".venv/Scripts/python.exe"
    run = Path(tempfile.mkdtemp(prefix="shadowapm-original-"))
    print("Isolated evidence directory", run)
    subprocess.run([python, "-B", "-c", CHECK, demo], cwd=run, check=True, timeout=30)
    factory = sessionmaker(stage3_db)
    with factory.begin() as db:
        db.add(RegisteredAPI(id=7, name="Original", base_url=ORIGIN))
    config = Settings(_env_file=None, environment="test", proxy_original_api_id=7,
                      telemetry_enabled=True, observation_capacity=2 if stalled else 100)
    entered, release = Event(), Event()
    if stalled:
        @sql_event.listens_for(writer_engine, "before_cursor_execute")
        def hold_insert(conn, cursor, statement, parameters, context, many):
            if statement.startswith("INSERT"):
                entered.set()
                if not release.wait(45):
                    raise TimeoutError("Live barrier expired")
    monkeypatch.setattr(proxy, "create_writer_engine", lambda: writer_engine)
    monkeypatch.setattr(proxy, "settings", config)
    process = subprocess.Popen([python, "-B", "-c", SERVERS, demo], cwd=run)
    try:
        events = asyncio.run(exercise(run, process, python, demo, factory, stalled, entered, release))
    finally:
        (run / "stop").touch()
        process.wait(timeout=30)
    assert process.returncode == 0
    traces = run / "data/traces"
    spans = [json.loads(line) for line in
             (traces / "movie-app-original.jsonl").read_text().splitlines()]
    servers = [s for s in spans if s["kind"] == "SpanKind.SERVER"]
    assert len(servers) == 42
    assert all(s["attributes"]["http.method"] == "GET" for s in servers)
    assert sum("shadowapm.correlation_id" in s["attributes"] for s in servers) == 21
    correlated = {
        s["attributes"]["shadowapm.correlation_id"]: s
        for s in servers if "shadowapm.correlation_id" in s["attributes"]
    }
    assert len(events) == len(correlated) == 21
    assert set(correlated) == {str(event.correlation_id) for event in events}
    expected = events[:3] if stalled else events
    with factory() as db:
        rows = db.scalars(select(TelemetryMetric)).all()
        assert len(rows) == len(expected)
        saved = {row.correlation_id: row for row in rows}
        for event in expected:
            row = saved[event.correlation_id]
            assert all(getattr(row, key) == value for key, value in vars(event).items())
    assert app.state.worker.counts["persisted"] == len(expected)
    assert app.state.worker.counts["dropped_full"] == 21 - len(expected)
    assert app.state.worker.task.done()
    dependency = [json.loads(line) for line in
                  (traces / "movie-deps-original.jsonl").read_text().splitlines()]
    seat = next(event for event in events if event.endpoint.endswith("/seats"))
    server = correlated[str(seat.correlation_id)]
    trace_id = server["context"]["trace_id"]
    assert any(s["context"]["trace_id"] == trace_id and s["kind"] == "SpanKind.CLIENT"
               for s in spans)
    assert any(s["context"]["trace_id"] == trace_id and s["kind"] == "SpanKind.SERVER"
               for s in dependency)


async def exercise(run, process, python, demo, factory, stalled, entered, release):
    async with asyncio.timeout(30):
        while not (run / "ready").exists():
            assert process.poll() is None
            await asyncio.sleep(0.05)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0,
                            log_config=None, proxy_headers=False))
    task = asyncio.create_task(server.serve())
    try:
        async with asyncio.timeout(10):
            while not server.started:
                assert not task.done()
                await asyncio.sleep(0.05)
        app.state.registry_session = factory
        events = []
        record = app.state.observations.record

        def collect(event):
            record(event)
            events.append(event)

        app.state.observations.record = collect
        port = server.servers[0].sockets[0].getsockname()[1]
        prefix = f"http://127.0.0.1:{port}/proxy/7"
        async with httpx.AsyncClient(trust_env=False) as client:
            for path in ("/health", "/movies", "/movies/1", "/shows", "/shows/1/seats"):
                direct = await client.get(ORIGIN + path)
                via = await client.get(prefix + path)
                assert direct.status_code == via.status_code == 200
                assert direct.content == via.content
                assert direct.headers["content-type"] == via.headers["content-type"]
                assert UUID(via.headers["x-correlation-id"]).version == 4
                assert events[-1].correlation_id == UUID(via.headers["x-correlation-id"])
                if stalled and path == "/health":
                    assert await asyncio.to_thread(entered.wait, 5)
        for base in (ORIGIN, prefix):
            result = await asyncio.to_thread(
                subprocess.run, [python, "-B", demo / "scripts/traffic.py", "--read-only",
                                 "--seed", "17", "--count", "16", "--rate", "20",
                                 "--base-url", base], cwd=run, capture_output=True,
                text=True, check=True, timeout=40,
            )
            assert result.stdout.strip() == "{200: 16}", result.stdout
        assert app.state.observations.counts == {"received": 21, "forwarded": 21, "observed": 21}
        if stalled:
            assert app.state.worker.counts["persisted"] == 0
            assert app.state.worker.counts["write_failed"] == 0
        return events
    finally:
        release.set()
        server.should_exit = True
        await task


@pytest.mark.skipif(not DEMO, reason="requires independent MovieBookingAPI")
def test_synthetic_writes(monkeypatch, stage3_db, writer_engine):
    demo = Path(DEMO).resolve()
    run = Path(tempfile.mkdtemp(prefix="stage3-synthetic-writes-"))
    factory = sessionmaker(stage3_db)
    with factory.begin() as db:
        db.add(RegisteredAPI(id=7, name="Original", base_url=ORIGIN))
    monkeypatch.setattr(proxy, "settings", Settings(
        _env_file=None, environment="test", proxy_original_api_id=7, telemetry_enabled=True))
    monkeypatch.setattr(proxy, "create_writer_engine", lambda: writer_engine)
    monkeypatch.setattr(proxy, "SessionLocal", factory)
    process = subprocess.Popen(
        [demo / ".venv/Scripts/python.exe", "-B", "-c", SERVERS, demo], cwd=run
    )
    try:
        for _ in range(300):
            assert process.poll() is None
            if (run / "ready").exists():
                break
            time.sleep(0.1)
        assert (run / "ready").exists()
        with TestClient(app) as client:
            booking = client.post("/proxy/7/bookings", json={"show_id": 1, "seats": [41]})
            assert booking.status_code == 201 and booking.json()["status"] == "pending_payment"
            ref = booking.json()["id"]
            payment = client.post("/proxy/7/payments",
                                  json={"booking_id": ref, "method": "test-ok"})
            assert payment.status_code == 200 and payment.json()["status"] == "confirmed"
            (run / "delay").touch()
            app.state.upstream_deadline = 0.6
            late = client.post("/proxy/7/bookings", json={"show_id": 2, "seats": [42]})
            assert late.status_code == 504
            assert late.headers["x-shadowapm-write-outcome"] == "unknown"
            assert app.state.observations.counts["forwarded"] == 3
        with sqlite3.connect(run / "data/app.db") as db:
            assert db.execute("SELECT show_id,status FROM bookings ORDER BY show_id").fetchall() == [
                (1, "confirmed"), (2, "pending_payment")]
        with sqlite3.connect(run / "data/deps.db") as db:
            assert db.execute("SELECT count(*) FROM payments").fetchone() == (1,)
    finally:
        (run / "stop").touch()
        process.wait(timeout=30)
    trace_file = run / "data/traces/movie-app-original.jsonl"
    spans = [json.loads(line) for line in trace_file.read_text().splitlines()]
    server = [s for s in spans if s["kind"] == "SpanKind.SERVER"]
    ids = [UUID(r.headers["x-correlation-id"]) for r in (booking, payment, late)]
    assert len(server) == 3 and len(set(ids)) == 3
    assert {UUID(s["attributes"]["shadowapm.correlation_id"]) for s in server} == set(ids)
    with factory() as db:
        rows = db.execute(select(TelemetryMetric.__table__).order_by(TelemetryMetric.id)).mappings().all()
        assert [r.correlation_id for r in rows] == ids
        assert [r.http_method for r in rows] == ["POST"] * 3
        assert [r.status_code for r in rows] == [201, 200, None]
        assert [r.client_status_code for r in rows] == [201, 200, 504]
        assert rows[-1].error_type == "overall_timeout"
        assert ref not in repr(rows) and "test-ok" not in repr(rows)
