"""The link between ``giskard record`` and the service, so the edge panel can be the Recorder.

The recorder sends what it has captured so far (a short line per step, and the crop for clicks)
and whether it is paused; the service answers with what the panel asked for since: pause, resume,
undo or stop. One small call every half second while recording; nothing at all when the service
isn't running (recording then works as before, stopped with the stop keys)."""

from __future__ import annotations

import time
from pathlib import Path

from .script import Step

VERBS = {"click": "Click", "double_click": "Double-click", "right_click": "Right-click",
         "type": "Type", "press": "Press", "scroll": "Scroll"}


def describe(step, out_dir: Path) -> dict:
    """What the panel lists for one step. Typed text is never shown, only that something was typed."""
    verb = VERBS.get(step.action, step.action.replace("_", " ").capitalize())
    if step.action in ("click", "double_click", "right_click"):
        return {"verb": verb, "text": "", "crop": str(Path(out_dir) / step.value)}
    if step.action == "type":
        return {"verb": verb, "text": "•" * min(len(str(step.value)), 8) + " (hidden)", "crop": None}
    if step.action == "scroll":
        return {"verb": verb, "text": "down" if step.value > 0 else "up", "crop": None}
    return {"verb": verb, "text": str(step.value), "crop": None}


class RecordLink:
    def __init__(self, builder, call=None, every: float = 0.5, clock=time.monotonic):
        self.builder = builder
        self.call = call if call is not None else _service_call
        self.every = every
        self.clock = clock
        self._last = -1e9
        self.ignore: list[list[int]] = []        # tab and panel rects: clicks there aren't steps
        self.stop_asked = False

    def ignored(self, p) -> bool:
        return any(x <= p.x < x + w and y <= p.y < y + h for x, y, w, h in self.ignore)

    def poll(self, force: bool = False) -> bool:
        """Sync with the service; apply pause, resume and undo. True when the panel asked to stop."""
        now = self.clock()
        if not force and now - self._last < self.every:
            return self.stop_asked
        self._last = now
        b = self.builder
        steps = [describe(s, b.out_dir) for s in b.steps]
        if b._typed:                     # typing still in progress shows too, so Undo drops what's seen
            steps.append(describe(Step("type", "".join(b._typed)), b.out_dir))
        try:
            reply = self.call("recording_sync", steps=steps, paused=b.paused) or {}
        except Exception:  # noqa: BLE001  (no service: keep recording, stop keys still work)
            return self.stop_asked
        cmds = reply.get("cmds", []) if isinstance(reply, dict) else list(reply)
        self.ignore = reply.get("ignore", []) if isinstance(reply, dict) else []
        for c in cmds:
            if c == "pause":
                b.paused = True
            elif c == "resume":
                b.paused = False
            elif c == "undo":
                b.undo()
            elif c == "stop":
                self.stop_asked = True
        if cmds and not self.stop_asked:
            return self.poll(force=True)   # show the result of pause or undo at once
        return self.stop_asked


def _service_call(method: str, **params):
    from .service.client import Client
    with Client(timeout=0.5) as c:
        return c.call(method, **params)
