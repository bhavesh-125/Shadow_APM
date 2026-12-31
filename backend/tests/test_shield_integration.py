"""Task 4.7 synthetic ASGI integration. No live upstreams or exporters."""
import asyncio
import json
import sys
from contextlib import asynccontextmanager
from dataclasses import asdict
from time import perf_counter
from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import select
from starlette.requests import Request

from backend.app.models import TelemetryMetric
from backend.app.proxy.policy import Registration
from backend.app.routers import proxy
from backend.app.shield import worker
from backend.app.shield.contracts import LIMIT, Marker, Object
from backend.tests.test_observation_worker import registry
from backend.tests.test_shield_json import INTEGER, REMOVE
from backend.tests.test_shield_policy import booking, config, spec
from backend.tests.test_shield_worker import Paused, reconcile


GET = "/proxy/7/movies/874312"
POST = "/proxy/7/bookings"
BODY = b'{ "id": 782301, "token": "body-private" }'
JSON = {"content-type": "application/json"}
RULES = [spec(template="/movies/{movie_id}"), booking({"id": INTEGER, "token": REMOVE})]


@asynccontextmanager
async def harness(monkeypatch, settings=None, telemetry=False):
    app = FastAPI()
    app.include_router(proxy.router)
    state = app.state
    state.order = []
    state.sent = []
    state.queued = []
    state.entered = asyncio.Event()
    state.release = asyncio.Event()
    state.release.set()
    state.closed = asyncio.Event()
    state.failure = None
    state.denied = False
    settings = settings or config(json.dumps(RULES), telemetry_enabled=telemetry)
    monkeypatch.setattr(proxy, "settings", settings)

    async def lookup(api_id, *args):
        state.order.append("registry")
        origin = "http://127.0.0.1:9001" if api_id == 7 else "http://127.0.0.1:9201/catalog"
        return Registration(api_id, "development", origin, not state.denied)

    async def send(request):
        state.order.append("transport")
        state.sent.append(request)
        state.entered.set()
        try:
            if state.failure:
                raise state.failure
            await state.release.wait()
            return httpx.Response(201, headers={"etag": "fixture", "set-cookie": "ignored"},
                                  stream=httpx.ByteStream(b"original"))
        finally:
            state.closed.set()

    start = proxy.Attempt.start

    def record(attempt):
        start(attempt)
        state.order.append("start")

    monkeypatch.setattr(proxy.Attempt, "start", record)
    monkeypatch.setattr(proxy, "lookup_registration", lookup)
    async with proxy.lifespan(app):
        state.transport = httpx.MockTransport(send)
        if state.shield:
            put = state.shield.queue.put_nowait

            def observe(item):
                state.order.append("put")
                state.queued.append(item[1])
                put(item)

            monkeypatch.setattr(state.shield.queue, "put_nowait", observe)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url="http://test") as client:
            yield client, state
        if state.shield:
            reconcile(state.shield)


@pytest.mark.parametrize("post", [False, True])
def test_submission_order_and_fidelity(monkeypatch, post):
    async def run():
        async with harness(monkeypatch) as (client, state):
            state.release.clear()
            headers = {"x-api-key": "header-private", "baggage": "trace-private",
                       "x-correlation-id": "caller-private"}
            call = (client.post(POST, headers=headers | JSON, content=BODY) if post
                    else client.get(GET, headers=headers))
            pending = asyncio.create_task(call)
            try:
                await asyncio.wait_for(state.entered.wait(), 2)
                assert state.order == ["registry", "start", "put", "transport"]
                assert not pending.done()
                await asyncio.wait_for(state.shield.queue.join(), 1)
                assert state.shield.counts["success"] == 1
            finally:
                state.release.set()
            response = await pending
            assert response.status_code == 201 and response.content == b"original"
            assert response.headers["etag"] == "fixture" and "set-cookie" not in response.headers
            candidate, = state.queued
            outbound, = state.sent
            assert outbound.content == (BODY if post else b"")
            assert outbound.url.path == ("/bookings" if post else "/movies/874312")
            assert candidate.body == (Object((("id", Marker.REPLACE),)) if post else None)
            event = state.observations.latest
            uuid = UUID(response.headers["x-correlation-id"])
            assert uuid == candidate.metadata.correlation == event.correlation_id
            assert uuid == UUID(outbound.headers["x-correlation-id"])
            for marker in ("874312", "782301", "body-private", "header-private", "trace-private",
                           "caller-private", "127.0.0.1", "http://"):
                assert marker not in str(asdict(candidate)) + repr(candidate) + repr(event)
            assert state.shield.counts["attempted"] == 1

    asyncio.run(run())


