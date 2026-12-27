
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


def test_default_database_settings():
    settings = Settings(_env_file=None)

    assert settings.db_host == "127.0.0.1"
    assert settings.db_port == 5432
    assert settings.db_name == "shadowapm"
    assert settings.db_user == "shadowapm_app"
    assert settings.db_password.get_secret_value() == ""


def test_database_environment_variable_override(monkeypatch):
    monkeypatch.setenv("SHADOWAPM_DB_HOST", "localhost")
    monkeypatch.setenv("SHADOWAPM_DB_PORT", "5433")
    monkeypatch.setenv("SHADOWAPM_DB_NAME", "test_database")
    monkeypatch.setenv("SHADOWAPM_DB_USER", "test_user")
    monkeypatch.setenv("SHADOWAPM_DB_PASSWORD", "test-secret")

    settings = Settings(_env_file=None)

    assert settings.db_host == "localhost"
    assert settings.db_port == 5433
    assert settings.db_name == "test_database"
    assert settings.db_user == "test_user"
    assert settings.db_password.get_secret_value() == "test-secret"
    assert str(settings.db_password) == "**********"
