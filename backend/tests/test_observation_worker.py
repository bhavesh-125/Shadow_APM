import asyncio
from dataclasses import replace
from datetime import datetime, timezone
import socket
from threading import Event
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import event, select
from sqlalchemy.orm import Session, sessionmaker

from backend.app.config import Settings
from backend.app.models import RegisteredAPI, TelemetryMetric
from backend.app.proxy.observation import Observation
from backend.app.proxy.persistence import ObservationWorker
from backend.app.routers import proxy


def observation():
    return Observation(
        registered_api_id=7, correlation_id=uuid4(), endpoint="/health",
        duration_ms=3.5, recorded_at=datetime.now(timezone.utc),
        status_code=200, client_status_code=200, error_type=None,
    )


@pytest.fixture
def registry(stage3_db):
    factory = sessionmaker(stage3_db)
    with factory.begin() as db:
        db.add(RegisteredAPI(id=7, name="Original", base_url="http://127.0.0.1:9001"))
    return factory


@pytest.fixture
def barrier(writer_engine):
    entered, release = Event(), Event()

    @event.listens_for(writer_engine, "before_cursor_execute")
    def hold_insert(conn, cursor, statement, parameters, context, many):
        if statement.startswith("INSERT"):
            entered.set()
            if not release.wait(12):
                raise TimeoutError("test barrier expired")

    try:
        yield entered, release
    finally:
        release.set()


def test_bounded_fifo_and_drain(registry, writer_engine, barrier):
    entered, release = barrier
    events = [observation() for _ in range(102)]

    async def run():
        worker = ObservationWorker(writer_engine, ("/health",))
        try:
            worker.submit(events[0])
            assert await asyncio.to_thread(entered.wait, 5)
            for item in events[1:]:
                worker.submit(item)
            assert worker.queue.qsize() == worker.counts["peak_depth"] == 100
            assert worker.counts["attempted"] == 102
            assert worker.counts["enqueued"] == 101
            assert worker.counts["dropped_full"] == 1
        finally:
            release.set()
            await worker.stop()
        assert worker.counts["persisted"] == 101
        assert worker.counts["dequeued"] == 101
        assert worker.counts["queue_wait_ms"] > 0 and worker.counts["persisted_ms"] > 0
        assert not worker.ready and worker.queue.empty() and worker.task.done()
        worker.submit(events[-1])
        assert worker.counts["skipped"] == 1

    asyncio.run(run())
    with registry() as db:
        ids = db.scalars(select(TelemetryMetric.correlation_id).order_by(TelemetryMetric.id)).all()
        assert ids == [item.correlation_id for item in events[:-1]]


def test_expired_drain_distinguishes_pending_from_unknown(registry, writer_engine, barrier):
    entered, release = barrier
    disposed = Event()
    event.listen(writer_engine, "engine_disposed", lambda engine: disposed.set())

    async def run():
        worker = ObservationWorker(writer_engine, ("/health",))
        try:
            worker.submit(observation())
            assert await asyncio.to_thread(entered.wait, 5)
            worker.submit(observation())
            worker.submit(observation())
            await asyncio.wait_for(worker.stop(timeout=0.02), 1)
            assert worker.counts["shutdown_discarded"] == 2
            assert worker.counts["inflight_unknown"] == 1
            assert worker.queue.empty()
        finally:
            release.set()
        assert await asyncio.to_thread(disposed.wait, 5)

    asyncio.run(run())


def test_failed_worker_skips_and_releases(registry, writer_engine, monkeypatch):
    def crash(item):
        raise RuntimeError("worker fault")

    async def run():
        worker = ObservationWorker(writer_engine, ("/health",))
        monkeypatch.setattr(worker, "_write", crash)
        worker.submit(observation())
        worker.submit(observation())
        with pytest.raises(RuntimeError):
            await worker.task
        worker.submit(observation())
        await worker.stop()
        assert not worker.ready and worker.degraded
        for key in ("worker_exits", "worker_failed_item", "skipped", "shutdown_discarded"):
            assert worker.counts[key] == 1

    asyncio.run(run())


def test_rollback_and_privacy(registry, writer_engine):
    async def run():
        worker = ObservationWorker(writer_engine, ("/health",))
        worker.submit(replace(observation(), registered_api_id=999))
        worker.submit(replace(observation(), endpoint="/private?token=private-marker"))
        worker.submit(observation())
        await worker.stop()
        assert worker.counts["write_failed"] == 1
        assert worker.counts["invalid"] == 1
        assert worker.counts["persisted"] == 1
        assert not worker.degraded

    asyncio.run(run())
    with registry() as db:
        assert db.scalars(select(TelemetryMetric.endpoint)).all() == ["/health"]


