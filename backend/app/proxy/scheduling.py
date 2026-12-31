"""Bound the Windows timer request to the configured local proxy lifespan."""
from contextlib import contextmanager
import logging
import sys


def _windows_timers():
    if sys.platform != "win32" or sys.getwindowsversion().build < 19041:
        return None  # Older Windows versions change the global timer period.
    import ctypes

    return ctypes.WinDLL("winmm.dll", winmode=0x800)  # LOAD_LIBRARY_SEARCH_SYSTEM32


@contextmanager
def proxy_timers(settings):
    """Best effort, independent of capture. Never change an asyncio deadline."""
    acquired = False
    if settings.environment in ("development", "test") and (
        settings.proxy_original_api_id is not None or settings.proxy_profiles
    ):
        try:
            timers = _windows_timers()
            if timers is not None:
                release = timers.timeEndPeriod
                acquired = timers.timeBeginPeriod(1) == 0
        except (OSError, AttributeError):
            pass
    try:
        yield acquired
    finally:
        if acquired:
            try:
                released = release(1) == 0
            except OSError:
                released = False
            if not released:
                logging.getLogger(__name__).warning("proxy_timer_release_failed")
