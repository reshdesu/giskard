"""Edge panel smoke test on a real Windows desktop (CI windows-latest, GISKARD_WINDOWS_LIVE=1).

Launches spikes/edge_panel_window.py, moves the real pointer to the left edge with SendInput,
and checks from screen captures that the panel opens, then hides when the pointer leaves.
Screenshots go to debug/ and are uploaded as CI artifacts.
"""

import json
import os
import subprocess
import sys
import time

import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != "win32" or os.environ.get("GISKARD_WINDOWS_LIVE") != "1",
    reason="needs a Windows desktop session")

HERE = os.path.dirname(os.path.abspath(__file__))
PANEL = os.path.join(HERE, "..", "spikes", "edge_panel_window.py")


def _panel_box(bot):
    from giskard.vision import find_color
    b = find_color(bot.backend.grab(), "#FF00FF", tolerance=10, min_area=2000)
    return max(b, key=lambda r: r.w * r.h) if b else None


def _wait(cond, timeout=3.0):
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        if cond():
            return time.monotonic() - t0
        time.sleep(0.01)
    return None


def test_edge_panel_opens_and_hides(tmp_path):
    pytest.importorskip("PySide6")
    from giskard import Bot
    from giskard.backends.windows import WindowsBackend
    from giskard.geometry import Point

    os.makedirs("debug", exist_ok=True)
    state, log = tmp_path / "state.json", tmp_path / "log.json"
    with Bot(WindowsBackend(), debug_dir="debug") as bot:
        left = min(bot.backend.monitors(), key=lambda m: m.rect.x).rect
        state.write_text(json.dumps({"screen": 0, "edge": "left", "along": 0.5}))
        bot.backend.move(Point(left.x + 800, left.y + left.h / 2))
        proc = subprocess.Popen([sys.executable, PANEL, "--state", str(state), "--log", str(log), "--seconds", "40"])
        try:
            time.sleep(4)
            bot.screenshot(path="debug/win-edge-hidden.png")
            assert _panel_box(bot) is None, "panel visible before the pointer touched the edge"
            opened = 0
            for _ in range(3):
                for x in (200, 80, 20):
                    bot.backend.move(Point(left.x + x, left.y + left.h / 2 + 100))
                    time.sleep(0.02)
                bot.backend.move(Point(left.x, left.y + left.h / 2 + 100))
                if _wait(lambda: (b := _panel_box(bot)) is not None and b.w >= 300):
                    opened += 1
                    bot.screenshot(path="debug/win-edge-open.png")
                bot.backend.move(Point(left.x + 900, left.y + left.h / 2))
                assert _wait(lambda: _panel_box(bot) is None, timeout=4), "panel did not hide"
                time.sleep(0.3)
            assert opened == 3, f"panel opened {opened} of 3 edge touches"
        finally:
            proc.terminate()
            proc.wait(10)
