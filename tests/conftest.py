import cv2
import numpy as np
import pytest

from jander.frame import Frame


def draw_button(img, x, y, w, h, label, bg=(176, 111, 47), fg=(255, 255, 255)):
    cv2.rectangle(img, (x, y), (x + w, y + h), bg, -1)
    cv2.putText(img, label, (x + 8, y + h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.55, fg, 1, cv2.LINE_AA)


def make_screen(popup=True, closes=1, w=1280, h=800):
    """A fake desktop: a window with Save/Cancel buttons and an optional update popup."""
    img = np.full((h, w, 3), (64, 69, 59), np.uint8)
    cv2.rectangle(img, (100, 80), (900, 600), (247, 244, 242), -1)
    cv2.putText(img, "Report", (120, 120), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (51, 35, 27), 2, cv2.LINE_AA)
    for i in range(12):
        cv2.line(img, (120, 160 + i * 25), (120 + (i * 37) % 600 + 100, 160 + i * 25), (200, 195, 190), 2)
    draw_button(img, 700, 540, 90, 36, "Save")
    draw_button(img, 590, 540, 90, 36, "Cancel", bg=(220, 220, 220), fg=(40, 40, 40))
    for i in range(closes):  # identical close crosses
        cx, cy = 880 - i * 300, 100
        cv2.line(img, (cx - 6, cy - 6), (cx + 6, cy + 6), (40, 40, 40), 2)
        cv2.line(img, (cx + 6, cy - 6), (cx - 6, cy + 6), (40, 40, 40), 2)
    if popup:
        cv2.rectangle(img, (400, 250), (800, 420), (255, 255, 255), -1)
        cv2.rectangle(img, (400, 250), (800, 420), (150, 150, 150), 1)
        cv2.putText(img, "An update is ready", (420, 290), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (30, 30, 30), 2, cv2.LINE_AA)
        draw_button(img, 680, 370, 100, 34, "Later")
    return img


@pytest.fixture
def screen():
    return Frame.from_image(make_screen())


@pytest.fixture
def save_button(screen):
    return screen.image[540:577, 700:791].copy()


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture(autouse=True)
def _runs_in_tmp(tmp_path, monkeypatch):
    """Last-run records (Scripts and Failure pages) never land in the real config folder."""
    monkeypatch.setenv("JANDER_RUNS_DIR", str(tmp_path / "runs"))


@pytest.fixture(autouse=True)
def _own_protected_settings(tmp_path_factory, monkeypatch):
    """Tests never read the person's real protected-apps list or switch: a game they are playing
    (or the switch they set) must not change test results. Tests of the guard pass their own paths."""
    d = tmp_path_factory.mktemp("protected")
    (d / "protected.txt").write_text("# test default: nothing protected\n")
    monkeypatch.setattr("jander.protected.list_path", lambda: d / "protected.txt")
    monkeypatch.setattr("jander.protected.switch_path", lambda: d / "protection.txt")
