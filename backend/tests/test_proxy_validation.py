import asyncio
from uuid import uuid4

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from starlette.datastructures import Headers

from backend.app.proxy.profiles import DEMO_ROUTES
from backend.app.proxy.validation import PolicyError, response_headers, validate_request


def validate(raw=b"/proxy/7/movies", *, method="GET", query=b"", extra=(),
             body=b"", templates=DEMO_ROUTES, path=None):
    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    request = Request({
        "type": "http", "method": method, "raw_path": raw,
        "path": path or raw.decode("latin1"), "query_string": query,
        "headers": [(b"host", b"local"), *extra],
    }, receive)
    return asyncio.run(validate_request(request, templates, uuid4()))


@pytest.mark.parametrize("path,template", [
    ("movies", "/movies"), ("movies/23", "/movies/{movie_id}"),
    ("shows", "/shows"), ("shows/42/seats", "/shows/{show_id}/seats"),
    ("health", "/health"),
])
def test_profile_paths(path, template):
    result = validate(("/proxy/7/" + path).encode())
    assert (result.api_id, result.path, result.template) == (7, "/" + path, template)


def test_independent_template_and_conflicts():
    routes = ("/items/{id}",)
    assert validate(b"/proxy/7/items/5", templates=routes).template == routes[0]
    with pytest.raises(PolicyError):
        validate(b"/proxy/7/items/5", templates=routes + ("/items/5",))


@pytest.mark.parametrize("raw", [
    b"", b"/proxy/07/movies", b"/proxy/2147483648/movies",
    b"/proxy/7//movies", b"/proxy/7/movies/../health",
    b"/proxy/7/movies%2f1", b"/proxy/7/movies%252f1",
    b"/proxy/7/\\host", b"/proxy/7/http://localhost:9002",
    b"/proxy/7/movies\x00", b"/proxy/7/movies/\xff",
    b"/proxy/7/movies/%", b"/proxy/7/movies/1/",
])
def test_noncanonical_paths(raw):
    with pytest.raises(PolicyError) as error:
        validate(raw)
    assert error.value.status == 400


@pytest.mark.parametrize("options,status", [
    ({"raw": b"/proxy/7/movies/abc"}, 404),
    ({"raw": b"/proxy/7/shows/-2/seats"}, 404),
    ({"raw": b"/proxy/7/bookings/1"}, 404),
    ({"path": "/proxy/7/health"}, 400),
    ({"query": b"token=secret"}, 400),
    ({"query": b"page=1&page=2"}, 400),
    ({"method": "HEAD"}, 405), ({"method": "POST"}, 405),
    ({"body": b"secret"}, 400), ({"body": b"x" * 1048577}, 413),
])
def test_denied_requests(options, status):
    with pytest.raises(PolicyError) as error:
        validate(**options)
    assert error.value.status == status


@pytest.mark.parametrize("extra,status", [
    ([(b"content-length", b"0")] * 2, 400),
    ([(b"content-length", b"0"), (b"transfer-encoding", b"chunked")], 400),
    ([(b"content-length", b"-1")], 400), ([(b"content-length", b"1")], 400),
    ([(b"content-length", b"1048577")], 413),
    ([(b"host", b"other")], 400), ([(b"upgrade", b"websocket")], 400),
    ([(b"connection", b"content-length")], 400),
    ([(b"accept", b"x\r\ny")], 400),
    ([(b"cookie", b"secret")], 403), ([(b"authorization", b"secret")], 403),
    ([(b"proxy-authorization", b"secret")], 403),
    ([(b"content-encoding", b"gzip")], 415),
    ([(b"content-type", b"multipart/form-data")], 415),
])
def test_bad_headers(extra, status):
    with pytest.raises(PolicyError) as error:
        validate(extra=extra)
    assert error.value.status == status


