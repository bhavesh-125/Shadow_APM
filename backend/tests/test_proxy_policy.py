import asyncio
from dataclasses import replace
from threading import Event

import pytest
from anyio import CapacityLimiter
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.config import Settings
from backend.app.models.registered_api import RegisteredAPI
from backend.app.proxy.policy import (
    Registration,
    RegistryUnavailable,
    authorize_destination,
    lookup_registration,
)


ORIGIN = "http://127.0.0.1:9001"
ACTIVE = Registration(7, "development", ORIGIN, True)


@pytest.fixture
def config():
    return Settings(_env_file=None, environment="test", proxy_original_api_id=7)


@pytest.mark.parametrize("url", [ORIGIN, ORIGIN + "/", ORIGIN.upper()])
def test_approved_origin(config, url):
    assert authorize_destination(replace(ACTIVE, base_url=url), config) == ORIGIN


@pytest.mark.parametrize("url", [
    "http://127.0.0.1:9002",
    "http://127.0.0.1:9101",
    "http://127.0.0.1:9102",
    "http://127.0.0.1:8000",
    "http://localhost:9001",
    "http://127.1:9001",
    "https://127.0.0.1:9001",
    "http://user@127.0.0.1:9001",
    ORIGIN + "@example.org",
    ORIGIN + "/other",
    ORIGIN + "//",
    ORIGIN + "?",
    ORIGIN + "#",
    ORIGIN + "\n",
])
def test_changed_origin_denied(config, url):
    with pytest.raises(PermissionError):
        authorize_destination(replace(ACTIVE, base_url=url), config)


@pytest.mark.parametrize("registration", [
    replace(ACTIVE, api_id=8),
    replace(ACTIVE, environment="production"),
    replace(ACTIVE, is_active=False),
])
def test_registration_must_match(config, registration):
    with pytest.raises(PermissionError):
        authorize_destination(registration, config)


def test_operator_binding_required(monkeypatch):
    monkeypatch.delenv("SHADOWAPM_PROXY_ORIGINAL_API_ID", raising=False)
    with pytest.raises(PermissionError):
        authorize_destination(ACTIVE, Settings(_env_file=None))
    monkeypatch.setenv("SHADOWAPM_PROXY_ORIGINAL_API_ID", "7")
    with pytest.raises(PermissionError):
        authorize_destination(ACTIVE, Settings(_env_file=None, environment="production"))
    monkeypatch.setenv("SHADOWAPM_PROXY_ORIGINAL_API_ID", "0")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_lookup_refreshes_registration(config):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    sessions = sessionmaker(engine)
    RegisteredAPI.__table__.create(engine)

    async def check():
        limiter = CapacityLimiter(1)
        assert await lookup_registration(7, limiter, sessions) is None
        with sessions.begin() as session:
            session.add(RegisteredAPI(id=7, name="Test", base_url=ORIGIN))
        assert await lookup_registration(7, limiter, sessions) == ACTIVE
        with sessions.begin() as session:
            session.get(RegisteredAPI, 7).is_active = False
        current = await lookup_registration(7, limiter, sessions)
        with pytest.raises(PermissionError):
            authorize_destination(current, config)

    try:
        asyncio.run(check())
    finally:
        engine.dispose()


def test_registry_failure_leaves_event_loop_responsive():
    started = Event()
    release = Event()

    def delayed_failure():
        started.set()
        assert release.wait(3)
        raise SQLAlchemyError("internal details")

    async def check():
        pending = asyncio.create_task(
            lookup_registration(7, CapacityLimiter(1), delayed_failure)
        )
        try:
            assert await asyncio.to_thread(started.wait, 2)
            assert not pending.done()
        finally:
            release.set()
        with pytest.raises(RegistryUnavailable):
            await pending

    asyncio.run(check())
