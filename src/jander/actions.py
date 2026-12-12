"""The Bot: what scripts call. Find things on screen and act on them."""

from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path
from typing import Union

import cv2
import numpy as np

from . import keys as K
from .backends.base import Backend
from .frame import Frame
from .geometry import Point, Rect, clamp_to_desktop
from .vision import (Match, NotFound, Template, annotate, best_score, color_matches, colour_share, find,
                     find_all, gauge_level)

Target = Union[str, Path, Template, np.ndarray, Point, tuple]


class Bot:
    """High-level actions over a backend.

    Image targets are template paths, ``Template`` objects or arrays. ``Point`` or ``(x, y)``
    targets are used as they are. Text targets need OCR: ``Bot.click(text="Save")``.
    """

    def __init__(self, backend: Backend, *, threshold: float | None = None, poll: float = 0.25,
                 click_delay: float = 0.05, debug_dir: str | Path | None = "debug",
                 scales: tuple[float, ...] = (1.0,), sleep=time.sleep, clock=time.monotonic,
                 guard=None):
        self.backend = backend
        if guard is None and type(backend).__name__ != "FakeBackend":   # real input: protected apps
            from .protected import Guard
            guard = Guard()
        self.guard = guard
        self.threshold = threshold
        self.poll = poll
        self.click_delay = click_delay
        self.debug_dir = Path(debug_dir) if debug_dir else None
        self.scales = scales
        self._sleep, self._clock = sleep, clock
        self._templates: dict[str, Template] = {}
        self.gate = None          # set while a script runs: stops on cancel, waits while the person is back

    @classmethod
    def connect(cls, backend: str = "auto", backend_options: dict | None = None, **kwargs) -> "Bot":
        from .backends import open_backend
        return cls(open_backend(backend, **(backend_options or {})), **kwargs)

    def close(self) -> None:
        self.backend.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # -- looking -----------------------------------------------------------------------
    def screenshot(self, region=None, path: str | Path | None = None) -> Frame:
        self._safe()
        f = self.backend.grab(Rect.parse(region))
        if path:
            f.save(path)
        return f

    def _template(self, target) -> Template:
        if isinstance(target, (str, Path)):
            key = str(target)
            if key not in self._templates:
                self._templates[key] = Template.load(target)
            return self._templates[key]
        return Template.coerce(target)

    def find(self, target: Target, *, region=None, threshold: float | None = None,
             color: bool = False, frame: Frame | None = None) -> Match | None:
        """Look once. Returns the best match or None."""
        if isinstance(target, (Point, tuple)) and not isinstance(target, np.ndarray):
            p = target if isinstance(target, Point) else Point(*target)
            return Match(Rect(p.x, p.y, 1, 1), 1.0, p)
        self._safe()
        frame = frame or self.backend.grab()
        return find(frame, self._template(target), threshold or self.threshold,
                    Rect.parse(region), self.scales, color)

    def find_all(self, target: Target, *, region=None, threshold: float | None = None,
                 color: bool = False) -> list[Match]:
        self._safe()
        return find_all(self.backend.grab(), self._template(target), threshold or self.threshold,
                        Rect.parse(region), self.scales, color)

    def exists(self, target: Target, **kw) -> bool:
        return self.find(target, **kw) is not None

    def wait(self, target: Target, timeout: float = 10.0, *, region=None,
             threshold: float | None = None, color: bool = False) -> Match:
        """Poll until ``target`` is visible. Raises NotFound after ``timeout`` seconds."""
        deadline = self._clock() + timeout
        frame = None
        while True:
            deadline += self._hold()
            self._safe()
            frame = self.backend.grab()
            m = self.find(target, region=region, threshold=threshold, color=color, frame=frame)
            if m:
                return m
            if self._clock() >= deadline:
                raise self._not_found(target, frame, region, color)
            self._sleep(self.poll)

    def wait_gone(self, target: Target, timeout: float = 10.0, **kw) -> None:
        deadline = self._clock() + timeout
        while self.exists(target, **kw):
            deadline += self._hold()
            if self._clock() >= deadline:
                raise TimeoutError(f"{_describe(target)} still visible after {timeout}s")
            self._sleep(self.poll)

    # -- watching an area (SPEC "Watching an area") ---------------------------------------------
    def _area(self, box, anchor, frame: Frame) -> Rect | None:
        """The box in desktop coords. With ``anchor`` (a template), ``box`` is (dx, dy, w, h) from
        the anchor's top-left, found again in this frame so the box follows the window; None
        while the anchor isn't on screen."""
        b = Rect.parse(box)
        if anchor is None:
            return b
        m = self.find(anchor, frame=frame)
        return None if m is None else Rect(m.rect.x + b.x, m.rect.y + b.y, b.w, b.h)

    def color_share(self, box, colour, *, tolerance: float = 20, anchor: Target | None = None) -> float:
        """Share (0..1) of the area's pixels that look like ``colour`` ('#RRGGBB' or (r, g, b))."""
        self._safe()
        frame = self.backend.grab()
        area = self._area(box, anchor, frame)
        return 0.0 if area is None else colour_share(frame, area, colour, tolerance)

    def gauge(self, box, fill, *, direction: str = "right", tolerance: float = 20,
              anchor: Target | None = None) -> float:
        """How full a straight bar is (0..1); ``box`` covers the whole bar, ``fill`` is its colour."""
        self._safe()
        frame = self.backend.grab()
        area = self._area(box, anchor, frame)
        return 0.0 if area is None else gauge_level(frame, area, fill, direction, tolerance)

    def wait_color(self, box, colour, timeout: float = 10.0, *, share: float = 0.6, until: str = "present",
                   tolerance: float = 20, anchor: Target | None = None) -> float:
        """Wait until at least ``share`` of the area looks like ``colour`` (``until="gone"``: until
        less than that does). Returns the share seen. Raises NotFound after ``timeout``."""
        if until not in ("present", "gone"):
            raise ValueError('until must be "present" or "gone"')

        def measure(frame):
            area = self._area(box, anchor, frame)
            return area, (None if area is None else colour_share(frame, area, colour, tolerance))

        def done(v):
            return v is not None and (v >= share if until == "present" else v < share)
        what = f"{colour} on {'at least' if until == 'present' else 'less than'} {share:.0%} of the area"
        return self._watch(measure, done, timeout, what, box)

    def wait_gauge(self, box, fill, timeout: float = 10.0, *, below: float | None = None,
                   above: float | None = None, direction: str = "right", tolerance: float = 20,
                   anchor: Target | None = None) -> float:
        """Wait until the bar is below (or above) a level, 0..1. Returns the level seen."""
        if (below is None) == (above is None):
            raise ValueError("give one of below= or above=")

        def measure(frame):
            area = self._area(box, anchor, frame)
            return area, (None if area is None else gauge_level(frame, area, fill, direction, tolerance))

        def done(v):
            return v is not None and (v < below if below is not None else v > above)
        what = f"bar {'below' if below is not None else 'above'} {(below if below is not None else above):.0%}"
        return self._watch(measure, done, timeout, what, box)

    def _watch(self, measure, done, timeout: float, what: str, box) -> float:
        """Poll like ``wait``: gate (pause, cancel) each round, paused time not counted."""
        deadline = self._clock() + timeout
        while True:
            deadline += self._hold()
            self._safe()
            frame = self.backend.grab()
            area, value = measure(frame)
            if done(value):
                return value
            if self._clock() >= deadline:
                seen = "the anchor was not on screen" if area is None else f"saw {value:.0%}"
                path = None
                if self.debug_dir is not None:
                    img = annotate(frame, [(area, seen)] if area is not None else [], None)
                    path = self.debug_dir / f"notfound-{datetime.now():%Y%m%d-%H%M%S-%f}.png"
                    path.parent.mkdir(parents=True, exist_ok=True)
                    cv2.imwrite(str(path), img)
                err = NotFound(f"{what} ({seen})", None, path, frame=frame, where=area, target=box)
                err.seen = value
                raise err
            self._sleep(self.poll)

    def pixel(self, x: float, y: float) -> tuple[int, int, int]:
        self._safe()
        return self.backend.grab().pixel(Point(x, y))

    def color_is(self, x: float, y: float, color, tolerance: int = 10) -> bool:
        return color_matches(self.pixel(x, y), color, tolerance)

    def read_text(self, region=None, lang: str = "eng") -> str:
        from .ocr import read_text
        self._safe()
        return read_text(self.backend.grab(Rect.parse(region)), lang=lang)

    def find_text(self, text: str, *, region=None, lang: str = "eng"):
        from .ocr import find_text
        self._safe()
        return find_text(self.backend.grab(), text, region=Rect.parse(region), lang=lang)

    # -- acting ------------------------------------------------------------------------
    def move(self, target: Target, *, offset=(0, 0), timeout: float = 0, **kw) -> Point:
        m = self.wait(target, timeout, **kw) if timeout else self.find(target, **kw)
        if m is None:
            raise self._not_found(target, None, kw.get("region"), kw.get("color", False))
        p = clamp_to_desktop(self.backend.monitors(), m.click + tuple(offset))
        self._safe()
        self.backend.move(p)
        return p

    def click(self, target: Target | None = None, *, button: str = "left", clicks: int = 1,
              offset=(0, 0), timeout: float = 5.0, text: str | None = None, **kw) -> Point:
        """Find ``target`` (waiting up to ``timeout``), move there and click.

        With no target, clicks where the pointer is. ``offset`` shifts the click from the
        match's anchor (centre by default).
        """
        if text is not None:
            deadline = self._clock() + timeout
            while True:
                hits = self.find_text(text, region=kw.get("region"))
                if hits or self._clock() >= deadline:
                    break
                self._sleep(self.poll)
            if not hits:
                raise NotFound(f"text {text!r}")
            target = hits[0].rect.center
        if target is None:
            p = self.backend.pointer() or Point(0, 0)
        else:
            p = self.move(target, offset=offset, timeout=timeout, **kw)
        self._sleep(self.click_delay)
        for _ in range(clicks):
            self._safe()
            self.backend.button(button, True)
            self.backend.button(button, False)
        return p

    def double_click(self, target: Target | None = None, **kw) -> Point:
        return self.click(target, clicks=2, **kw)

    def right_click(self, target: Target | None = None, **kw) -> Point:
        return self.click(target, button="right", **kw)

    def close_popup(self, target: Target, *, timeout: float = 0, **kw) -> bool:
        """Click ``target`` if it is (or within ``timeout`` becomes) visible. Never raises."""
        try:
            m = self.wait(target, timeout, **kw) if timeout else self.find(target, **kw)
        except NotFound:
            return False
        if m is None:
            return False
        self.click(m.click, timeout=0)
        return True

    def drag(self, start: Target, end: Target, *, button: str = "left", steps: int = 10, **kw) -> None:
        a = self.move(start, timeout=kw.pop("timeout", 5.0), **kw)
        mb = self.find(end, **kw)
        if mb is None:
            raise self._not_found(end, None, kw.get("region"), False)
        b = mb.click
        self._safe()
        self.backend.button(button, True)
        for i in range(1, steps + 1):
            t = i / steps
            self.backend.move(Point(a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t))
            self._sleep(0.01)
        self.backend.button(button, False)

    def scroll(self, dy: int = 1, dx: int = 0, at: Target | None = None) -> None:
        if at is not None:
            self.move(at)
        self._safe()
        self.backend.scroll(dx, dy)

    def type(self, text: str, interval: float = 0.0) -> None:
        self._safe()
        self.backend.type_text(text, interval)

    def press(self, combo: str, hold: float = 0.0) -> None:
        """Press a combo like 'ctrl+s', 'alt+f4', 'enter'."""
        names = K.parse_combo(combo)
        self._safe()
        for n in names:
            self.backend.key(n, True)
        if hold:
            self._sleep(hold)
        for n in reversed(names):
            self.backend.key(n, False)

    def launch(self, command) -> int:
        """Start an app; on a private desktop it opens inside that desktop."""
        self._safe()
        return self.backend.launch(command)

    def _safe(self) -> None:
        """Before any click, key or move: refuse while a protected app (a game) is running."""
        if self.guard is not None:
            self.guard.check()

    def _hold(self) -> float:
        """Inside long waits: run the gate (cancel, or pause while the person uses the computer).
        Returns how long it held, so a paused wait doesn't use up its timeout."""
        if self.gate is None:
            return 0.0
        t0 = self._clock()
        self.gate()
        return self._clock() - t0

    def sleep(self, seconds: float) -> None:
        """Sleep, in poll-sized steps while a script runs so a pause or cancel acts at once."""
        if self.gate is None:
            self._sleep(seconds)
            return
        end = self._clock() + seconds
        while (left := end - self._clock()) > 0:
            end += self._hold()
            self._sleep(min(self.poll, max(0.0, end - self._clock())))

    # -- diagnostics -------------------------------------------------------------------
    def _not_found(self, target, frame: Frame | None, region, color: bool) -> NotFound:
        what = _describe(target)
        if frame is None or isinstance(target, (Point, tuple)):
            return NotFound(what)
        region = Rect.parse(region)
        try:
            score, where = best_score(frame, self._template(target), region, self.scales, color)
        except ValueError:
            score, where = None, None
        path = None
        if self.debug_dir is not None:
            boxes = [(where, f"best {score:.2f}")] if where is not None else []
            img = annotate(frame, boxes, region)
            path = self.debug_dir / f"notfound-{datetime.now():%Y%m%d-%H%M%S-%f}.png"
            path.parent.mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(path), img)
        return NotFound(what, score, path, frame=frame, where=where, target=target)


def _describe(target) -> str:
    if isinstance(target, (str, Path)):
        return str(target)
    if isinstance(target, Template):
        return target.name
    return repr(target) if not isinstance(target, np.ndarray) else "template"