def test_pre_submission_rejections(monkeypatch):
    async def run():
        async with harness(monkeypatch) as (client, state):
            state.denied = True
            assert (await client.get(GET)).status_code == 403
            assert (await client.post(POST, content=BODY, headers=JSON)).status_code == 403
            state.denied = False
            assert (await client.get("/proxy/8/movies")).status_code == 403
            assert (await client.get(GET, headers={"cookie": "private"})).status_code == 403
            for raw in (b"{", b'{"a":1,"a":2}', b"null"):
                assert (await client.post(POST, content=raw, headers=JSON)).status_code == 400
            oversized = BODY.ljust(1024 * 1024 + 1)
            assert (await client.post(POST, content=oversized, headers=JSON)).status_code == 413
            assert not state.sent
            assert (await client.get("/proxy/7/health")).status_code == 201
            assert (await client.get(GET, headers={"x-extra": "unknown"})).status_code == 201
            for raw in (b'{"id":1,"token":"a","secret":"b"}', BODY.ljust(LIMIT + 1),
                        BODY.ljust(1024 * 1024)):
                assert (await client.post(POST, content=raw, headers=JSON)).status_code == 201
                assert state.sent[-1].content == raw
            assert len(state.sent) == 5 and state.shield.counts["attempted"] == 0
            assert state.shield.counts["oversize"] == 2
            assert (await client.post(POST, content=BODY.ljust(LIMIT), headers=JSON)).status_code == 201
            assert state.shield.counts["attempted"] == 1

    asyncio.run(run())


@pytest.mark.parametrize("mode", ["disabled", "invalid", "development", "unavailable",
                                  "projection", "insertion", "submit", "consumer", "startup"])
def test_optional_failures(monkeypatch, mode, caplog):
    def fail(*args):
        raise RuntimeError("exception-private")

    async def run():
        settings = config("{" if mode == "invalid" else json.dumps(RULES),
                          "false" if mode == "disabled" else "true", telemetry_enabled=False)
        if mode == "development":
            settings.environment = "development"
            settings.shield_policies = json.dumps([dict(p, environment="development") for p in RULES])
        if mode == "startup":
            monkeypatch.setattr(proxy, "ShieldWorker", fail)
        async with harness(monkeypatch, settings) as (client, state):
            shield = state.shield
            if mode == "unavailable":
                await shield.stop()
            elif mode == "projection":
                monkeypatch.setattr(proxy, "project_validated", fail)
            elif mode == "insertion":
                monkeypatch.setattr(shield.queue, "put_nowait", fail)
            elif mode == "submit":
                monkeypatch.setattr(shield, "submit", fail)
            elif mode == "consumer":
                monkeypatch.setattr(worker, "sanitize", fail)
            response = await client.post(POST, content=BODY, headers=JSON)
            assert response.status_code == 201 and response.content == b"original"
            assert len(state.sent) == 1 and state.sent[0].content == BODY
            assert state.observations.counts["observed"] == 1
            if mode in ("disabled", "invalid", "startup"):
                assert shield is None
            else:
                await shield.queue.join()
                assert shield.counts["attempted"] == int(mode in ("insertion", "submit", "consumer"))
                assert shield.counts["submission_failure"] == int(mode in ("insertion", "submit"))
                assert shield.counts["success"] == 0
                assert "exception-private" not in str(shield.counts)
            assert "exception-private" not in caplog.text

    asyncio.run(run())


