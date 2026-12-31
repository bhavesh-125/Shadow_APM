from collections.abc import Callable
from dataclasses import dataclass

from anyio import CapacityLimiter, to_thread
from sqlalchemy import bindparam, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.config import Settings
from backend.app.database import SessionLocal
from backend.app.models.registered_api import RegisteredAPI


# Reuse only the statement. Read all authorization inputs in a fresh session.
_api = RegisteredAPI.__table__.c
_lookup = select(_api.id, _api.environment, _api.base_url, _api.is_active).where(
    _api.id == bindparam("requested")
)


class RegistryUnavailable(Exception):
    """The proxy could not confirm the registration."""


@dataclass(frozen=True)
class Registration:
    api_id: int
    environment: str
    base_url: str
    is_active: bool


def _read_registration(
    api_id: int, session_factory: Callable[[], Session]
) -> Registration | None:
    try:
        with session_factory() as session:
            row = session.execute(_lookup, {"requested": api_id}).one_or_none()
            if row is None:
                return None
            return Registration(row.id, row.environment, row.base_url, row.is_active)
    except (SQLAlchemyError, ValueError):
        raise RegistryUnavailable() from None


async def lookup_registration(
    api_id: int,
    limiter: CapacityLimiter,
    session_factory: Callable[[], Session] = SessionLocal,
) -> Registration | None:
    """Use one shared registry limiter per process, independent of telemetry."""
    return await to_thread.run_sync(
        _read_registration, api_id, session_factory, limiter=limiter
    )


def authorize_destination(registration: Registration, config: Settings) -> str:
    """Resolve the origin from operator policy only, independent of the registry."""
    origin = "http://127.0.0.1:9001"
    if (config.environment not in ("development", "test")
            or registration.environment != "development" or not registration.is_active):
        raise PermissionError("Destination denied")
    registered = registration.base_url.removesuffix("/")
    if registration.api_id == config.proxy_original_api_id and registered.lower() == origin:
        return origin
    for profile in config.proxy_profiles:
        if registration.api_id == profile.api_id and registered == profile.origin + profile.base_path:
            return profile.origin
    raise PermissionError("Destination denied")
