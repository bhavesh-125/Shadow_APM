import asyncio
import logging
from datetime import datetime, timezone
from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.proxy.forwarder import TIMEOUT, create_transport
from backend.app.proxy.policy import Registration, RegistryUnavailable
from backend.app.proxy.validation import RESPONSE_LIMIT
from backend.app.routers import proxy


class Stream(httpx.AsyncByteStream):
    def __init__(self, chunks, delay=0):
        self.chunks = chunks
        self.delay = delay
        self.closed = False

    async def __aiter__(self):
        for chunk in self.chunks:
            await asyncio.sleep(self.delay)
            if isinstance(chunk, Exception):
                raise chunk
            yield chunk

    async def aclose(self):
        self.closed = True


@pytest.fixture
def client_proxy(monkeypatch):
    app = FastAPI()
    app.include_router(proxy.router)
    config = Settings(_env_file=None, environment="test", proxy_original_api_id=7,
                      telemetry_enabled=False)
    monkeypatch.setattr(proxy, "settings", config)
    state = app.state
    state.origin = "http://127.0.0.1:9001"
    state.sent = []
    state.reply = httpx.Response(200, stream=Stream([b"ok"]))

    async def lookup(api_id, *args):
        if api_id == 1:
            return None
        if api_id == 2:
            raise RegistryUnavailable()
        return Registration(api_id, "development", state.origin, True)

    async def send(request):
        logging.getLogger("httpcore.http11").debug("Set-Cookie: private-cookie")
        state.sent.append(request)
        if isinstance(state.reply, Exception):
            raise state.reply
        return state.reply

    monkeypatch.setattr(proxy, "lookup_registration", lookup)
    with TestClient(app) as client:
        state.transport = httpx.MockTransport(send)
        yield client, state


@pytest.mark.parametrize("port", [9002, 9101, 9102, 8000, "9001@localhost", "9001/other"])
def test_no_send_on_mismatch(client_proxy, port):
    client, state = client_proxy
    state.origin = f"http://127.0.0.1:{port}"
    assert client.get("/proxy/7/health").status_code == 403
    assert not state.sent


@pytest.mark.parametrize("path,status", [
    ("1/health", 404), ("2/health", 503), ("8/health", 403),
    ("7/movies%2f3", 400), ("7//host", 400), ("7/health?key=x", 400),
    ("7/bookings/1", 404),
])
def test_zero_dispatch(client_proxy, path, status):
    client, state = client_proxy
    assert client.get("/proxy/" + path).status_code == status
    assert not state.sent
    reason = "registry_unavailable" if status == 503 else "rejected"
    counts = {"received": 1, reason: 1}
    if status != 503:
        counts[f"denied_{status}"] = 1
    assert state.observations.counts == counts
    assert state.observations.latest is None


def test_sensitive_inputs(client_proxy, caplog):
    client, state = client_proxy
    caplog.set_level(logging.INFO, logger="uvicorn.access")
    logger = logging.getLogger("uvicorn.access")
    logger.info('%s - "%s %s HTTP/%s" %d', "local", "GET", "/proxy/7/health?private", "1.1", 400)
    assert client.get("/proxy/7/health", headers={"Authorization": "private"}).status_code == 403
    assert client.request("GET", "/proxy/7/health", content=b"private").status_code == 400
    assert "private" not in caplog.text
    assert not state.sent
    caplog.set_level(logging.DEBUG, logger="httpcore.http11")
    assert client.get("/proxy/7/health").status_code == 200
    assert "private-cookie" not in caplog.text


@pytest.mark.parametrize("status", [200, 404, 503])
def test_supported_response(client_proxy, status):
    client, state = client_proxy
    state.reply = httpx.Response(status, stream=Stream([b"ab", b"cd"]), headers=[
        ("Set-Cookie", "private=1"), ("Content-Type", "application/json"),
        ("Cache-Control", "private"), ("Cache-Control", "no-store"),
    ])
    result = client.get("/proxy/7/movies/3", headers={"X-Correlation-ID": "spoof"})
    assert result.status_code == status and result.content == b"abcd"
    assert result.headers.get_list("cache-control") == ["private", "no-store"]
    assert "set-cookie" not in result.headers
    sent, = state.sent
    assert str(sent.url) == state.origin + "/movies/3"
    assert sent.extensions["timeout"] == TIMEOUT.as_dict()
    assert UUID(result.headers["x-correlation-id"]).version == 4
    assert sent.headers["x-correlation-id"] == result.headers["x-correlation-id"]
    assert state.reply.stream.closed
    event = state.observations.latest
    assert event.status_code == status and event.error_type is None
    assert event.endpoint == "/movies/{movie_id}"
    assert event.registered_api_id == 7 and event.source == "original"
    assert event.correlation_id == UUID(result.headers["x-correlation-id"])
    assert event.duration_ms >= 0 and event.recorded_at.tzinfo == timezone.utc
    assert "abcd" not in repr(event)


