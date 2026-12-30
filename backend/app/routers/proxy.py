import asyncio
import logging
from contextlib import asynccontextmanager
from urllib.parse import unquote
from uuid import uuid4

import httpx
from anyio import CapacityLimiter
from fastapi import APIRouter, FastAPI, Request
from starlette.requests import ClientDisconnect
from starlette.responses import Response

from backend.app.config import settings
from backend.app.database import SessionLocal
from backend.app.proxy.forwarder import CONNECTIONS, TIMEOUT, create_transport, forward, forwarding
from backend.app.proxy.observation import Attempt, Observations
from backend.app.proxy.persistence import ObservationWorker, create_writer_engine
from backend.app.proxy.policy import RegistryUnavailable, authorize_destination, lookup_registration
from backend.app.proxy.profiles import DEMO_POST_ROUTES, DEMO_ROUTES
from backend.app.proxy.validation import PolicyError, validate_request


def _safe_access(record: logging.LogRecord) -> bool:
    # Uvicorn builds the request line from the original path and query.
    if isinstance(record.args, tuple) and len(record.args) == 5:
        client, method, target, version, status = record.args
        if unquote(str(target)).startswith("/proxy"):
            record.args = (client, method, "/proxy", version, status)
    return True


@asynccontextmanager
async def lifespan(app: FastAPI):
    access = logging.getLogger("uvicorn.access")
    access.addFilter(_safe_access)
    # HTTP core debug messages can include entire upstream response headers.
    def safe_transport_log(record: logging.LogRecord) -> bool:
        return not forwarding.get()

    loggers = [logging.getLogger(name) for name in ("httpcore.http11", "httpcore.connection")]
    for logger in loggers:
        logger.addFilter(safe_transport_log)
    state = app.state
    state.registry_limit = CapacityLimiter(4)
    state.admission = asyncio.Semaphore(CONNECTIONS)
    state.registry_session = SessionLocal
    state.upstream_deadline = 10.0
    state.worker = None
    state.accepting = False
    try:
        if settings.telemetry_enabled:
            extra = tuple(route for p in settings.proxy_profiles for route in p.routes)
            state.worker = ObservationWorker(
                create_writer_engine(), DEMO_ROUTES + DEMO_POST_ROUTES + extra,
                settings.observation_capacity
            )
        state.observations = Observations(state.worker.submit if state.worker else None)
        async with create_transport() as transport:
            state.transport = transport
            state.accepting = True
            try:
                yield
            finally:
                state.accepting = False
    finally:
        if state.worker:
            await state.worker.stop()
        access.removeFilter(_safe_access)
        for logger in loggers:
            logger.removeFilter(safe_transport_log)


router = APIRouter(lifespan=lifespan)


async def _disconnect(request: Request) -> None:
    while True:
        if (await request.receive())["type"] == "http.disconnect":
            return


async def _send(request: Request, outbound: httpx.Request, attempt: Attempt) -> Response:
    state = request.app.state
    operation = asyncio.create_task(
        forward(state.transport, outbound, attempt, state.upstream_deadline)
    )
    disconnected = asyncio.create_task(_disconnect(request))
    try:
        await asyncio.wait((operation, disconnected), return_when=asyncio.FIRST_COMPLETED)
        if operation.done():
            return operation.result()
        raise ClientDisconnect()
    finally:
        for task in (operation, disconnected):
            if not task.done():
                task.cancel()
        await asyncio.gather(operation, disconnected, return_exceptions=True)


@router.get("/proxy", include_in_schema=False)
@router.api_route(
    "/proxy/{rest:path}",
    methods=["GET", "POST", "HEAD", "PUT", "PATCH", "DELETE", "OPTIONS", "TRACE"],
    include_in_schema=False,
)
async def proxy(request: Request) -> Response:
    correlation = uuid4()
    state = request.app.state
    counts = state.observations.counts
    counts["received"] += 1
    attempt = None
    try:
        if not state.accepting or state.admission.locked():
            counts["admission_full"] += 1
            raise PolicyError(503)
        async with state.admission:
            target = await validate_request(
                request, DEMO_ROUTES, correlation, DEMO_POST_ROUTES, settings.proxy_profiles
            )
            registration = await lookup_registration(
                target.api_id, state.registry_limit, state.registry_session
            )
            if registration is None:
                raise PolicyError(404)
            if registration.api_id != target.api_id:
                raise PolicyError(403)
            origin = authorize_destination(registration, settings)
            server = request.scope.get("server")
            if server and httpx.URL(origin).port == server[1]:
                raise PolicyError(403)
            resource = target.path + target.query
            outbound = httpx.Request(
                target.method, origin + resource, headers=target.headers, content=target.body,
                extensions={"timeout": TIMEOUT.as_dict()},
            )
            if outbound.url.copy_with(path="/", query=None) != httpx.URL(origin + "/"):
                raise PolicyError(403)
            if outbound.url.raw_path != resource.encode("ascii"):
                raise PolicyError(400)
            attempt = Attempt(state.observations, target, correlation)
            return await _send(request, outbound, attempt)
    except PolicyError as exc:
        status = exc.status
        if status < 500:
            counts["rejected"] += 1
            counts[f"denied_{status}"] += 1
    except PermissionError:
        counts["rejected"] += 1
        counts["denied_403"] += 1
        status = 403
    except RegistryUnavailable:
        counts["registry_unavailable"] += 1
        status = 503
    except ClientDisconnect:
        counts["disconnected"] += 1
        status = 400
    headers = {"X-Correlation-ID": str(correlation)}
    if attempt is not None and attempt.write_uncertain:
        headers["X-ShadowAPM-Write-Outcome"] = "unknown"
    return Response(status_code=status, headers=headers)
