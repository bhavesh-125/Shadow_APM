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
from backend.app.echo import runtime as replay
from backend.app.database import SessionLocal
from backend.app.proxy.forwarder import CONNECTIONS, TIMEOUT, create_transport, forward, forwarding
from backend.app.proxy.observation import Attempt, Observations
from backend.app.proxy.persistence import ObservationWorker, create_writer_engine
from backend.app.proxy.policy import RegistryUnavailable, authorize_destination, lookup_registration
from backend.app.proxy.profiles import DEMO_POST_ROUTES, DEMO_ROUTES
from backend.app.proxy.scheduling import proxy_timers
from backend.app.proxy.validation import ParsedBody, PolicyError, ValidatedRequest, validate_request
from backend.app.shield.contracts import LIMIT, WIDTH, Candidate, Reject
from backend.app.shield.policy import configure
from backend.app.shield.projection import project_metadata
from backend.app.shield.sanitizer import project_validated
from backend.app.shield.worker import ShieldWorker


def _safe_access(record: logging.LogRecord) -> bool:
    # Uvicorn builds the request line from the original path and query.
    if isinstance(record.args, tuple) and len(record.args) == 5:
        client, method, target, version, status = record.args
        if unquote(str(target)).startswith("/proxy"):
            record.args = (client, method, "/proxy", version, status)
    return True


@asynccontextmanager
async def lifespan(app: FastAPI):
    with proxy_timers(settings) as active:
        app.state.precise_timers = active
        try:
            async with _proxy_resources(app):
                yield
        finally:
            app.state.precise_timers = False


@asynccontextmanager
async def _proxy_resources(app: FastAPI):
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
    state.shield = None
    state.echo = None
    state.echo_reason = "disabled"
    state.shield_posts = frozenset()
    state.accepting = False
    try:
        configuration = configure(settings)
        state.shield_reason = configuration.reason
        if configuration.policies:
            try:
                state.shield = ShieldWorker(configuration)
                state.shield_posts = frozenset(
                    (p.route.api_id, p.route.template) for p in configuration.policies
                    if p.route.method == "POST" and p.route.environment == "test"
                )
            except Exception:
                state.shield_reason = "consumer_unavailable"
        if settings.telemetry_enabled:
            extra = tuple(route for p in settings.proxy_profiles for route in p.routes)
            state.worker = ObservationWorker(
                create_writer_engine(), DEMO_ROUTES + DEMO_POST_ROUTES + extra,
                settings.observation_capacity
            )
        state.observations = Observations(state.worker.submit if state.worker else None)
        startup = getattr(state, "echo_startup", None)
        if startup is not None and state.shield and state.worker:
            try:
                state.echo = await replay.start(startup, settings, state.shield)
                state.shield.echo = state.echo
                state.echo_reason = "enabled"
            except Exception:
                state.echo_reason = "echo_unavailable"
        async with create_transport() as transport:
            state.transport = transport
            state.accepting = True
            try:
                yield
            finally:
                state.accepting = False
    finally:
        if state.echo:
            state.shield.echo = None
            try:
                async with asyncio.timeout(1):
                    await state.echo.stop()
            except Exception:
                state.echo_reason = "echo_shutdown_failure"
        if state.shield:
            try:
                await state.shield.stop()
            except Exception:
                state.shield_reason = "shutdown_failure"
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


