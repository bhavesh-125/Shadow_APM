"""Opt-in local calibration and safe correlation of demo timings.

PYTEST_DONT_REWRITE
"""
import asyncio
from dataclasses import replace
from datetime import datetime
import json
from pathlib import Path
from statistics import fmean
from time import perf_counter
from uuid import uuid4

import httpx
from sqlalchemy import bindparam, select
from sqlalchemy.orm import Session

from backend.app.models import RegisteredAPI, TelemetryMetric
from backend.app.proxy.policy import Registration
from backend.app.schemas.telemetry_metric import OriginalMetricCreate
from backend.tests.shield_evaluation import arm, emit
from backend.tests.shield_final import workload
from backend.tests.shield_gate import percentile
from backend.tests.test_observation_worker import observation, registry
from backend.tests.test_proxy_live import DEMO


def test_storage_cost(registry, writer_engine):
    table = RegisteredAPI.__table__
    stmt = select(table.c.id, table.c.environment, table.c.base_url, table.c.is_active).where(
        table.c.id == bindparam("requested"))
    insert = TelemetryMetric.__table__.insert().inline()

    def lookup(core):
        with registry() as session:
            if core:
                record = Registration(*session.execute(stmt, {"requested": 7}).one())
            else:
                row = session.get(RegisteredAPI, 7)
                record = Registration(row.id, row.environment, row.base_url, row.is_active)
            assert record == Registration(7, "development", "http://127.0.0.1:9001", True)

    def write(core):
        metric = OriginalMetricCreate.model_validate(replace(observation(), correlation_id=uuid4()))
        with Session(writer_engine) as session:
            if core:
                session.execute(insert, metric.model_dump())
            else:
                session.add(TelemetryMetric(**metric.model_dump()))
                session.flush()
            session.commit()

    for operation in (lookup, write):
        for core in (False, True):
            operation(core)
        for trial in range(1, 6):
            for core in ([False, True] if trial % 2 else [True, False]):
                begin = perf_counter()
                for _ in range(100):
                    operation(core)
                emit("DB", trial=trial, core=core, operation=operation.__name__,
                     ms=(perf_counter() - begin) * 10)


def test_trace_attribution(registry, writer_engine, monkeypatch):
    trace = Path(DEMO) / "data/traces/movie-app-original.jsonl"
    offset = trace.stat().st_size
    groups = {}

    async def run():
        live = await workload()
        get = httpx.AsyncClient.get
        for i in range(2):
            for enabled in ([False, True] if i == 0 else [True, False]):
                times = []

                async def capture(*args, **kwargs):
                    start = perf_counter()
                    reply = await get(*args, **kwargs)
                    times.append((reply.headers["x-correlation-id"], (perf_counter() - start) * 1000))
                    return reply

                with monkeypatch.context() as patch:
                    patch.setattr(httpx.AsyncClient, "get", capture)
                    row = await arm(patch, registry, writer_engine, "delayed", enabled, **live)
                    assert row["writer"]["persisted"] == 48 and len(times) == 56
                    groups[i, enabled] = times[8:]
        await asyncio.sleep(6)

    asyncio.run(run())
    ids = {uid for group in groups.values() for uid, _ in group}
    spans = {}
    with trace.open("rb") as source:
        source.seek(offset)
        for line in source:
            span = json.loads(line)
            uid = span["attributes"].get("shadowapm.correlation_id")
            if uid in ids and span["kind"] == "SpanKind.SERVER":
                assert uid not in spans
                spans[uid] = (datetime.fromisoformat(span["end_time"]) -
                              datetime.fromisoformat(span["start_time"])).total_seconds() * 1000
    assert len(spans) == len(ids) == 192
    for (trial, enabled), group in groups.items():
        tail = sorted(group, key=lambda p: p[1])[-3:]
        emit("TRACE", trial=trial + 1, enabled=enabled, n=len(group),
             client95=percentile([v for _, v in group]), server95=percentile([spans[k] for k, _ in group]),
             client_tail=fmean(v for _, v in tail), server_tail=fmean(spans[k] for k, _ in tail))
