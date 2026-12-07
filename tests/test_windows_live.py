"""Live smoke test of the Windows backend. Runs only on Windows with GISKARD_WINDOWS_LIVE=1
(set in CI on the windows-latest runner, which has an interactive desktop)."""

import os
import sys

import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != "win32" or os.environ.get("GISKARD_WINDOWS_LIVE") != "1",
    reason="needs a Windows desktop session")


def test_capture_and_exact_pointer_move():
    from giskard.backends.windows import WindowsBackend, cursor_pos
    from giskard.geometry import Point

    with WindowsBackend() as be:
        mons = be.monitors()
        assert mons, "no monitors reported"
        f = be.grab()
        assert f.image.shape[0] > 100 and f.image.shape[1] > 100
        r = mons[0].rect
        for p in (Point(r.x + 10, r.y + 10), r.center, Point(r.right - 11, r.bottom - 11)):
            be.move(p)
            got = cursor_pos()
            assert abs(got.x - p.x) <= 1 and abs(got.y - p.y) <= 1, (p, got)


def test_bot_finds_what_it_captured():
    from giskard import Bot, Rect
    from giskard.backends.windows import WindowsBackend

    with Bot(WindowsBackend(), debug_dir=None) as bot:
        f = bot.screenshot()
        c = bot.backend.monitors()[0].rect.center
        crop = f.crop(Rect.around(c, 80, 80)).image
        if crop.std() < 3:
            pytest.skip("screen centre is a flat colour; nothing distinctive to find")
        m = bot.find(crop)
        assert m is not None


def test_idle_clock_and_injected_input():
    """Spike: does our own SendInput reset Windows' idle clock (GetLastInputInfo)?
    The service needs this to tell 'user is away' from 'giskard is moving the mouse'."""
    import ctypes
    import time
    from ctypes import wintypes

    from giskard.backends.windows import WindowsBackend
    from giskard.geometry import Point

    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]

    def idle_ms():
        li = LASTINPUTINFO(ctypes.sizeof(LASTINPUTINFO), 0)
        assert ctypes.windll.user32.GetLastInputInfo(ctypes.byref(li))
        return ctypes.windll.kernel32.GetTickCount() - li.dwTime

    time.sleep(1.5)
    before = idle_ms()
    with WindowsBackend() as be:
        c = be.monitors()[0].rect.center
        be.move(Point(c.x + 3, c.y + 3))
        time.sleep(0.1)
        after = idle_ms()
    import warnings
    warnings.warn(f"SPIKE idle before {before} ms, after our SendInput {after} ms: "
                  f"injected input {'resets' if after < before else 'does not reset'} the idle clock")
    assert before >= 1000
