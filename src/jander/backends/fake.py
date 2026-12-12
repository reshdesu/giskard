"""A backend made of saved screenshots that records every input call. For tests and dry runs."""

from __future__ import annotations

from pathlib import Path
from typing import Callable

import numpy as np

from ..frame import Frame
from ..geometry import Monitor, Point, Rect
from .base import Backend


class FakeBackend(Backend):
    """Serves frames from a list (or a callback) and logs input as tuples in ``events``.

    ``frames`` advance one per ``grab()`` and the last one repeats, so a test can script
    "popup appears on the third look". ``on_input`` lets a test change the screen in response to
    input (for example swap to the next frame after a click).
    """

    name = "fake"

    def __init__(self, frames: "list[Frame | np.ndarray | str | Path] | Frame | None" = None,
                 monitors: list[Monitor] | None = None,
                 on_input: Callable[["FakeBackend", tuple], None] | None = None):
        if frames is None:
            frames = [np.zeros((1080, 1920, 3), np.uint8)]
        if not isinstance(frames, list):
            frames = [frames]
        self.frames = [self._as_frame(f) for f in frames]
        self._monitors = monitors or (self.frames[0].monitors or
                                      [Monitor("fake", self.frames[0].rect, self.frames[0].scale)])
        self.index = 0
        self.grabs = 0
        self.events: list[tuple] = []
        self.on_input = on_input
        self._pointer = Point(0, 0)

    @staticmethod
    def _as_frame(f) -> Frame:
        if isinstance(f, Frame):
            return f
        if isinstance(f, (str, Path)):
            return Frame.load(f)
        return Frame.from_image(f)

    def monitors(self) -> list[Monitor]:
        return list(self._monitors)

    def grab(self, region: Rect | None = None) -> Frame:
        f = self.frames[min(self.index, len(self.frames) - 1)]
        self.index += 1
        self.grabs += 1
        return f.crop(region) if region is not None else f

    def show(self, i: int) -> None:
        """Jump to frame ``i`` (it is served by the next grab)."""
        self.index = i

    def _log(self, ev: tuple) -> None:
        self.events.append(ev)
        if self.on_input:
            self.on_input(self, ev)

    def move(self, p: Point) -> None:
        self._pointer = p
        self._log(("move", round(p.x, 2), round(p.y, 2)))

    def button(self, button: str, down: bool) -> None:
        self._log(("button", button, down))

    def scroll(self, dx: int = 0, dy: int = 0) -> None:
        self._log(("scroll", dx, dy))

    def key(self, name: str, down: bool) -> None:
        self._log(("key", name, down))

    def type_text(self, text: str, interval: float = 0.0) -> None:
        self._log(("type", text))

    def launch(self, command) -> int:
        self._log(("launch", command))
        return 0

    def pointer(self) -> Point | None:
        return self._pointer

    def clicks(self) -> list[tuple[float, float, str]]:
        """(x, y, button) for each completed click, from the event log."""
        out, pos = [], (0.0, 0.0)
        for ev in self.events:
            if ev[0] == "move":
                pos = (ev[1], ev[2])
            elif ev[0] == "button" and ev[2] is False:
                out.append((pos[0], pos[1], ev[1]))
        return out