@pytest.mark.parametrize("error,status", [
    (httpx.ConnectError, 502), (httpx.RemoteProtocolError, 502),
    (httpx.PoolTimeout, 503), (httpx.ConnectTimeout, 504),
    (httpx.WriteTimeout, 504), (httpx.ReadTimeout, 504),
])
def test_single_attempt(client_proxy, error, status):
    client, state = client_proxy
    state.reply = error("private")
    result = client.get("/proxy/7/health")
    assert result.status_code == status and not result.content
    assert len(state.sent) == 1
    event = state.observations.latest
    assert event.status_code is None
    assert event.error_type == {
        httpx.ConnectError: "transport_error", httpx.RemoteProtocolError: "protocol_error",
        httpx.PoolTimeout: "pool_timeout", httpx.ConnectTimeout: "connect_timeout",
        httpx.WriteTimeout: "write_timeout", httpx.ReadTimeout: "read_timeout",
    }[error]
    assert "private" not in repr(event)


@pytest.mark.parametrize("status,headers,chunks,expected", [
    (302, {"Location": "http://127.0.0.1:9002"}, [], 502),
    (200, {"Content-Length": str(RESPONSE_LIMIT + 1)}, [], 502),
    (200, {}, [b"x" * RESPONSE_LIMIT], 200),
    (200, {}, [b"x" * RESPONSE_LIMIT, b"x"], 502),
    (200, {"content-length": "2"}, [b"a"], 502),
    (200, {"content-type": "application/octet-stream"}, [b"a"], 502),
    (200, {}, [httpx.ReadError("private")], 502),
])
def test_response_limits(client_proxy, status, headers, chunks, expected):
    client, state = client_proxy
    state.reply = httpx.Response(status, headers=headers, stream=Stream(chunks))
    result = client.get("/proxy/7/health")
    assert result.status_code == expected
    assert len(state.sent) == 1 and state.reply.stream.closed


def test_trickle_deadline(client_proxy):
    client, state = client_proxy
    state.upstream_deadline = 0.05
    state.reply = httpx.Response(200, stream=Stream([b"x"] * 100, 0.01))
    assert client.get("/proxy/7/health").status_code == 504
    assert state.reply.stream.closed
    event = state.observations.latest
    assert event.status_code == 200 and event.error_type == "overall_timeout"
    assert event.duration_ms >= 40


def test_observation_failure_preserves_response(client_proxy, monkeypatch):
    client, state = client_proxy

    def fail(event):
        raise ValueError("private")

    monkeypatch.setattr(state.observations, "record", fail)
    assert client.get("/proxy/7/movies").content == b"ok"
    assert state.observations.counts == {"received": 1, "forwarded": 1, "build_failed": 1}


def test_observation_limit(client_proxy, monkeypatch):
    client, state = client_proxy
    monkeypatch.setattr(proxy, "DEMO_ROUTES", ("/" + "x" * 4096,))
    result = client.get("/proxy/7/" + "x" * 4096)
    assert result.content == b"ok"
    assert state.observations.latest is None
    assert state.observations.counts["build_failed"] == 1


def test_admission_limit(client_proxy):
    client, state = client_proxy
    state.admission = asyncio.Semaphore(0)
    assert client.get("/proxy/7/health").status_code == 503
    assert not state.sent
    assert state.observations.counts == {"received": 1, "admission_full": 1}


def test_timing_and_privacy(client_proxy, monkeypatch):
    client, state = client_proxy
    ticks = iter([9.0, 9.125])
    monkeypatch.setattr("backend.app.proxy.observation.monotonic", lambda: next(ticks))
    start = datetime.now(timezone.utc)
    state.reply = httpx.Response(201, stream=Stream([b"private-body"]))
    client.get("/proxy/7/movies/654321", headers={"Accept": "private-header"})
    event = state.observations.latest
    assert start <= event.recorded_at <= datetime.now(timezone.utc)
    assert event.duration_ms == 125
    assert event.endpoint == "/movies/{movie_id}"
    assert "private" not in repr(event)
    assert not hasattr(event, "headers") and not hasattr(event, "body")


