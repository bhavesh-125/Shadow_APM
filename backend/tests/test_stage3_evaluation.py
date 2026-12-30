"""Opt-in matched Windows evaluation. Only aggregate measurements are printed."""
import asyncio
import ctypes
import json
from math import ceil
import os
from pathlib import Path
from statistics import median
import subprocess
import tempfile
from threading import Event
import time
from uuid import UUID

import httpx
import pytest
from sqlalchemy import event, select
from sqlalchemy.orm import sessionmaker
import uvicorn

from backend.app.config import Settings
from backend.app.main import app
from backend.app.models import RegisteredAPI, TelemetryMetric
from backend.app.proxy.observation import Attempt
from backend.app.routers import proxy
from backend.tests.test_proxy_live import DEMO, ORIGIN, SERVERS


def working_set_mib():
    class Memory(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("faults", ctypes.c_uint32),
                    ("peak", ctypes.c_size_t), ("working_set", ctypes.c_size_t),
                    ("rest", ctypes.c_size_t * 6)]

    info = Memory()
    info.size = ctypes.sizeof(info)
    if not ctypes.windll.psapi.GetProcessMemoryInfo(
        ctypes.c_void_p(-1), ctypes.byref(info), info.size
    ):
        raise ctypes.WinError()
    return round(info.working_set / 1048576, 2)


@pytest.mark.skipif(not DEMO or os.getenv("SHADOWAPM_EVALUATE") != "1",
                    reason="explicit Stage 3 evaluation required")
def test_matched_workloads(stage3_db, writer_engine, monkeypatch):
    demo = Path(DEMO).resolve()
    run = Path(tempfile.mkdtemp(prefix="stage3-measure-"))
    python = demo / ".venv/Scripts/python.exe"
    plan = json.loads(subprocess.check_output([
        python, "-B", "-c",
        "import json,sys; sys.path.insert(0,sys.argv[1]); from scripts.traffic import build_plan; "
        "print(json.dumps(build_plan(17,56,read_only=True)))", demo,
    ], cwd=run))
    assert len(plan) == 56 and all(method == "GET" for method, path in plan)
    paths = [path for method, path in plan]
    factory = sessionmaker(stage3_db)
    with factory.begin() as db:
        db.add(RegisteredAPI(id=7, name="Original", base_url=ORIGIN))
    config = Settings(_env_file=None, environment="test", proxy_original_api_id=7,
                      telemetry_enabled=True, observation_capacity=8)
    monkeypatch.setattr(proxy, "settings", config)
    monkeypatch.setattr(proxy, "SessionLocal", factory)
    monkeypatch.setattr(proxy, "create_writer_engine", lambda: writer_engine)
    process = subprocess.Popen([python, "-B", "-c", SERVERS, demo], cwd=run)
    try:
        for _ in range(300):
            assert process.poll() is None
            if (run / "ready").exists():
                break
            time.sleep(0.1)
        assert (run / "ready").exists()
        asyncio.run(trials(paths, writer_engine, monkeypatch, factory))
    finally:
        (run / "stop").touch()
        process.wait(timeout=30)
    spans = (run / "data/traces/movie-app-original.jsonl").read_text().splitlines()
    ids = {UUID(s["attributes"]["shadowapm.correlation_id"]) for s in map(json.loads, spans)
           if "shadowapm.correlation_id" in s["attributes"]}
    with factory() as db:
        stored = db.scalars(select(TelemetryMetric.correlation_id)).all()
    assert len(stored) == len(set(stored)) and set(stored) <= ids
    print("TRACE_CHECK", len(stored), len(ids))


async def trials(paths, engine, monkeypatch, factory):
    modes = ["direct", "forward", "normal", "delayed", "saturated"]
    release = Event()
    phase = "warmup"

    @event.listens_for(engine, "before_cursor_execute")
    def slow_write(conn, cursor, sql, params, context, many):
        if sql.startswith("INSERT"):
            if phase == "delayed":
                time.sleep(0.020)
            elif phase == "saturated" and not release.wait(30):
                raise TimeoutError("barrier expired")

    server = uvicorn.Server(uvicorn.Config(
        app, host="127.0.0.1", port=0, log_config=None, proxy_headers=False, access_log=False
    ))
    task = asyncio.create_task(server.serve())
    try:
        async with asyncio.timeout(15):
            while not server.started:
                assert not task.done()
                await asyncio.sleep(0.05)
        port = server.servers[0].sockets[0].getsockname()[1]
        prefix = f"http://127.0.0.1:{port}/proxy/7"
        worker = app.state.worker
        async with httpx.AsyncClient(trust_env=False) as client:
            reference = {}
            for path in sorted(set(paths)):
                reply = await client.get(ORIGIN + path)
                assert reply.status_code == 200
                reference[path] = (reply.content, reply.headers["content-type"])
            for trial in range(3):
                for mode in modes[trial:] + modes[:trial]:
                    base = ORIGIN if mode == "direct" else prefix
                    # Fixed capacity across all trials, including the delayed run.
                    with monkeypatch.context() as patch:
                        if mode == "forward":
                            patch.setattr(Attempt, "finish", lambda self, error: None)
                        phase = "warmup"
                        for path in paths[:8]:
                            assert (await client.get(base + path)).status_code == 200
                        await asyncio.wait_for(worker.queue.join(), 10)
                        worker.counts.clear()
                        phase = mode
                        release.clear()
                        timings = []
                        ids = set()
                        cpu = time.process_time()
                        start = time.perf_counter()
                        for path in paths[8:]:
                            begin = time.perf_counter()
                            result = await client.get(base + path)
                            timings.append(1000 * (time.perf_counter() - begin))
                            assert result.status_code == 200
                            assert (result.content, result.headers["content-type"]) == reference[path]
                            if mode != "direct":
                                ids.add(UUID(result.headers["x-correlation-id"]))
                        elapsed = time.perf_counter() - start
                        cpu_ms = (time.process_time() - cpu) * 1000
                        memory = working_set_mib()
                        release.set()
                        await asyncio.wait_for(worker.queue.join(), 15)
                        counts = worker.counts
                        assert counts["write_failed"] == counts["commit_unknown"] == 0
                        assert counts["persisted"] + counts["dropped_full"] == (
                            0 if mode in ("direct", "forward") else 48)
                        with factory() as db:
                            saved = db.scalars(select(TelemetryMetric.correlation_id).where(
                                TelemetryMetric.correlation_id.in_(ids))).all()
                        assert len(saved) == counts["persisted"]
                        print("MEASURE", json.dumps(dict(
                            trial=trial + 1, mode=mode, n=len(timings), errors=0,
                            median_ms=round(median(timings), 3),
                            p95_ms=round(sorted(timings)[ceil(.95 * len(timings)) - 1], 3),
                            rps=round(len(timings) / elapsed, 2), cpu_ms=round(cpu_ms, 2),
                            rss_mib=memory, peak=counts["peak_depth"], saved=len(saved),
                            drops=counts["dropped_full"], unknown=counts["commit_unknown"],
                        )))
    finally:
        release.set()
        server.should_exit = True
        await task