@pytest.mark.parametrize("immediate", [True, False])
def test_failed_or_timed_out_post(monkeypatch, immediate):
    async def run():
        async with harness(monkeypatch) as (client, state):
            if immediate:
                state.failure = httpx.WriteError("upstream-private")
            else:
                state.upstream_deadline = 0.03
                state.release.clear()
            response = await client.post(POST, headers=JSON, content=BODY)
            assert response.status_code == (502 if immediate else 504)
            assert response.headers["x-shadowapm-write-outcome"] == "unknown"
            assert state.order == ["registry", "start", "put", "transport"]
            assert state.shield.counts["accepted"] == 1 and state.closed.is_set()

    asyncio.run(run())


def test_saturation_independent_telemetry(monkeypatch, registry, writer_engine):
    monkeypatch.setattr(proxy, "create_writer_engine", lambda: writer_engine)
    monkeypatch.setattr(proxy, "ShieldWorker", lambda configuration: Paused(configuration, 1))

    async def run():
        async with harness(monkeypatch, telemetry=True) as (client, state):
            try:
                for _ in range(3):
                    assert (await client.get(GET)).status_code == 201
                    await asyncio.wait_for(state.shield.entered.wait(), 1)
                await asyncio.wait_for(state.worker.queue.join(), 5)
                assert state.worker.counts["persisted"] == 3
                assert len(state.sent) == state.shield.counts["attempted"] == 3
                assert state.shield.counts["full"] == 1
                assert state.shield.counts["accepted"] == 2
            finally:
                state.shield.release.set()
            await state.shield.queue.join()

    asyncio.run(run())
    with registry() as db:
        rows = db.scalars(select(TelemetryMetric)).all()
        assert len(rows) == 3 and all(row.endpoint == "/movies/{movie_id}" for row in rows)


def test_catalog_binding(monkeypatch):
    async def run():
        template = "/catalog/items/{item_id}"
        cfg = config(json.dumps([spec(api_id=8, template=template, query="one")]),
                     proxy_profiles=[dict(api_id=8, port=9201, base_path="/catalog",
                                          routes=[template], query_key="page")],
                     telemetry_enabled=False)
        async with harness(monkeypatch, cfg) as (client, state):
            response = await client.get("/proxy/8/catalog/items/57192?page=37")
            assert response.status_code == 201 and state.sent[0].url.query == b"page=37"
            candidate, = state.queued
            assert candidate.metadata.query.fields == (("page", 1),)
            assert candidate.metadata.route.template == template
            assert "57192" not in str(asdict(candidate))

    asyncio.run(run())


@pytest.mark.parametrize("phase", ["before", "after", "cancel", "stale"])
def test_dispatch_boundaries(monkeypatch, phase):
    async def run():
        async with harness(monkeypatch) as (client, state):
            if phase == "cancel":
                waiting = asyncio.Event()
                slots = []
                validate = proxy.validate_request

                async def observed(*args):
                    result = await validate(*args)
                    slots.append(args[-1])
                    return result

                async def blocked(*args):
                    waiting.set()
                    await asyncio.Event().wait()

                monkeypatch.setattr(proxy, "validate_request", observed)
                monkeypatch.setattr(proxy, "lookup_registration", blocked)
                task = asyncio.create_task(client.post(POST, content=BODY, headers=JSON))
                await asyncio.wait_for(waiting.wait(), 1)
                task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await task
                assert slots[0].value is None and not state.sent
            else:
                messages = [{"type": "http.request", "body": BODY}]

                async def receive():
                    if messages:
                        return messages.pop()
                    if phase == "after":
                        await state.entered.wait()
                    if phase == "stale":
                        state.shield.configuration = proxy.configure(proxy.settings)
                        await asyncio.Event().wait()
                    return {"type": "http.disconnect"}

                request = Request({
                    "type": "http", "app": client._transport.app, "method": "POST",
                    "path": POST, "raw_path": POST.encode(), "query_string": b"",
                    "headers": [(b"host", b"local"), (b"content-type", b"application/json"),
                                (b"content-length", str(len(BODY)).encode())],
                }, receive)
                if phase != "stale":
                    state.release.clear()
                response = await asyncio.wait_for(proxy.proxy(request), 1)
                if phase == "stale":
                    assert response.status_code == 201
                else:
                    assert response.status_code == 400 and state.closed.is_set()
                    assert response.headers["x-shadowapm-write-outcome"] == "unknown"
                assert len(state.sent) == 1
            assert state.shield.counts["attempted"] == int(phase == "after")
            assert len(state.queued) == int(phase == "after")

    asyncio.run(run())