def test_disconnect_closes_upstream(client_proxy):
    client, state = client_proxy
    state.reply = httpx.Response(206, stream=Stream([b"data"], 2))

    async def disconnect():
        while not state.sent:
            await asyncio.sleep(0)
        return {"type": "http.disconnect"}

    async def invoke():
        from starlette.requests import Request
        messages = [{"type": "http.request", "body": b""}]

        async def receive():
            if messages:
                return messages.pop()
            return await disconnect()

        request = Request({
            "type": "http", "app": client.app, "method": "GET",
            "path": "/proxy/7/health", "raw_path": b"/proxy/7/health",
            "headers": [(b"host", b"local")], "query_string": b"",
        }, receive)
        await proxy.proxy(request)

    client.portal.call(invoke)
    assert state.reply.stream.closed
    assert state.observations.latest.error_type == "cancelled"
    assert state.observations.counts["disconnected"] == 1


def test_transport_configuration(monkeypatch):
    monkeypatch.setenv("HTTP_PROXY", "http://invalid.invalid")
    monkeypatch.setattr(httpx, "AsyncHTTPTransport", lambda **kw: kw)
    options = create_transport()
    assert options["proxy"] is None and not options["trust_env"]
    assert options["retries"] == 0
    assert options["limits"].max_connections == 8


@pytest.mark.parametrize("route", ["bookings", "payments"])
def test_post_bytes_and_status(client_proxy, route, caplog):
    client, state = client_proxy
    body = b'{ "example": "private-marker" }\n'
    state.reply = httpx.Response(201, headers={"Content-Type": "application/json"},
                                 stream=Stream([b'{"private-response":1}']))
    result = client.post("/proxy/7/" + route, content=body,
                         headers={"Content-Type": "application/json; charset=UTF-8"})
    sent, = state.sent
    assert sent.content == body and sent.method == "POST"
    assert result.status_code == 201 and result.content == b'{"private-response":1}'
    assert result.headers["x-correlation-id"] == sent.headers["x-correlation-id"]
    assert state.observations.latest.http_method == "POST"
    assert "private" not in repr(state.observations.latest) + caplog.text


@pytest.mark.parametrize("body,media,status", [
    (b'{}', "text/plain", 415), (b'{}', "application/json;charset=latin1", 415),
    (b'[]', "application/json", 400), (b'{"x":NaN}', "application/json", 400),
    (b'{"x":1,"x":2}', "application/json", 400), (b'\xff', "application/json", 400),
    (b'{', "application/json", 400), (b"x" * 1048577, "application/json", 413),
])
def test_reject_unsafe_post(client_proxy, body, media, status):
    client, state = client_proxy
    result = client.post("/proxy/7/bookings", content=body, headers={"content-type": media})
    assert result.status_code == status and not state.sent
    assert "x-shadowapm-write-outcome" not in result.headers


def test_post_authorization(client_proxy):
    client, state = client_proxy
    assert client.post("/proxy/7/movies", json={}).status_code == 405
    assert client.post("/proxy/7/other", json={}).status_code == 404
    state.origin = "http://127.0.0.1:9002"
    assert client.post("/proxy/7/payments", json={}).status_code == 403
    assert not state.sent


def test_uncertain_post(client_proxy):
    client, state = client_proxy
    state.reply = httpx.ReadTimeout("private")
    result = client.post("/proxy/7/payments", json={})
    assert result.status_code == 504 and result.headers["x-shadowapm-write-outcome"] == "unknown"
    assert len(state.sent) == 1
    assert state.observations.latest.error_type == "read_timeout"
    assert state.observations.latest.status_code is None
    assert state.observations.counts["write_uncertain"] == 1


@pytest.mark.parametrize("url", [
    "/proxy/7/payments%2F", "/proxy/7/%252e%252e/bookings",
    "/proxy/7//bookings", "/proxy/7/bookings?token=private", "/proxy/7/bookings/1",
])
def test_post_denial_before_dispatch(client_proxy, url):
    client, state = client_proxy
    result = client.post(url, json={"key": "private"})
    assert result.status_code in (400, 404) and not state.sent


def test_post_redirect_never_followed(client_proxy):
    client, state = client_proxy
    state.reply = httpx.Response(307, headers={"Location": "http://127.0.0.1:9002"},
                                 stream=Stream([]))
    result = client.post("/proxy/7/payments", json={})
    assert result.status_code == 502 and len(state.sent) == 1
    assert "location" not in result.headers and state.reply.stream.closed
