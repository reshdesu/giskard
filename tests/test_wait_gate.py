"""Pausing and cancelling inside a long wait or a recorded delay, not only between steps."""
import pytest

from jander.actions import Bot
from jander.backends.fake import FakeBackend
from jander.vision import NotFound


class Clock:
    def __init__(self): self.t = 0.0
    def __call__(self): return self.t
    def sleep(self, s): self.t += s


def target(tmp_path):
    import cv2
    import numpy as np
    p = tmp_path / "x.png"
    img = np.zeros((12, 12, 3), np.uint8); img[2:10, 2:10] = (10, 200, 30); img[4:8, 4:8] = (240, 20, 200)
    cv2.imwrite(str(p), img)
    return str(p)


def make_bot():
    c = Clock()
    b = Bot(FakeBackend(), poll=0.25, debug_dir=None, sleep=c.sleep, clock=c)
    return b, c


def test_gate_runs_inside_wait_and_paused_time_does_not_count(tmp_path):
    bot, clock = make_bot()
    calls = []

    def gate():
        calls.append(clock.t)
        if len(calls) == 3:
            clock.t += 30.0          # the person used the computer for 30 s
    bot.gate = gate
    with pytest.raises(NotFound):
        bot.wait(target(tmp_path), timeout=1.0)
    assert len(calls) > 3
    assert clock.t >= 31.0 and clock.t < 32.0   # 1 s of looking plus the 30 s pause


def test_cancel_inside_wait_stops_it(tmp_path):
    bot, _ = make_bot()

    class Cancelled(Exception): pass
    n = []

    def gate():
        n.append(1)
        if len(n) == 2:
            raise Cancelled
    bot.gate = gate
    with pytest.raises(Cancelled):
        bot.wait(target(tmp_path), timeout=60.0)


def test_sleep_checks_the_gate_each_poll():
    bot, clock = make_bot()
    seen = []
    bot.gate = lambda: seen.append(clock.t)
    bot.sleep(1.0)
    assert len(seen) == 4 and clock.t == pytest.approx(1.0)


def test_no_gate_behaves_as_before():
    bot, clock = make_bot()
    bot.sleep(2.0)
    assert clock.t == 2.0
