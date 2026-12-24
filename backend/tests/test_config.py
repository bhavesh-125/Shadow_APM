
import pytest
from pydantic import ValidationError

from backend.app.config import Settings


def test_default_settings():
    settings = Settings(_env_file=None)

    assert settings.app_name == "ShadowAPM"
    assert settings.environment == "development"


def test_environment_variable_override(monkeypatch):
    monkeypatch.setenv("SHADOWAPM_APP_NAME", "ShadowAPM-Test")
    monkeypatch.setenv("SHADOWAPM_ENVIRONMENT", "test")

    settings = Settings(_env_file=None)

    assert settings.app_name == "ShadowAPM-Test"
    assert settings.environment == "test"


def test_invalid_environment_rejected(monkeypatch):
    monkeypatch.setenv("SHADOWAPM_ENVIRONMENT", "staging")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)
