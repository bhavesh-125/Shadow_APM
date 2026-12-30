"""Exercise the actual HTTPX transport against isolated loopback fixtures."""
import asyncio
from uuid import uuid4

import httpx
import pytest

from backend.app.proxy.forwarder import TIMEOUT, create_transport, forward
from backend.app.proxy.observation import Attempt, Observations
from backend.app.proxy.validation import PolicyError, ValidatedRequest


def test_cookie_isolation_and_connection_bounds(monkeypatch):
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:1")
    monkeypatch.setenv("NO_PROXY", "")

    async def exercise():
        received = []
        release = asyncio.Event()
        ready = asyncio.Event()
        blocked = 0

        async def handle(reader, writer):
            nonlocal blocked
            try:
                while True:
                    raw = await reader.readuntil(b"\r\n\r\n")
                    received.append(raw.lower())
                    if b"/hold" in raw:
                        blocked += 1
                        if blocked == 8:
                            ready.set()
                        await release.wait()
                    cookie = str(uuid4()).encode()
                    writer.write(b"HTTP/1.1 200 OK\r\nSet-Cookie: unique=" + cookie +
                                 b"\r\nContent-Length: 2\r\n\r\nok")
                    await writer.drain()
            except asyncio.IncompleteReadError:
                pass
            finally:
                writer.close()

        first = await asyncio.start_server(handle, "127.0.0.1", 0)
        second = await asyncio.start_server(handle, "127.0.0.1", 0)
        async with first, second, create_transport() as transport:
            async def get(server, name):
                port = server.sockets[0].getsockname()[1]
                uid = uuid4()
                request = httpx.Request(
                    "GET", f"http://127.0.0.1:{port}/{name}",
                    headers={"x-correlation-id": str(uid)},
                    extensions={"timeout": TIMEOUT.as_dict()},
                )
                attempt = Attempt(Observations(), ValidatedRequest(1, "/", "/", {}), uid)
                response = await forward(transport, request, attempt, 3)
                assert response.body == b"ok" and "set-cookie" not in response.headers

            for a, b in [(first, first), (first, second), (second, first)]:
                for x, y in [("a", "b"), ("b", "a")]:
                    await get(a, x)
                    await get(b, y)
                    await asyncio.gather(get(a, x), get(b, y))
            pending = [asyncio.create_task(get(first, "hold")) for _ in range(8)]
            try:
                await asyncio.wait_for(ready.wait(), 3)
                with pytest.raises(PolicyError) as error:
                    await get(first, "overflow")
                assert error.value.status == 503
            finally:
                release.set()
                await asyncio.gather(*pending)
            assert len(received) == 32
            assert all(b"cookie:" not in raw for raw in received)

    asyncio.run(exercise())
