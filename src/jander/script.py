"""The YAML step format that record-and-replay writes and people edit.

```yaml
jander: 1
defaults: {threshold: 0.88, timeout: 10}
screen: [1920, 1080]            # the desktop size it was recorded at
steps:
  - click: crops/001.png        # a picture: find it, click its anchor
  - click: [640, 400]           # a point in desktop pixels
    button: right
  - wait: crops/done.png
    timeout: 30
  - type: "hello world\\n"
  - press: ctrl+s
  - close_popup: crops/x.png    # click if present, carry on if not
  - wait_gone: crops/spinner.png
  - scroll: 3                   # wheel clicks, positive is down
  - click_text: Save            # needs OCR
  - sleep: 0.5
  - launch: gnome-calculator    # start an app (in a private desktop: inside it, with a throwaway home)
```

Image paths are relative to the script file. Any step can carry ``region: [x, y, w, h]``,
``threshold``, ``timeout``, ``offset: [dx, dy]`` and ``optional: true`` (skip if not found).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import time
import yaml

from .actions import Bot
from .geometry import Point
from .vision import DEFAULT_THRESHOLD, NotFound

VERSION = 1
ACTIONS = ("click", "double_click", "right_click", "move", "wait", "wait_gone", "close_popup",
           "type", "press", "scroll", "sleep", "click_text", "launch", "wait_color", "wait_gauge")
_IMAGE_ACTIONS = {"click", "double_click", "right_click", "move", "wait", "wait_gone", "close_popup"}


class ScriptError(ValueError):
    pass


@dataclass
class Step:
    action: str
    value: Any
    options: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {self.action: self.value, **self.options}

    @classmethod
    def from_dict(cls, d: dict, index: int = 0) -> "Step":
        found = [k for k in d if k in ACTIONS]
        if len(found) != 1:
            raise ScriptError(f"step {index + 1}: expected exactly one action out of {', '.join(ACTIONS)}; got {d}")
        a = found[0]
        opts = {k: v for k, v in d.items() if k != a}
        if a in ("wait_color", "wait_gauge") and "box" not in opts:
            raise ScriptError(f"step {index + 1}: {a} needs box: x,y,w,h (from the anchor's top-left with anchor:)")
        if a == "wait_gauge" and ("below" in opts) == ("above" in opts):
            raise ScriptError(f"step {index + 1}: wait_gauge needs one of below: or above: (0 to 1)")
        return cls(a, d[a], opts)


@dataclass
class Script:
    steps: list[Step] = field(default_factory=list)
    defaults: dict = field(default_factory=dict)
    base: Path = Path(".")
    name: str | None = None
    screen: list | None = None        # [w, h] it was recorded at

    @classmethod
    def load(cls, path: str | Path) -> "Script":
        path = Path(path)
        return cls.parse(path.read_text(), base=path.parent, name=path.stem)

    @classmethod
    def parse(cls, text: str, base: Path = Path("."), name: str | None = None) -> "Script":
        d = yaml.safe_load(text) or {}
        if isinstance(d, list):
            d = {"steps": d}
        if d.get("jander", VERSION) > VERSION:
            raise ScriptError(f"script format {d['jander']} is newer than this jander ({VERSION})")
        steps = [Step.from_dict(s, i) for i, s in enumerate(d.get("steps") or [])]
        return cls(steps, d.get("defaults") or {}, base, d.get("name", name), d.get("screen"))

    def dump(self) -> str:
        d: dict = {"jander": VERSION}
        if self.name:
            d["name"] = self.name
        if self.screen:
            d["screen"] = list(self.screen)
        if self.defaults:
            d["defaults"] = self.defaults
        d["steps"] = [s.to_dict() for s in self.steps]
        return yaml.safe_dump(d, sort_keys=False, allow_unicode=True, width=100)

    def save(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.dump())
        return path

    # -- running -----------------------------------------------------------------------
    def _target(self, value):
        if isinstance(value, (list, tuple)) and len(value) == 2 and all(isinstance(v, (int, float)) for v in value):
            return Point(float(value[0]), float(value[1]))
        if isinstance(value, str):
            return self.base / value
        raise ScriptError(f"bad target {value!r}: give an image path or [x, y]")

    def run(self, bot: Bot, log: Callable[[str], None] = lambda s: None,
            check: Callable[[], None] = lambda: None,
            on_step: Callable[[int, "Step"], None] = lambda i, s: None, start: int = 0) -> None:
        """Run every step from ``start`` (0-based). ``check`` is called before each step; it raises to
        stop the run. ``on_step(index, step)`` is told which step is about to run (the dashboard shows it)."""
        t_prev = None
        for i, step in enumerate(self.steps):
            if i < start:
                continue
            check()
            on_step(i, step)
            opts = {**self.defaults, **step.options}
            optional = opts.pop("optional", False)
            delay = float(opts.pop("delay", 0) or 0)     # recorded time since the previous step began
            if delay > 0:                                 # finding the target counts toward it
                left = delay - (time.monotonic() - t_prev) if t_prev is not None else delay
                if left > 0:
                    bot.sleep(left)
            t_prev = time.monotonic()
            label = f"{i + 1}/{len(self.steps)} {step.action}: {step.value}"
            log(label)
            try:
                self._run_step(bot, step, opts)
            except NotFound as e:
                if optional:
                    log(f"  skipped ({e})")
                    continue
                err = NotFound(f"step {label}", e.best, e.debug_path, frame=e.frame, where=e.where,
                               threshold=float(opts.get("threshold", DEFAULT_THRESHOLD)), target=e.target, step=i)
                err.waited = float(opts.get("timeout", 10.0))
                raise err from e

    def _run_step(self, bot: Bot, step: Step, opts: dict) -> None:
        a, v = step.action, step.value
        look = {k: opts[k] for k in ("region", "threshold", "color") if k in opts}
        timeout = opts.get("timeout", 10.0)
        if a in _IMAGE_ACTIONS:
            target = self._target(v)
            if a in ("click", "double_click", "right_click"):
                getattr(bot, a)(target, offset=tuple(opts.get("offset", (0, 0))), timeout=timeout,
                                **({"button": opts["button"]} if "button" in opts and a == "click" else {}),
                                **look)
            elif a == "move":
                bot.move(target, offset=tuple(opts.get("offset", (0, 0))), timeout=timeout, **look)
            elif a == "wait":
                bot.wait(target, timeout, **look)
            elif a == "wait_gone":
                bot.wait_gone(target, timeout, **look)
            elif a == "close_popup":
                bot.close_popup(target, timeout=opts.get("timeout", 0), **look)
        elif a == "type":
            bot.type(str(v), float(opts.get("interval", 0.0)))
        elif a == "press":
            bot.press(str(v), float(opts.get("hold", 0.0)))
        elif a == "scroll":
            bot.scroll(int(v), int(opts.get("dx", 0)),
                       self._target(opts["at"]) if "at" in opts else None)
        elif a == "sleep":
            bot.sleep(float(v))
        elif a == "launch":
            bot.launch(v)
        elif a in ("wait_color", "wait_gauge"):      # value: the colour; box: the area (SPEC "Watching an area")
            watch = {"tolerance": float(opts.get("tolerance", 20)),
                     "anchor": self._target(opts["anchor"]) if "anchor" in opts else None}
            if a == "wait_color":
                bot.wait_color(opts["box"], str(v), timeout, share=float(opts.get("share", 0.6)),
                               until=str(opts.get("until", "present")), **watch)
            else:
                level = {k: float(opts[k]) for k in ("below", "above") if k in opts}
                bot.wait_gauge(opts["box"], str(v), timeout, direction=str(opts.get("direction", "right")),
                               **level, **watch)
        elif a == "click_text":
            bot.click(text=str(v), timeout=timeout, **({"region": opts["region"]} if "region" in opts else {}))


def trash_script(path: "Path") -> list:
    """Move a script and its own pictures folder (crops/<name>, next to it) to the desktop's
    Trash, so it can be restored. Returns the paths moved. Shared old-style crops stay."""
    from pathlib import Path as _P
    path = _P(path)
    moved = []
    for p in (path, path.parent / "crops" / path.stem):
        if p.exists():
            _to_trash(p)
            moved.append(p)
    return moved


def _to_trash(p) -> None:
    from PySide6.QtCore import QFile
    ok = QFile.moveToTrash(str(p))
    if isinstance(ok, tuple):
        ok = ok[0]
    if not ok:
        raise OSError(f"could not move {p} to the Trash")
