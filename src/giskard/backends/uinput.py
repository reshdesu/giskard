"""Linux input fallback: a uinput virtual device (absolute pointer + keyboard).

The pointer registers as an absolute device spanning the whole desktop, like a tablet, so
moves land exactly and pointer acceleration doesn't apply. Needs write access to /dev/uinput
(a systemd ``uaccess`` ACL or the ``input`` group). It does not capture: pair it with a capture
backend through ``Combined``.
"""

from __future__ import annotations

import time

from .. import keys as K
from ..frame import Frame
from ..geometry import Monitor, Point, Rect, clamp_to_desktop, desktop_bounds
from .base import Backend

ABS_MAX = 65535


class UinputInput:
    def __init__(self, monitors: list[Monitor], name: str = "giskard virtual input"):
        from evdev import AbsInfo, UInput, ecodes as e

        self.e = e
        self.monitors = monitors
        self.bounds = desktop_bounds(monitors)
        key_codes = sorted(set(K.EVDEV.values()))
        self.kbd = UInput({e.EV_KEY: key_codes}, name=name + " keyboard")
        absinfo = AbsInfo(value=0, min=0, max=ABS_MAX, fuzz=0, flat=0, resolution=0)
        self.ptr = UInput({
            e.EV_KEY: [e.BTN_LEFT, e.BTN_RIGHT, e.BTN_MIDDLE],
            e.EV_ABS: [(e.ABS_X, absinfo), (e.ABS_Y, absinfo)],
            e.EV_REL: [e.REL_WHEEL, e.REL_HWHEEL],
        }, name=name + " pointer", input_props=[e.INPUT_PROP_DIRECT])
        self._pointer: Point | None = None
        time.sleep(0.3)  # give the compositor time to pick the new devices up

    def move(self, p: Point) -> None:
        p = clamp_to_desktop(self.monitors, p)
        b = self.bounds
        ax = round((p.x - b.x) / max(1.0, b.w - 1) * ABS_MAX)
        ay = round((p.y - b.y) / max(1.0, b.h - 1) * ABS_MAX)
        self.ptr.write(self.e.EV_ABS, self.e.ABS_X, ax)
        self.ptr.write(self.e.EV_ABS, self.e.ABS_Y, ay)
        self.ptr.syn()
        self._pointer = p

    def button(self, button: str, down: bool) -> None:
        code = {"left": self.e.BTN_LEFT, "right": self.e.BTN_RIGHT, "middle": self.e.BTN_MIDDLE}[button]
        self.ptr.write(self.e.EV_KEY, code, 1 if down else 0)
        self.ptr.syn()

    def scroll(self, dx: int = 0, dy: int = 0) -> None:
        if dy:
            self.ptr.write(self.e.EV_REL, self.e.REL_WHEEL, -int(dy))  # REL_WHEEL > 0 is up
        if dx:
            self.ptr.write(self.e.EV_REL, self.e.REL_HWHEEL, int(dx))
        self.ptr.syn()

    def key(self, name: str, down: bool) -> None:
        self.kbd.write(self.e.EV_KEY, K.evdev_code(name), 1 if down else 0)
        self.kbd.syn()

    def close(self) -> None:
        self.kbd.close()
        self.ptr.close()


class Combined(Backend):
    """Capture from one backend, input through uinput."""

    name = "uinput"

    def __init__(self, capture: Backend):
        self.capture = capture
        self.input = UinputInput(capture.monitors())

    def monitors(self) -> list[Monitor]:
        return self.capture.monitors()

    def grab(self, region: Rect | None = None) -> Frame:
        return self.capture.grab(region)

    def move(self, p: Point) -> None:
        self.input.move(p)

    def button(self, button: str, down: bool) -> None:
        self.input.button(button, down)

    def scroll(self, dx: int = 0, dy: int = 0) -> None:
        self.input.scroll(dx, dy)

    def key(self, name: str, down: bool) -> None:
        self.input.key(name, down)

    def pointer(self) -> Point | None:
        return self.input._pointer

    def close(self) -> None:
        self.input.close()
        self.capture.close()
