"""Record and replay: turn what the user does into editable steps.

``StepBuilder`` is the platform-independent part: feed it clicks (with the frame the user saw),
keys and scrolls, and it writes crops and steps. At each click it saves a crop around the
pointer, growing it until it is unique on screen, and stores the exact click offset as the
template's anchor. On replay the crop is found again (the button may have moved) and clicked at
the same offset.

``LinuxRecorder`` reads real input through evdev (read only). Wayland doesn't tell clients where
the pointer is; the portal backend gets it from the ScreenCast stream's cursor metadata
(``track_cursor``), so nothing is grabbed and the person's input reaches apps untouched. Where
that isn't available it falls back to grabbing the physical mice (EVIOCGRAB), tracking the
position itself and re-sending moves and clicks through the backend; the kernel drops the grab
when the process exits, however it exits. Keyboards are only read, never grabbed.
"""

from __future__ import annotations

import select
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import keys as K
from .frame import Frame
from .geometry import Point, Rect, clamp_to_desktop
from .script import Script, Step
from .vision import Template, find_all

MODIFIERS = {"ctrl", "rightctrl", "shift", "rightshift", "alt", "rightalt", "super", "rightsuper"}
_SHIFT_KEYS = {"shift", "rightshift"}


@dataclass
class StepBuilder:
    out_dir: Path
    crop_size: int = 64
    max_crop: int = 256
    threshold: float = 0.9
    steps: list[Step] = field(default_factory=list)
    _typed: list[str] = field(default_factory=list)
    _held: set[str] = field(default_factory=set)
    _n: int = 0
    paused: bool = False             # from the panel: keep watching, capture nothing
    clock: object = time.monotonic   # replay keeps the recorded pace: each step stores its delay
    _t_prev: float | None = None     # when the previous step happened
    _t_typed: list = field(default_factory=list)
    crop_dir: str = "crops"          # per recording (crops/<name>), so a new recording never overwrites another's
    screen: tuple[int, int] | None = None   # the desktop size it was recorded at (the Scripts page shows it)

    def __post_init__(self) -> None:
        self.out_dir = Path(self.out_dir)

    # -- events ------------------------------------------------------------------------
    def click(self, frame: Frame, p: Point, button: str = "left", clicks: int = 1) -> Step | None:
        if self.paused:
            return None
        self._flush_typing()
        self._n += 1
        tpl, unique = self._unique_crop(frame, p)
        self.screen = self.screen or (round(frame.rect.w), round(frame.rect.h))
        rel = Path(self.crop_dir) / f"{self._n:03d}.png"
        tpl.save(self.out_dir / rel)
        action = {1: "click", 2: "double_click"}.get(clicks, "click") if button == "left" else (
            "right_click" if button == "right" else "click")
        opts: dict = {}
        if button == "middle":
            opts["button"] = "middle"
        if not unique:
            # Not unique even at max size: pin the search near where it was recorded.
            opts["region"] = [round(v) for v in (p.x - self.max_crop, p.y - self.max_crop,
                                                 2 * self.max_crop, 2 * self.max_crop)]
        step = Step(action, rel.as_posix(), opts)
        self._append(step, self.clock())
        return step

    def key(self, name: str, down: bool) -> None:
        name = K.normalize(name)
        if name in MODIFIERS:
            (self._held.add if down else self._held.discard)(name)
            return
        if not down or self.paused:
            return
        mods = [m for m in ("ctrl", "rightctrl", "alt", "rightalt", "super", "rightsuper") if m in self._held]
        if not mods:
            ch = _key_to_char(name, shift=bool(self._held & _SHIFT_KEYS))
            if ch is not None:
                self._typed.append(ch)
                self._t_typed.append(self.clock())
                return
        self._flush_typing()
        names = [m.replace("right", "") for m in mods] + (["shift"] if self._held & _SHIFT_KEYS else []) + [name]
        self._append(Step("press", "+".join(dict.fromkeys(names))), self.clock())

    def text(self, chars: str) -> None:
        """Characters typed without a key name (e.g. Windows VK_PACKET from an IME or SendInput)."""
        if self.paused:
            return
        self._typed.append(chars)
        self._t_typed.append(self.clock())

    def scroll(self, dy: int, at: Point | None = None) -> None:
        if self.paused:
            return
        self._flush_typing()
        if self.steps and self.steps[-1].action == "scroll" and at is None:
            self.steps[-1].value += dy
            return
        opts = {"at": [round(at.x), round(at.y)]} if at is not None else {}
        self._append(Step("scroll", dy, opts), self.clock())

    def undo(self) -> None:
        """Drop the last step (the panel's Undo last step); its crop file goes too."""
        self._flush_typing()
        if not self.steps:
            return
        s = self.steps.pop()
        if s.action in ("click", "double_click", "right_click"):
            (self.out_dir / s.value).unlink(missing_ok=True)

    def finish(self, name: str | None = None) -> Script:
        self._flush_typing()
        return Script(list(self.steps), {"timeout": 10}, self.out_dir, name,
                      list(self.screen) if self.screen else None)

    # -- helpers -----------------------------------------------------------------------
    def _append(self, step: Step, t: float, last: float | None = None) -> None:
        """Add a step with the pause before it (``delay``), so replay goes at the recorded pace."""
        if self._t_prev is not None and t - self._t_prev >= 0.05:
            step.options["delay"] = round(t - self._t_prev, 2)
        self._t_prev = t if last is None else last
        self.steps.append(step)

    def resume(self) -> None:
        """After a pause: the time spent paused is not a pause to replay."""
        self.paused, self._t_prev = False, None

    def _flush_typing(self) -> None:
        if self._typed:
            ts = self._t_typed or [self.clock()]
            step = Step("type", "".join(self._typed))
            if len(ts) > 1 and ts[-1] > ts[0]:             # typing speed: the average gap between keys
                step.options["interval"] = round((ts[-1] - ts[0]) / (len(ts) - 1), 3)
            self._append(step, ts[0], ts[-1])
            self._typed, self._t_typed = [], []

    def _unique_crop(self, frame: Frame, p: Point) -> tuple[Template, bool]:
        size = self.crop_size
        while True:
            region = Rect.around(p, size, size).intersect(frame.rect)
            assert region is not None
            sub = frame.crop(region)
            ax, ay = frame.to_pixels(p)
            ox, oy = frame.to_pixels(Point(sub.rect.x, sub.rect.y))
            tpl = Template(sub.image, anchor=(ax - ox, ay - oy), scale=frame.scale)
            hits = find_all(frame, tpl, threshold=self.threshold, limit=2)
            if len(hits) <= 1:
                return tpl, True
            if size >= self.max_crop:
                return tpl, False
            size = min(self.max_crop, size * 2)


