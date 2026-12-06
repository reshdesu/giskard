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
