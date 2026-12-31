import asyncio
from contextvars import ContextVar
from uuid import UUID

import httpx
from starlette.datastructures import Headers
from starlette.responses import Response

from backend.app.proxy.observation import Attempt
from backend.app.proxy.validation import PolicyError, RESPONSE_LIMIT, response_headers
from backend.app.shield.contracts import Candidate
from backend.app.shield.worker import ShieldWorker


CONNECTIONS = 8
TIMEOUT = httpx.Timeout(connect=2, read=5, write=5, pool=1)
forwarding = ContextVar("forwarding", default=False)


def create_transport() -> httpx.AsyncHTTPTransport:
    return httpx.AsyncHTTPTransport(
        trust_env=False, proxy=None, retries=0,
        limits=httpx.Limits(max_connections=CONNECTIONS, max_keepalive_connections=CONNECTIONS),
    )


async def _buffer(response: httpx.Response, correlation: UUID) -> Response:
    status = response.status_code
    if not 200 <= status <= 599 or 300 <= status < 400:
        raise PolicyError(502)
    headers = Headers(raw=[(key.lower(), value) for key, value in response.headers.raw])
    allowed, expected = response_headers(headers, correlation)
    body = bytearray()
    async for chunk in response.stream:
        if len(body) + len(chunk) > RESPONSE_LIMIT:
            raise PolicyError(502)
        body.extend(chunk)
    if expected is not None and expected != len(body):
        raise PolicyError(502)
    if status in (204, 205) and body:
        raise PolicyError(502)
    result = Response(bytes(body), status_code=status)
    result.raw_headers.extend(allowed)
    return result


def _submit(shield: ShieldWorker, candidate: Candidate) -> None:
    attempts = shield.counts["attempted"]
    try:
        shield.submit(candidate)
    except Exception:
        # Account for an adapter failing before the worker records the offer.
        if shield.counts["attempted"] == attempts:
            shield.counts["attempted"] += 1
            shield.counts["submission_failure"] += 1


async def forward(
    transport: httpx.AsyncBaseTransport,
    outbound: httpx.Request,
    attempt: Attempt,
    deadline: float,
    capture: tuple[ShieldWorker, Candidate] | None = None,
) -> Response:
    upstream = None
    error = None
    token = forwarding.set(True)
    try:
        async with asyncio.timeout(deadline):
            attempt.start()
            if capture is not None:
                _submit(*capture)
                del capture
            upstream = await transport.handle_async_request(outbound)
            attempt.status = upstream.status_code
            return await _buffer(upstream, attempt.correlation)
    except httpx.PoolTimeout:
        error = "pool_timeout"
        raise PolicyError(503) from None
    except TimeoutError:
        error = "overall_timeout"
        raise PolicyError(504) from None
    except httpx.TimeoutException as exc:
        error = {
            httpx.ReadTimeout: "read_timeout",
            httpx.WriteTimeout: "write_timeout",
            httpx.ConnectTimeout: "connect_timeout",
        }.get(type(exc), "transport_timeout")
        raise PolicyError(504) from None
    except httpx.HTTPError as exc:
        error = "protocol_error" if isinstance(exc, httpx.ProtocolError) else "transport_error"
        raise PolicyError(502) from None
    except PolicyError:
        error = "unsupported_response"
        raise
    except asyncio.CancelledError:
        error = "cancelled"
        raise
    finally:
        attempt.finish(error)
        try:
            if upstream is not None:
                async with asyncio.timeout(1):
                    await upstream.aclose()
        except (TimeoutError, httpx.HTTPError):
            attempt.observations.counts["cleanup_failed"] += 1
        finally:
            forwarding.reset(token)
