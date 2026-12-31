import json
import os
import subprocess
import sys
from dataclasses import FrozenInstanceError

import pytest

from backend.app.config import Settings
from backend.app.shield.policy import configure


def spec(**changes):
    return dict(dict(api_id=7, environment="test", method="GET", template="/movies",
                     revision=1, query="remove", body=None), **changes)


def config(raw, enabled="true", **kwargs):
    return Settings(_env_file=None, environment="test", proxy_original_api_id=7,
                    shield_enabled=enabled, shield_policies=raw, **kwargs)


def booking(fields):
    return spec(method="POST", template="/bookings", body={"object": fields})


def policy(fields):
    return configure(config(json.dumps([booking(fields)]))).policies[0]


def test_defaults_and_valid_binding(monkeypatch):
    for key in ("SHADOWAPM_SHIELD_ENABLED", "SHADOWAPM_SHIELD_POLICIES"):
        monkeypatch.delenv(key, raising=False)
    settings = Settings(_env_file=None)
    assert settings.shield_enabled is False and settings.shield_policies == ""
    assert configure(settings).reason == "disabled"
    result = configure(config(json.dumps([spec(), booking({"token": {"remove": True}})])))
    assert len(result.policies) == 2
    with pytest.raises(FrozenInstanceError):
        result.policies[0].route.api_id = 8
    assert "/movies" not in repr(result.policies[0])


@pytest.mark.parametrize("raw", ["", " ", "[]", "{}", "null", "{", '[{"a":1,"a":2}]',
                                 "[" * 1200, "x" * 65537])
def test_bad_json(raw):
    assert not configure(config(raw)).policies


@pytest.mark.parametrize("bad", [
    spec(), spec(revision=2), spec(revision=True), spec(api_id=8), spec(method="*"),
    spec(environment="production"), spec(template="/*"), spec(extra=True),
    booking({"*": {"allow": ["open"]}}), booking({"password": {"replace": "text"}}),
    booking({"x": {"remove": True, "replace": "email"}}),
    booking({"x": {"allow": ["open"]}}), booking({"status": {"allow": ["private"]}}),
    booking({"x": {"pass": True}}), booking({"x": {"remove": False}}),
    spec(method="POST", template="/payments", body={"object": {}}),
])
def test_invalid_set_disables_all(bad):
    assert not configure(config(json.dumps([spec(), bad]))).policies


@pytest.mark.parametrize("enabled", ["true", "broken-activation"])
def test_existing_app_with_broken_environment(enabled):
    environment = dict(os.environ, SHADOWAPM_SHIELD_ENABLED=enabled,
                       SHADOWAPM_SHIELD_POLICIES="{broken-policy",
                       SHADOWAPM_TELEMETRY_ENABLED="false", SHADOWAPM_PROXY_ORIGINAL_API_ID="7",
                       SHADOWAPM_PROXY_PROFILES="[]", SHADOWAPM_ENVIRONMENT="test")
    program = """
import httpx
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.config import settings
from backend.app.shield.policy import configure
from backend.app.routers import proxy
from backend.app.proxy.policy import Registration

async def lookup(*args):
    return Registration(7, "development", "http://127.0.0.1:9001", True)

proxy.lookup_registration = lookup
assert not configure(settings).policies
print(settings, settings.model_dump(), configure(settings).reason)
with TestClient(app) as client:
    app.state.transport = httpx.MockTransport(lambda req: httpx.Response(200, stream=httpx.ByteStream(b"ok")))
    assert client.get("/health").status_code == 200
    response = client.get("/proxy/7/movies")
    assert response.status_code == 200 and response.content == b"ok"
"""
    run = subprocess.run([sys.executable, "-B", "-c", program], env=environment,
                         capture_output=True, timeout=45)
    assert run.returncode == 0
    for marker in (b"broken-policy", b"broken-activation"):
        assert marker not in run.stdout + run.stderr