def test_request_allowlist():
    result = validate(extra=[
        (b"accept", b"application/json"), (b"x-forwarded-for", b"secret"),
        (b"x-correlation-id", b"secret"), (b"traceparent", b"secret"),
        (b"accept-encoding", b"gzip"), (b"content-length", b"0"),
    ])
    assert set(result.headers) == {"accept", "accept-encoding", "x-correlation-id"}
    assert result.headers["accept"] == "application/json"
    assert result.headers["accept-encoding"] == "identity"
    assert "secret" not in result.headers.values()
    assert "accept" not in validate(extra=[
        (b"connection", b"Accept"), (b"accept", b"secret")
    ]).headers


def test_filtered_response():
    uid = uuid4()
    raw = [(b"content-length", b"4"), (b"set-cookie", b"secret"),
           (b"connection", b"etag"), (b"etag", b"secret"),
           (b"server", b"secret"), (b"location", b"secret"),
           (b"cache-control", b"private"), (b"cache-control", b"no-store")]
    result, size = response_headers(Headers(raw=raw), uid)
    assert size == 4
    assert result == raw[-2:] + [(b"x-correlation-id", str(uid).encode())]


@pytest.mark.parametrize("raw", [
    [(b"content-length", b"5242881")], [(b"content-encoding", b"gzip")],
    [(b"content-length", b"4")] * 2, [(b"content-type", b"text/plain")] * 2,
    [(b"transfer-encoding", b"chunked"), (b"content-length", b"4")],
])
def test_unsupported_response(raw):
    with pytest.raises(PolicyError) as error:
        response_headers(Headers(raw=raw), uuid4())
    assert error.value.status == 502


def test_fastapi_request_boundary():
    app = FastAPI()

    @app.get("/proxy/{rest:path}")
    async def inspect_request(request: Request):
        try:
            return (await validate_request(request, DEMO_ROUTES, uuid4())).template
        except PolicyError as exc:
            return exc.status

    with TestClient(app) as client:
        assert client.get("/proxy/7/movies/5").json() == "/movies/{movie_id}"
        assert client.get("/proxy/7/movies%2F5").json() == 400
        assert client.get("/proxy/7/movies?secret=value").json() == 400
        assert client.request("GET", "/proxy/7/movies", content=b"x").json() == 400


@pytest.mark.parametrize("extra,chunks,status", [
    ([], [b"{}"], 400),
    ([(b"content-length", b"2"), (b"Content-Length", b"2")], [b"{}"], 400),
    ([(b"content-length", b"2"), (b"Transfer-Encoding", b"chunked")], [b"{}"], 400),
    ([(b"content-length", b"2"), (b"Cookie", b"private")], [b"{}"], 403),
    ([(b"content-length", b"2"), (b"Accept", b"\xff")], [b"{}"], 400),
    ([(b"content-length", b"2"), (b"Content-Type", b"text/plain")], [b"{}"], 415),
    ([(b"content-length", b"2")], [b"{"], 400),
    ([(b"content-length", b"2")], [b"{", b"}", b" "], 400),
    ([(b"content-length", b"11")], [b'{"x":1e999}'], 400),
    ([(b"content-length", b"1048576")], [b"{" + b" " * 1048574, b"} "], 413),
    ([(b"content-length", b"1048576")], [b"{" + b" " * 1048574, b"}"], 200),
])
def test_post_stream_validation(extra, chunks, status):
    parts = iter(enumerate(chunks))

    async def receive():
        index, chunk = next(parts)
        return {"type": "http.request", "body": chunk, "more_body": index + 1 < len(chunks)}

    req = Request({
        "type": "http", "method": "POST", "path": "/proxy/7/write",
        "raw_path": b"/proxy/7/write", "query_string": b"",
        "headers": [(b"host", b"test"), (b"content-type", b"application/json"), *extra],
    }, receive)
    try:
        result = asyncio.run(validate_request(req, (), uuid4(), ("/write",)))
    except PolicyError as exc:
        assert exc.status == status
    else:
        assert status == 200 and result.body == b"".join(chunks)
