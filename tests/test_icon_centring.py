"""Every icon button's ink sits on its centre: weighted ink centroid within 0.3 px of the
button's middle across and 0.6 px up/down (a monitor's stand is meant to sit low). A play triangle passes only when optically centred (box nudged
right), so a box-centred triangle that looks off fails here. The region and pixel scores
compare the app with the boards, so an icon off-centre on both alike scored 100 there."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/fidelity"))
pytest.importorskip("PySide6")

LIMIT_X, LIMIT_Y = 0.3, 0.6


def centroid(b):
    img = b.grab().toImage()
    W, H = img.width(), img.height()
    a = np.frombuffer(img.constBits(), np.uint8).reshape(H, img.bytesPerLine() // 4, 4)[:, :W, :3].astype(float)
    d = np.abs(a - a[H // 2, 2]).sum(2)
    d[:2], d[-2:], d[:, :2], d[:, -2:] = 0, 0, 0, 0
    ys, xs = np.nonzero(d > 60)
    w = d[ys, xs]
    return (xs * w).sum() / w.sum() - (W - 1) / 2, (ys * w).sum() / w.sum() - (H - 1) / 2


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_icon_buttons_are_centred(theme):
    from score import app, app_window, focus, one_script, scripts
    from PySide6.QtWidgets import QPushButton
    qa = app()
    off = []
    for setup in (scripts, one_script, focus):
        w = app_window(qa, theme, "gnome", setup, (1280, 800))
        for b in w.findChildren(QPushButton):
            if b.property("kind") == "seg" and b.isVisible():
                cx, cy = centroid(b)
                if abs(cx) > LIMIT_X or abs(cy) > LIMIT_Y:
                    off.append((b.objectName(), round(cx, 2), round(cy, 2)))
        w.close()
    assert not off, f"icons off centre (px): {off}"


def test_groups_and_lone_buttons_line_up():
    """Joined groups are as tall as a lone icon button (segments sit on the outline, no inset ring)."""
    from score import app, app_window, focus, one_script, scripts
    from PySide6.QtWidgets import QFrame, QPushButton
    qa = app()
    bad = []
    for setup in (scripts, one_script, focus):
        w = app_window(qa, "light", "gnome", setup, (1280, 800))
        for g in w.findChildren(QFrame):
            if g.objectName().endswith("-actions") and g.isVisible() and g.height() != 36:
                bad.append((g.objectName(), g.height()))
        for b in w.findChildren(QPushButton):
            if b.property("kind") == "seg" and b.isVisible() and b.height() != 36:
                bad.append((b.objectName(), b.height()))
        w.close()
    assert not bad, bad
