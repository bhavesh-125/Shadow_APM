from unittest.mock import Mock

import pytest

from backend.app.config import Settings
from backend.app.proxy import scheduling


def settings(**changes):
    return Settings(_env_file=None, **dict({"environment": "test", "proxy_original_api_id": 7},
                                            **changes))


@pytest.mark.parametrize("capture", [True, False])
def test_balanced_timer_on_exception(capture, monkeypatch):
    api = Mock()
    api.timeBeginPeriod.return_value = api.timeEndPeriod.return_value = 0
    monkeypatch.setattr(scheduling, "_windows_timers", lambda: api)
    with pytest.raises(RuntimeError):
        with scheduling.proxy_timers(settings(shield_enabled=capture)) as active:
            assert active
            raise RuntimeError()
    api.timeBeginPeriod.assert_called_once_with(1)
    api.timeEndPeriod.assert_called_once_with(1)


def test_unsupported_and_refused_timers(monkeypatch):
    api = Mock()
    monkeypatch.setattr(scheduling, "_windows_timers", lambda: api)
    for cfg in (settings(environment="production"), settings(proxy_original_api_id=None, proxy_profiles=())):
        with scheduling.proxy_timers(cfg) as active:
            assert not active
    api.timeBeginPeriod.assert_not_called()
    api.timeBeginPeriod.side_effect = [97, OSError()]
    for _ in range(2):
        with scheduling.proxy_timers(settings()) as active:
            assert not active
    api.timeEndPeriod.assert_not_called()
    monkeypatch.setattr(scheduling, "_windows_timers", lambda: None)
    with scheduling.proxy_timers(settings()) as active:
        assert not active


def test_failure_to_release_does_not_hide_application_errors(monkeypatch, caplog):
    api = Mock()
    api.timeBeginPeriod.return_value = 0
    api.timeEndPeriod.side_effect = OSError("private")
    monkeypatch.setattr(scheduling, "_windows_timers", lambda: api)
    with pytest.raises(RuntimeError):
        with scheduling.proxy_timers(settings()):
            raise RuntimeError()
    assert "proxy_timer_release_failed" in caplog.text and "private" not in caplog.text