def _prepare(
    request: Request, target: ValidatedRequest, origin: str, attempt: Attempt,
    parsed: ParsedBody | None,
) -> tuple[ShieldWorker, Candidate] | None:
    shield = request.app.state.shield
    if shield is None:
        return None
    try:
        if not shield.ready:
            shield.counts["unavailable"] += 1
            return None
        policy = next((p for p in shield.configuration.policies
                       if p.route.api_id == target.api_id and p.origin == origin
                       and p.route.environment == settings.environment
                       and p.route.method == target.method and p.route.template == target.template), None)
        if policy is None or (target.method == "POST" and settings.environment != "test"):
            shield.counts["ineligible"] += 1
            return None
        headers = request.scope["headers"]
        if len(target.body) > LIMIT or len(headers) > WIDTH:
            shield.counts["oversize"] += 1
            return None
        # Only names participate. Never copy header values into SHIELD.
        if any(len(name) > 64 for name, _ in headers):
            shield.counts["oversize"] += 1
            return None
        names = tuple((name.decode("ascii"), "") for name, _ in headers)
        meta = project_metadata(policy, policy.route, origin, attempt.correlation,
                                target.path, names, target.query)
        if meta is Reject.SOURCE:
            shield.counts["unsafe_input"] += 1
            return None
        candidate = project_validated(policy, meta, parsed.value if parsed else None, len(target.body))
        if isinstance(candidate, Reject):
            shield.counts[candidate.value] += 1
            return None
        return shield, candidate
    except Exception:
        shield.counts["build_failure"] += 1
        return None


async def _send(
    request: Request, outbound: httpx.Request, attempt: Attempt,
    capture: tuple[ShieldWorker, Candidate] | None = None,
) -> Response:
    state = request.app.state
    if capture is None:
        operation = asyncio.create_task(
            forward(state.transport, outbound, attempt, state.upstream_deadline)
        )
        disconnected = asyncio.create_task(_disconnect(request))
    else:
        # Let the existing receiver observe an already pending ASGI disconnect.
        owner = asyncio.current_task()
        disconnected = asyncio.create_task(_disconnect(request))

        async def dispatch() -> Response:
            nonlocal capture
            if owner.cancelling():
                raise ClientDisconnect()
            shield, candidate = capture
            try:
                if disconnected.done() or not shield.eligible(candidate):
                    shield.counts["ineligible"] += 1
                    capture = None
            except Exception:
                shield.counts["unavailable"] += 1
                capture = None
            del candidate
            sending = forward(state.transport, outbound, attempt, state.upstream_deadline, capture)
            capture = None
            return await sending

        operation = asyncio.create_task(dispatch())
    try:
        await asyncio.wait((operation, disconnected), return_when=asyncio.FIRST_COMPLETED)
        if disconnected.done() and getattr(state, "echo", None):
            request.scope["echo_disconnected"] = True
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
    parsed = None
    try:
        if not state.accepting or state.admission.locked():
            counts["admission_full"] += 1
            raise PolicyError(503)
        async with state.admission:
            if request.method == "POST" and state.shield_posts and state.shield.ready:
                parsed = ParsedBody(state.shield_posts, LIMIT)
            target = await validate_request(
                request, DEMO_ROUTES, correlation, DEMO_POST_ROUTES, settings.proxy_profiles, parsed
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
            capture = _prepare(request, target, origin, attempt, parsed)
            echo = getattr(state, "echo", None)
            slot = None
            if (echo and capture and target.method == "GET" and not target.query
                    and not target.body and "x-replay-id" not in request.headers):
                slot = echo.hook(echo.admit, capture[1])
            sending = _send(request, outbound, attempt, capture)
            del capture
            if parsed is not None:
                parsed.value = None
            if slot is None:
                return await sending
            try:
                response = await sending
                if (response.status_code == 200 and response.background is None
                        and not request.scope.get("echo_disconnected")):
                    # Starlette runs this local signal only after the final ASGI send.
                    async def completed():
                        echo.hook(echo.complete, correlation, slot)

                    response.background = completed
                else:
                    echo.hook(echo.abort, correlation, slot)
                return response
            except BaseException:
                echo.hook(echo.abort, correlation, slot)
                raise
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
    finally:
        if parsed is not None:
            parsed.value = None
    headers = {"X-Correlation-ID": str(correlation)}
    if attempt is not None and attempt.write_uncertain:
        headers["X-ShadowAPM-Write-Outcome"] = "unknown"
    return Response(status_code=status, headers=headers)