def _key_to_char(name: str, shift: bool) -> str | None:
    for ch in map(chr, range(32, 127)):
        m = K.char_to_us_key(ch)
        if m == (name, shift):
            return ch
    if name == "enter":
        return "\n"
    if name == "tab" and not shift:
        return "\t"
    return None


# -- live recording (Linux) --------------------------------------------------------------

class LinuxRecorder:
    """Record real input. Stop with ``stop_combo`` (default ctrl+alt+end), the panel or Ctrl+C."""

    def __init__(self, backend, out_dir: str | Path, stop_combo: str = "ctrl+alt+end",
                 speed: float = 1.0, crop_size: int = 64, log=print, link=None, crop_dir: str = "crops"):
        import evdev

        from .record_link import RecordLink

        self.evdev = evdev
        self.backend = backend
        self.builder = StepBuilder(Path(out_dir), crop_size=crop_size, crop_dir=crop_dir)
        self.link = link if link is not None else RecordLink(self.builder)
        self.stop = set(K.parse_combo(stop_combo))
        self.speed = speed
        self.log = log
        self._codes = {v: k for k, v in K.EVDEV.items() if k not in ("print",)}
        e = evdev.ecodes
        self.mice, self.keyboards = [], []
        for path in evdev.list_devices():
            d = evdev.InputDevice(path)
            caps = d.capabilities()
            if "giskard" in d.name:
                continue
            if e.EV_REL in caps and e.BTN_LEFT in caps.get(e.EV_KEY, []):
                self.mice.append(d)
            elif e.KEY_A in caps.get(e.EV_KEY, []) and e.KEY_SPACE in caps.get(e.EV_KEY, []):
                self.keyboards.append(d)
        if not self.mice:
            raise RuntimeError("no mouse found in /dev/input (is the user in the input group?)")

    def run(self) -> Script:
        e = self.evdev.ecodes
        mons = self.backend.monitors()
        pos = self.backend.pointer() or mons[0].rect.center
        self.backend.move(pos)
        held: set[str] = set()
        pending = [0.0, 0.0]
        last_click = (0.0, None)
        watch = bool(getattr(self.backend, "pointer_is_real", False))   # real pointer: don't grab
        if watch:
            self.log(f"recording (watching the real pointer). Stop with {'+'.join(sorted(self.stop))}")
        else:
            for m in self.mice:
                m.grab()
            self.log(f"recording; {len(self.mice)} mouse/mice grabbed. Stop with {'+'.join(sorted(self.stop))}")
        try:
            devices = {d.fd: d for d in self.mice + self.keyboards}
            while True:
                r, _, _ = select.select(list(devices), [], [], 0.5)
                if self.link.poll(force=not r):
                    return self._finish()
                for fd in r:
                    dev = devices[fd]
                    for ev in dev.read():
                        if dev in self.mice and watch:
                            if ev.type == e.EV_REL and ev.code == e.REL_WHEEL:
                                self.builder.scroll(-ev.value)
                            elif ev.type == e.EV_KEY and ev.code in (e.BTN_LEFT, e.BTN_RIGHT, e.BTN_MIDDLE) and ev.value == 1:
                                button = {e.BTN_LEFT: "left", e.BTN_RIGHT: "right", e.BTN_MIDDLE: "middle"}[ev.code]
                                at = self.backend.pointer()
                                if at is None:
                                    self.log("  click skipped: pointer position not known yet")
                                    continue
                                last_click = self._record_click(button, at, last_click)
                        elif dev in self.mice:
                            if ev.type == e.EV_REL and ev.code in (e.REL_X, e.REL_Y):
                                pending[ev.code == e.REL_Y] += ev.value * self.speed
                            elif ev.type == e.EV_REL and ev.code == e.REL_WHEEL:
                                self.backend.scroll(0, -ev.value)
                                self.builder.scroll(-ev.value)
                            elif ev.type == e.EV_REL and ev.code == e.REL_HWHEEL:
                                self.backend.scroll(ev.value, 0)
                            elif ev.type == e.EV_SYN and (pending[0] or pending[1]):
                                pos = clamp_to_desktop(mons, Point(pos.x + pending[0], pos.y + pending[1]))
                                pending = [0.0, 0.0]
                                self.backend.move(pos)
                            elif ev.type == e.EV_KEY and ev.code in (e.BTN_LEFT, e.BTN_RIGHT, e.BTN_MIDDLE):
                                button = {e.BTN_LEFT: "left", e.BTN_RIGHT: "right", e.BTN_MIDDLE: "middle"}[ev.code]
                                if ev.value == 1:
                                    last_click = self._record_click(button, pos, last_click)
                                if ev.value in (0, 1):
                                    self.backend.button(button, ev.value == 1)
                        elif ev.type == e.EV_KEY and ev.value in (0, 1):
                            name = self._codes.get(ev.code)
                            if name is None:
                                continue
                            (held.add if ev.value else held.discard)(name)
                            if self.stop <= held:
                                return self._finish()
                            self.builder.key(name, ev.value == 1)
        except KeyboardInterrupt:
            return self._finish()
        finally:
            if not watch:
                for m in self.mice:
                    try:
                        m.ungrab()
                    except OSError:
                        pass

    def _record_click(self, button: str, pos: Point, last_click):
        """A press at ``pos``: a new click step, or turn the last click into a double click."""
        if self.builder.paused:
            return last_click
        self.link.poll(force=True)             # fresh tab and panel position
        if self.link.ignored(pos):             # a click on giskard's own tab or panel
            return last_click
        frame = self.backend.grab()
        now = time.monotonic()
        t0, prev = last_click
        if (button == "left" and prev is not None and now - t0 < 0.4
                and abs(prev.x - pos.x) < 4 and abs(prev.y - pos.y) < 4
                and self.builder.steps and self.builder.steps[-1].action == "click"):
            self.builder.steps[-1].action = "double_click"
        else:
            step = self.builder.click(frame, pos, button)
            self.log(f"  {step.action} {step.value} at {pos.rounded()}")
        return now, pos

    def _finish(self) -> Script:
        # Drop the start of the stop combo that was recorded as typing/presses.
        s = self.builder.finish()
        while s.steps and s.steps[-1].action == "press" and set(K.parse_combo(s.steps[-1].value)) <= self.stop:
            s.steps.pop()
        return s
