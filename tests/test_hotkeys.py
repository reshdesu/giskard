"""Stop shortcut: combo parsing everywhere; the real RegisterHotKey path on the Windows CI desktop."""
import os
import sys
import time

import pytest

from giskard.service import hotkeys as H


def test_parse_and_formats():
    assert H.parse_combo("Ctrl+Alt+End") == (frozenset({"ctrl", "alt"}), "end")
    assert H.parse_combo("control + win + escape") == (frozenset({"ctrl", "super"}), "esc")
    assert H.portal_trigger("ctrl+alt+end") == "CTRL+ALT+End"
    assert H.portal_trigger("super+shift+f9") == "SHIFT+LOGO+F9"
    assert H.win_hotkey("ctrl+alt+end") == (0x2 | 0x1 | 0x4000, 0x23)
    for bad in ("end", "ctrl+alt", "ctrl+a+b"):
        with pytest.raises(ValueError):
            H.parse_combo(bad)


live = pytest.mark.skipif(sys.platform != "win32" or os.environ.get("GISKARD_WINDOWS_LIVE") != "1",
                          reason="needs a Windows desktop session")


def _press(combo):
    from giskard.backends.windows import WindowsBackend
    mods, key = H.parse_combo(combo)
    be = WindowsBackend()
    names = [m for m in ("ctrl", "alt", "shift") if m in mods]
    for n in names:
        be.key(n, True)
    t = time.monotonic()
    be.key(key, True)
    be.key(key, False)
    for n in reversed(names):
        be.key(n, False)
    be.close()
    return t


@live
def test_windows_hotkey_fires_fast():
    hits = []
    sc = H.StopShortcut(lambda: hits.append(time.monotonic()))
    assert sc.start(), sc.error
    try:
        t = _press(H.DEFAULT_STOP)
        deadline = time.monotonic() + 2
        while not hits and time.monotonic() < deadline:
            time.sleep(0.005)
        assert hits, "hotkey never fired"
        print(f"stop shortcut latency: {(hits[0] - t) * 1000:.1f} ms")
        assert hits[0] - t < 0.1
    finally:
        sc.stop()


@live
def test_service_stop_shortcut_cancels_running_job():
    from giskard.service import Service
    from giskard.service.jobs import JobState
    svc = Service("fake", schedules=False)
    svc.start_stop_shortcut(H.DEFAULT_STOP, wait=5)
    try:
        assert svc.shortcut.error is None
        job = svc.queue.submit("screen-sleep", {"seconds": 10})
        while job.state != JobState.RUNNING:
            time.sleep(0.005)
        t = _press(H.DEFAULT_STOP)
        svc.queue.wait(job.id, 2)
        assert job.state == JobState.CANCELLED
        took = job.finished - (time.time() - (time.monotonic() - t))
        print(f"press to cancelled: {took * 1000:.1f} ms")
        assert took < 0.1
        assert svc.stops and svc.stops[0]["cancelled"] >= 1
    finally:
        svc.shortcut.stop()
        svc.queue.shutdown()