def test_parse_lifetime(monkeypatch):
    async def run():
        async with harness(monkeypatch) as (client, state):
            validate = proxy.validate_request
            lookup = proxy.lookup_registration
            prepare = proxy._prepare
            slots, started, durations = [], {}, []
            blocked, release = asyncio.Event(), asyncio.Event()

            async def observed(*args):
                result = await validate(*args)
                slot = args[-1]
                slots.append(slot)
                started[id(slot)] = perf_counter()
                return result

            async def delayed(*args):
                if len(slots) == 8:
                    blocked.set()
                await release.wait()
                return await lookup(*args)

            def measure(*args):
                slot = args[-1]
                result = prepare(*args)
                durations.append((perf_counter() - started[id(slot)]) * 1000)
                return result

            monkeypatch.setattr(proxy, "validate_request", observed)
            monkeypatch.setattr(proxy, "lookup_registration", delayed)
            monkeypatch.setattr(proxy, "_prepare", measure)
            state.release.clear()
            # A removed array expands during the existing Stage 3 JSON decode.
            raw = (b'{"id":1,"token":[' + b"0," * 32750 + b"0]}").ljust(LIMIT)
            calls = [asyncio.create_task(client.post(POST, content=raw, headers=JSON))
                     for _ in range(8)]
            try:
                await asyncio.wait_for(blocked.wait(), 2)
                await asyncio.sleep(0.1)
                assert len(slots) == 8 and all(slot.value is not None for slot in slots)
                shallow = sum(sys.getsizeof(slot.value) + sys.getsizeof(slot.value["token"])
                              for slot in slots)
                release.set()
                await asyncio.wait_for(state.entered.wait(), 2)
                assert all(slot.value is None for slot in slots)
                assert len(durations) == 8 and min(durations) >= 100
                print("parse slots", len(slots), "container bytes", shallow,
                      "lifetime ms", round(min(durations), 2), round(max(durations), 2))
            finally:
                release.set()
                state.release.set()
                responses = await asyncio.gather(*calls)
            assert all(response.status_code == 201 for response in responses)
            assert all(request.content == raw for request in state.sent)
            assert len(state.sent) == state.shield.counts["accepted"] == 8
            assert all(c.body == Object((("id", Marker.REPLACE),)) for c in state.queued)

    asyncio.run(run())


def test_telemetry_refusal_and_consumer_exit(monkeypatch):
    def refuse(event):
        raise RuntimeError("writer-unavailable")

    async def run():
        async with harness(monkeypatch) as (client, state):
            state.observations.submit = refuse
            assert (await client.get(GET)).status_code == 201
            await state.shield.queue.join()
            assert state.shield.counts["success"] == 1
            assert state.observations.counts["build_failed"] == 1
            state.shield.task.cancel()
            await asyncio.gather(state.shield.task, return_exceptions=True)
            assert (await client.get(GET)).status_code == 201
            assert state.shield.counts["attempted"] == 1
            assert state.shield.counts["consumer_exit"] == 1
            assert len(state.sent) == 2

    asyncio.run(run())