def test_uncertain_acknowledgement_never_retries(registry, writer_engine, monkeypatch):
    item = observation()
    commit = Session.commit

    def lost_acknowledgement(session):
        commit(session)
        raise ConnectionError("simulated lost acknowledgement")

    async def run():
        worker = ObservationWorker(writer_engine, ("/health",))
        worker.submit(item)
        await worker.stop()
        assert worker.counts["commit_unknown"] == 1
        assert worker.counts["persisted"] == worker.counts["write_failed"] == 0

    with monkeypatch.context() as patch:
        patch.setattr(Session, "commit", lost_acknowledgement)
        asyncio.run(run())
    with registry() as db:
        assert db.scalars(select(TelemetryMetric.correlation_id)).all() == [item.correlation_id]


@pytest.fixture
def gateway(monkeypatch, writer_engine, registry):
    config = Settings(_env_file=None, environment="test", proxy_original_api_id=7,
                      telemetry_enabled=True, observation_capacity=2)
    monkeypatch.setattr(proxy, "settings", config)
    monkeypatch.setattr(proxy, "create_writer_engine", lambda: writer_engine)
    monkeypatch.setattr(proxy, "SessionLocal", registry)

    async def upstream(request):
        return httpx.Response(200, content=b"private-marker")

    monkeypatch.setattr(proxy, "create_transport", lambda: httpx.MockTransport(upstream))
    app = FastAPI()
    app.include_router(proxy.router)
    return app


async def request(client):
    result = await client.get("/proxy/7/movies/123", headers={"Accept": "private-marker"})
    assert result.status_code == 200 and result.content == b"private-marker"
    return result.headers["x-correlation-id"]


def test_concurrent_responses_before_insert(gateway, registry, barrier):
    entered, release = barrier

    async def run():
        async with gateway.router.lifespan_context(gateway):
            worker = gateway.state.worker
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=gateway),
                                         base_url="http://test") as client:
                try:
                    first = await asyncio.wait_for(request(client), 4)
                    assert await asyncio.to_thread(entered.wait, 4)
                    rest = await asyncio.wait_for(
                        asyncio.gather(*(request(client) for _ in range(6))), 4
                    )
                    assert len(set([first, *rest])) == 7
                    assert worker.counts["persisted"] == 0
                    assert worker.counts["dropped_full"] == 4
                    assert not release.is_set()
                finally:
                    release.set()
        assert worker.counts["persisted"] == 3

    asyncio.run(run())
    with registry() as db:
        rows = db.execute(select(TelemetryMetric.__table__)).mappings().all()
        assert len(rows) == 3 and "private-marker" not in repr(rows)
        assert all(row["endpoint"] == "/movies/{movie_id}" for row in rows)


def test_connection_refusal_then_recovery(gateway, writer_engine, registry):
    async def run():
        async with gateway.router.lifespan_context(gateway):
            worker = gateway.state.worker
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=gateway),
                                         base_url="http://test") as client:
                with socket.socket() as unused:
                    unused.bind(("127.0.0.1", 0))

                    def unavailable(dialect, record, args, params):
                        # Local bound, non-listening socket. Never touch the registry pool.
                        params["port"] = unused.getsockname()[1]

                    event.listen(writer_engine, "do_connect", unavailable)
                    original = writer_engine.dialect.create_connect_args(writer_engine.url)
                    try:
                        await request(client)
                        await asyncio.wait_for(worker.queue.join(), 6)
                        assert worker.degraded and worker.counts["write_failed"] == 1
                    finally:
                        event.remove(writer_engine, "do_connect", unavailable)

                def restore(dialect, record, args, params):
                    params["port"] = original[1]["port"]

                event.listen(writer_engine, "do_connect", restore)
                recovered = await request(client)
                await asyncio.wait_for(worker.queue.join(), 6)
                assert worker.ready and not worker.degraded
                assert worker.counts["persisted"] == 1 and worker.counts["attempted"] == 2
                return recovered

    expected = asyncio.run(run())
    with registry() as db:
        assert str(db.scalars(select(TelemetryMetric.correlation_id)).one()) == expected


def test_registry_refusal_fails_closed(gateway, stage3_db):
    async def exercise():
        async with gateway.router.lifespan_context(gateway):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=gateway),
                                         base_url="http://test") as client:
                with socket.socket() as unused:
                    unused.bind(("127.0.0.1", 0))
                    from backend.tests.stage3_cluster import connection_options, NAME
                    from sqlalchemy import create_engine
                    from sqlalchemy.pool import NullPool
                    import psycopg

                    def refused():
                        opts = connection_options()
                        opts["port"] = unused.getsockname()[1]
                        return psycopg.connect(dbname=NAME, **opts)

                    offline = create_engine("postgresql+psycopg://", creator=refused,
                                            poolclass=NullPool)
                    gateway.state.registry_session = sessionmaker(offline)
                    try:
                        response = await client.post("/proxy/7/bookings", json={})
                        assert response.status_code == 503
                        assert gateway.state.observations.counts["forwarded"] == 0
                        assert gateway.state.worker.counts["attempted"] == 0
                    finally:
                        offline.dispose()
                gateway.state.registry_session = sessionmaker(stage3_db)
                await request(client)

    asyncio.run(exercise())
    assert gateway.state.worker.counts["persisted"] == 1
