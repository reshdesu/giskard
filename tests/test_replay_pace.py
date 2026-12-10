"""Replay keeps the pace it was recorded at: each step stores the pause before it, and typing its speed."""

import time

import numpy as np

from giskard.actions import Bot
from giskard.backends.fake import FakeBackend
from giskard.frame import Frame
from giskard.geometry import Point, Rect
from giskard.record import StepBuilder
from giskard.script import Script, Step


class Clock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def _frame():
    img = np.random.default_rng(2).integers(0, 255, (200, 300, 3), dtype=np.uint8)
    return Frame(img, Rect(0, 0, 300, 200))


def test_recording_stores_the_pauses_and_typing_speed(tmp_path):
    clock = Clock()
    b = StepBuilder(tmp_path, clock=clock)
    b.click(_frame(), Point(50, 50))                  # first step: no pause before it
    clock.t += 1.5
    b.click(_frame(), Point(150, 80))
    clock.t += 0.8
    for ch in "abc":
        b.key(ch, True); b.key(ch, False)
        clock.t += 0.2
    clock.t += 2.0                                    # 2.2 s after the last key
    b.key("f5", True)
    s = b.finish()
    assert [st.action for st in s.steps] == ["click", "click", "type", "press"]
    assert "delay" not in s.steps[0].options
    assert s.steps[1].options["delay"] == 1.5
    assert s.steps[2].options == {"delay": 0.8, "interval": 0.2}
    assert s.steps[3].options["delay"] == 2.2


def test_time_paused_is_not_replayed(tmp_path):
    clock = Clock()
    b = StepBuilder(tmp_path, clock=clock)
    b.click(_frame(), Point(50, 50))
    b.paused = True
    clock.t += 30
    b.resume()
    clock.t += 0.5
    b.click(_frame(), Point(150, 80))
    assert "delay" not in b.steps[1].options


def test_replay_waits_the_recorded_pauses():
    steps = [Step("click", [10, 10]), Step("click", [20, 20], {"delay": 0.3}), Step("click", [30, 30], {"delay": 0.4})]
    fake = FakeBackend()
    with Bot(fake) as bot:
        t0 = time.monotonic()
        Script(steps, {}).run(bot)
        took = time.monotonic() - t0
    assert 0.65 <= took < 1.5, took                   # 0.7 s of recorded pauses, not as fast as possible


def test_each_recording_keeps_its_own_crops(tmp_path):
    a = StepBuilder(tmp_path, crop_dir="crops/first")
    b = StepBuilder(tmp_path, crop_dir="crops/second")
    a.click(_frame(), Point(50, 50)); b.click(_frame(), Point(150, 80))
    assert a.steps[0].value == "crops/first/001.png" and b.steps[0].value == "crops/second/001.png"
    assert (tmp_path / a.steps[0].value).exists() and (tmp_path / b.steps[0].value).exists()
