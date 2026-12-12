"""`jander mcp`: a Model Context Protocol server on stdio, so agents can use jander.

Off by default: it only runs when the person adds ``jander mcp`` to an agent's config. It is a
thin front door: every tool call goes to the jander service, so agents share the same queue,
screen lock, "person is back" pause and stop shortcut as everyone else (stop wins).

Guards for the screen tools (screenshot, find, click, type, press, drag, scroll, run_script):

- **Consent per agent, on first use.** The agent's name comes from the MCP handshake. If the
  agent app supports MCP elicitation, the person is asked there (the model can't answer it);
  otherwise the tool says to run ``jander agents allow "<name>"``. Answers live in
  ``agents.json`` in jander's config folder.
- **Stop shortcut.** Ctrl+Alt+End cancels the agent's running job *and* holds agent input until
  the person runs ``jander agents resume``. An agent can't resume itself.

No MCP library is needed (works offline): newline-delimited JSON-RPC 2.0, as in the MCP stdio
transport. Coordinates are desktop logical pixels, the same as in scripts.
"""

from __future__ import annotations

import base64
import json
import os
import sys
import time
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, TextIO

from . import __version__

PROTOCOL = "2025-06-18"
SHOT_MAX = 1568              # longest side of a screenshot sent to an agent (vision models resize above this)
TYPE_CHUNK = 16              # characters typed between stop checks

_OBJ = {"type": "object"}
_XY = {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 2}
_REGION = {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4,
           "description": "[x, y, width, height] in desktop pixels; default the whole desktop"}
_WAIT = {"type": "number", "description": "Seconds to wait for the screen at most (default 30)"}
_RO = {"readOnlyHint": True, "openWorldHint": False}
_ACT = {"readOnlyHint": False, "destructiveHint": True, "openWorldHint": False}


def _tool(name, description, props=None, required=(), annotations=None):
    schema = {**_OBJ, "properties": props or {}}
    if required:
        schema["required"] = list(required)
    t = {"name": name, "description": description, "inputSchema": schema}
    if annotations:
        t["annotations"] = annotations
    return t


TOOLS = [
    _tool("jander_status", "Is the jander service running, what is queued, is the person using the computer, "
          "and is agent input on hold.", annotations=_RO),
    _tool("jander_screenshot",
          "Capture the screen (or a region). Returns a PNG and how its pixels map to desktop coordinates. "
          "Prefer jander_find for locating things: it is faster and returns exact coordinates.",
          {"region": _REGION, "max_size": {"type": "integer", "description": f"Longest side in pixels (default {SHOT_MAX})"},
           "format": {"type": "string", "enum": ["png", "jpeg"],
                      "description": "png (default, sharp text) or jpeg (about 10x faster to make, slightly soft)"},
           "timeout": _WAIT}, annotations=_RO),
    _tool("jander_find",
          "Find an image (a saved PNG crop) or text (OCR) on screen. Returns matches with desktop "
          "coordinates and scores, best first, or the best score when nothing passes the threshold.",
          {"image": {"type": "string", "description": "Absolute path of a PNG template"},
           "text": {"type": "string", "description": "Words to find (needs OCR installed)"},
           "region": _REGION, "threshold": {"type": "number", "description": "0..1, default 0.88"},
           "all": {"type": "boolean", "description": "Every match instead of the best (default false)"},
           "timeout": _WAIT}, annotations=_RO),
    _tool("jander_area",
          "Measure an area of the screen now: the share of its pixels that look like a colour, or, with "
          "gauge, how full a straight bar is (0..1). Use for state changes a picture can't catch: a light "
          "turning red, a health or progress bar draining. Poll it to wait; scripts have wait_color and wait_gauge.",
          {"region": {**_REGION, "description": "The area [x, y, w, h] in desktop points (for a gauge: the whole bar)"},
           "colour": {"type": "string", "description": "'#RRGGBB' (for a gauge: the filled part's colour)"},
           "gauge": {"type": "boolean", "description": "Measure a bar's level instead of a colour share"},
           "direction": {"type": "string", "enum": ["right", "left", "up", "down"],
                         "description": "The way the bar grows as it fills (default right)"},
           "tolerance": {"type": "number", "description": "0 strict .. 100 loose (default 20)"},
           "timeout": _WAIT}, ["region", "colour"], _RO),
    _tool("jander_click",
          "Move to and click a point [x, y], an image (absolute PNG path) or text on screen. "
          "Image and text targets are waited for up to 'within' seconds.",
          {"at": _XY, "image": {"type": "string"}, "text": {"type": "string"},
           "button": {"type": "string", "enum": ["left", "right", "middle"]},
           "clicks": {"type": "integer", "minimum": 1, "maximum": 3},
           "offset": _XY, "region": _REGION,
           "within": {"type": "number", "description": "Seconds to wait for an image or text target (default 5)"},
           "timeout": _WAIT}, annotations=_ACT),
    _tool("jander_type", "Type text into whatever has focus.",
          {"text": {"type": "string"}, "timeout": _WAIT}, ["text"], _ACT),
    _tool("jander_press", "Press a key or combo, such as 'enter', 'ctrl+s', 'alt+tab'.",
          {"keys": {"type": "string"}, "timeout": _WAIT}, ["keys"], _ACT),
    _tool("jander_drag", "Drag with the left button from one point to another (desktop coordinates).",
          {"start": _XY, "end": _XY, "timeout": _WAIT}, ["start", "end"], _ACT),
    _tool("jander_scroll", "Scroll the wheel: dy > 0 scrolls down. Optionally move to [x, y] first.",
          {"dy": {"type": "integer"}, "dx": {"type": "integer"}, "at": _XY, "timeout": _WAIT}, ["dy"], _ACT),
    _tool("jander_save_template",
          "Save a region of the screen as a PNG template, so scripts and jander_find can target it later "
          "(teach once, replay fast).",
          {"region": _REGION, "path": {"type": "string", "description": "Absolute .png path to write"},
           "timeout": _WAIT}, ["region", "path"],
          {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False}),
    _tool("jander_list_scripts", "List saved jander YAML scripts.",
          {"folder": {"type": "string", "description": "Folder to list (default jander's scripts folder)"}},
          annotations=_RO),
    _tool("jander_run_script",
          "Queue a jander YAML script to run on the screen. Screen jobs run one at a time and pause "
          "while the person uses the computer.",
          {"path": {"type": "string", "description": "Absolute path of the .yaml script"},
           "wait": {"type": "boolean", "description": "Wait for it to finish (default false)"},
           "timeout": {"type": "number", "description": "Seconds to wait at most (default 300)"}},
          ["path"], _ACT),
    _tool("jander_jobs", "List jander jobs and their states.", annotations=_RO),
    _tool("jander_job", "One job's state, result, error and log.",
          {"id": {"type": "integer"}}, ["id"], _RO),
    _tool("jander_cancel", "Cancel one job.", {"id": {"type": "integer"}}, ["id"],
          {"readOnlyHint": False, "destructiveHint": False}),
    _tool("jander_stop_all", "Stop everything jander is doing.",
          annotations={"readOnlyHint": False, "destructiveHint": False}),
    _tool("jander_schedules", "List scheduled jobs and their next run.", annotations=_RO),
]
TOOL_NAMES = {t["name"] for t in TOOLS}
# tools that see or drive the screen: need the person's OK for this agent
SCREEN_TOOLS = {"jander_screenshot", "jander_find", "jander_area", "jander_click", "jander_type", "jander_press",
                "jander_drag", "jander_scroll", "jander_save_template", "jander_run_script"}


# -- where things live ------------------------------------------------------------------------
def config_dir() -> Path:
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA", Path.home())) / "jander"
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "jander"


def scripts_dir() -> Path:
    return Path(os.environ["JANDER_SCRIPTS_DIR"]) if os.environ.get("JANDER_SCRIPTS_DIR") else config_dir() / "scripts"


class Consent:
    """Which agents the person let use the screen. ``agents.json``: {"allowed": {name: iso time}}."""

    def __init__(self, path: Path | None = None):
        self.path = path or (Path(os.environ["JANDER_AGENTS_FILE"]) if os.environ.get("JANDER_AGENTS_FILE")
                             else config_dir() / "agents.json")

    def _load(self) -> dict:
        try:
            return json.loads(self.path.read_text())
        except (OSError, ValueError):
            return {"allowed": {}}

    def allowed(self) -> dict[str, str]:
        return dict(self._load().get("allowed", {}))

    def is_allowed(self, name: str) -> bool:
        return name in self.allowed()

    def set(self, name: str, allowed: bool) -> None:
        d = self._load()
        d.setdefault("allowed", {})
        if allowed:
            d["allowed"][name] = datetime.now(UTC).isoformat(timespec="seconds")
        else:
            d["allowed"].pop(name, None)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, indent=1))
        if sys.platform != "win32":
            os.chmod(tmp, 0o600)
        os.replace(tmp, self.path)


# -- what an agent job does (runs inside the service, on its screen thread) -------------------
def run_op(bot, p: dict, check: Callable[[], None] = lambda: None) -> Any:
    """One agent action on ``bot``. ``check`` raises when the job is cancelled (stop shortcut)."""
    import cv2

    from .geometry import Point, Rect
    from .vision import Template

    op = p["op"]
    region = Rect.parse(p.get("region"))
    if op == "screenshot":
        f = bot.screenshot(region)
        img = f.image
        h, w = img.shape[:2]
        k = min(1.0, int(p.get("max_size") or SHOT_MAX) / max(w, h))
        if k < 1.0:
            img = cv2.resize(img, (max(1, round(w * k)), max(1, round(h * k))), interpolation=cv2.INTER_AREA)
        jpeg = p.get("format") == "jpeg"
        ok, data = (cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 90]) if jpeg
                    else cv2.imencode(".png", img, [cv2.IMWRITE_PNG_COMPRESSION, 1]))
        if not ok:
            raise RuntimeError("could not encode the screenshot")
        return {"data": base64.b64encode(data.tobytes()).decode(), "mime": "image/jpeg" if jpeg else "image/png", "x": f.rect.x, "y": f.rect.y,
                "width": f.rect.w, "height": f.rect.h, "image_width": img.shape[1],
                "image_height": img.shape[0], "scale": img.shape[1] / f.rect.w}
    if op == "find":
        if p.get("text"):
            hits = bot.find_text(p["text"], region=region)
            return {"matches": [{"x": w.rect.center.x, "y": w.rect.center.y, "rect": _rect(w.rect),
                                 "text": w.text, "score": round(w.confidence / 100, 3)} for w in hits]}
        if not p.get("image"):
            raise ValueError("give image or text")
        thr = p.get("threshold")
        ms = (bot.find_all(p["image"], region=region, threshold=thr) if p.get("all")
              else [m for m in [bot.find(p["image"], region=region, threshold=thr)] if m])
        out: dict = {"matches": [{"x": m.click.x, "y": m.click.y, "rect": _rect(m.rect),
                                  "score": round(m.score, 3)} for m in ms]}
        if not ms:
            from .vision import best_score
            score, where = best_score(bot.backend.grab(), bot._template(p["image"]), region, bot.scales, False)
            out["best"] = {"score": round(score, 3), "rect": _rect(where) if where is not None else None}
        return out
    if op == "area":
        if region is None:
            raise ValueError("give region [x, y, w, h]")
        t = float(p.get("tolerance", 20))
        if p.get("gauge"):
            return {"level": round(bot.gauge(region, p["colour"], direction=p.get("direction", "right"), tolerance=t), 3)}
        return {"share": round(bot.color_share(region, p["colour"], tolerance=t), 3)}
    if op == "click":
        target = Point(*p["at"]) if p.get("at") else p.get("image")
        pt = bot.click(target, button=p.get("button", "left"), clicks=int(p.get("clicks", 1)),
                       offset=tuple(p.get("offset") or (0, 0)), timeout=float(p.get("within", 5)),
                       text=p.get("text"), **({"region": region} if region else {}))
        return {"clicked": [pt.x, pt.y]}
    if op == "move":
        pt = bot.move(Point(*p["at"]))
        return {"pointer": [pt.x, pt.y]}
    if op == "type":
        text = str(p["text"])
        for i in range(0, len(text), TYPE_CHUNK):
            check()
            bot.type(text[i:i + TYPE_CHUNK])
        return {"typed": len(text)}
    if op == "press":
        bot.press(str(p["keys"]))
        return {"pressed": p["keys"]}
    if op == "drag":
        bot.drag(Point(*p["start"]), Point(*p["end"]), timeout=0)
        return {"dragged": [list(p["start"]), list(p["end"])]}
    if op == "scroll":
        bot.scroll(int(p["dy"]), int(p.get("dx", 0)), Point(*p["at"]) if p.get("at") else None)
        return {"scrolled": [int(p.get("dx", 0)), int(p["dy"])]}
    if op == "save_template":
        f = bot.screenshot(region)
        path = Template(f.image, scale=f.scale).save(p["path"])
        return {"saved": str(path), "rect": _rect(f.rect)}
    raise ValueError(f"unknown op {op!r}")


def _rect(r) -> list[float]:
    return [r.x, r.y, r.w, r.h]


# -- the MCP side ---------------------------------------------------------------------------
class ServiceLink:
    """One connection to the service, kept open across tool calls (about 1 ms saved per call)
    and reopened once if the service restarted."""

    def __init__(self):
        self._c = None

    def __call__(self, method: str, **params) -> Any:
        from .service import Client
        from .service.client import ServiceError
        for attempt in (0, 1):
            if self._c is None:
                self._c = Client()
            try:
                return self._c.call(method, **params)
            except ServiceError:
                raise
            except (OSError, EOFError):
                self._c = None
                if attempt:
                    raise


class Blocks(list):
    """A tool result that is already MCP content blocks (e.g. an image plus text)."""


class McpServer:
    def __init__(self, call: Callable[..., Any] | None = None, consent: Consent | None = None):
        self.call = call or ServiceLink()
        self.consent = consent or Consent()
        self.agent = "unknown agent"
        self.can_elicit = False
        self._session_answer: dict[str, bool] = {}
        self._out: TextIO | None = None
        self._lines: Iterator[str] | None = None
        self._pending: list[dict] = []
        self._ids = 0

    # -- consent ------------------------------------------------------------------------------
    def _ensure_consent(self) -> None:
        name = self.agent
        if self.consent.is_allowed(name) or self._session_answer.get(name):
            return
        if name in self._session_answer:
            raise PermissionError(f"the person said no to {name} using the screen in this session")
        if self.can_elicit and self._lines is not None:
            r = self.request("elicitation/create", {
                "message": (f"Let {name} see your screen and use your mouse and keyboard through jander? "
                            "Ctrl+Alt+End stops it at any time."),
                "requestedSchema": {**_OBJ, "properties": {"remember": {
                    "type": "boolean", "title": "Remember for this agent", "default": True}}}})
            ok = r.get("action") == "accept"
            self._session_answer[name] = ok
            if ok and (r.get("content") or {}).get("remember", True):
                self.consent.set(name, True)
            if ok:
                return
            raise PermissionError(f"the person said no to {name} using the screen")
        raise PermissionError(
            f"jander needs the person's OK before {name} can see or use the screen. "
            f"Ask them to run this in a terminal: jander agents allow \"{name}\"")

    # -- agent jobs on the service --------------------------------------------------------------
    def _agent_job(self, op: str, args: dict) -> Any:
        params = {k: v for k, v in args.items() if k != "timeout"}
        params.update(op=op, agent=self.agent)
        job = self.call("submit", kind="agent", params=params)
        job = self.call("wait", id=job["id"], timeout=float(args.get("timeout", 30)))
        st = job["state"]
        if st == "done":
            return job["result"]
        if st == "failed":
            raise RuntimeError(job["error"])
        if st == "cancelled":
            raise RuntimeError("cancelled (the person pressed the stop shortcut, or someone cancelled the job)")
        why = "the person is using the computer" if st == "paused" else "another screen job is running"
        return {"waiting": True, "job": job["id"], "state": st,
                "message": f"not done yet: {why}. It runs when free; check with jander_job id={job['id']}."}

    def tool(self, name: str, args: dict) -> Any:
        if name in SCREEN_TOOLS:
            self._ensure_consent()
        if name == "jander_status":
            return self.call("status")
        if name == "jander_screenshot":
            r = self._agent_job("screenshot", args)
            if r.get("waiting"):
                return r
            data, mime = r.pop("data"), r.pop("mime")
            r["how"] = (f"image pixel (px, py) is desktop point ({r['x']} + px / {r['scale']:.4f}, "
                        f"{r['y']} + py / {r['scale']:.4f}); tools take desktop points")
            return Blocks([{"type": "image", "data": data, "mimeType": mime},
                           {"type": "text", "text": json.dumps(r)}])
        if name == "jander_find":
            if args.get("image"):
                args = {**args, "image": str(_existing(args["image"]))}
            return self._agent_job("find", args)
        if name == "jander_area":
            return self._agent_job("area", args)
        if name == "jander_click":
            if sum(bool(args.get(k)) for k in ("at", "image", "text")) != 1:
                raise ValueError("give exactly one of at, image or text")
            if args.get("image"):
                args = {**args, "image": str(_existing(args["image"]))}
            return self._agent_job("click", args)
        if name == "jander_save_template":
            path = Path(args["path"]).expanduser()
            if not path.is_absolute() or path.suffix.lower() != ".png":
                raise ValueError("give an absolute .png path")
            return self._agent_job("save_template", {**args, "path": str(path)})
        if name in ("jander_type", "jander_press", "jander_drag", "jander_scroll"):
            return self._agent_job(name.removeprefix("jander_"), args)
        if name == "jander_list_scripts":
            return list_scripts(Path(args["folder"]).expanduser() if args.get("folder") else scripts_dir())
        if name == "jander_run_script":
            path = _existing(args["path"])
            job = self.call("submit", kind="play", params={"path": str(path), "agent": self.agent})
            if args.get("wait"):
                job = self.call("wait", id=job["id"], timeout=float(args.get("timeout", 300)))
            return job
        if name == "jander_jobs":
            return [{k: j[k] for k in ("id", "kind", "state", "params", "error")} for j in self.call("jobs")]
        if name == "jander_job":
            return self.call("job", id=int(args["id"]))
        if name == "jander_cancel":
            return self.call("cancel", id=int(args["id"]))
        if name == "jander_stop_all":
            return {"stopped": self.call("stop_all")}
        if name == "jander_schedules":
            return self.call("schedules")
        raise KeyError(name)

    # -- JSON-RPC -------------------------------------------------------------------------------
    def handle(self, msg: dict) -> dict | None:
        mid, method = msg.get("id"), msg.get("method")
        if mid is None:                      # a notification (e.g. notifications/initialized)
            return None
        try:
            if method == "initialize":
                p = msg.get("params") or {}
                self.agent = str((p.get("clientInfo") or {}).get("name") or "unknown agent")[:80]
                self.can_elicit = "elicitation" in (p.get("capabilities") or {})
                result = {"protocolVersion": p.get("protocolVersion", PROTOCOL),
                          "capabilities": {"tools": {}},
                          "serverInfo": {"name": "jander", "version": __version__}}
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": TOOLS}
            elif method == "tools/call":
                p = msg.get("params", {})
                if p.get("name") not in TOOL_NAMES:
                    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"unknown tool {p.get('name')}"}}
                try:
                    out = self.tool(p["name"], p.get("arguments") or {})
                    content = out if isinstance(out, Blocks) else [{"type": "text", "text": json.dumps(out, default=str)}]
                    result = {"content": list(content), "isError": False}
                except Exception as e:  # noqa: BLE001 - tool errors go back to the agent
                    result = {"content": [{"type": "text", "text": f"{type(e).__name__}: {e}"}], "isError": True}
            else:
                return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"no method {method}"}}
        except Exception as e:  # noqa: BLE001
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32603, "message": str(e)}}
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def _write(self, msg: dict) -> None:
        assert self._out is not None
        self._out.write(json.dumps(msg) + "\n")
        self._out.flush()

    def _read(self) -> dict | None:
        """Next message from the agent, or None at end of input. Bad JSON gets a parse error."""
        assert self._lines is not None
        for line in self._lines:
            line = line.strip()
            if not line:
                continue
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                self._write({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}})
        return None

    def request(self, method: str, params: dict, timeout: float = 600) -> dict:
        """Ask the agent app something (server -> client request) and wait for its answer.
        Messages that arrive meanwhile are handled afterwards, in order."""
        self._ids += 1
        rid = f"jander-{self._ids}"
        self._write({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            msg = self._read()
            if msg is None:
                break
            if msg.get("id") == rid and "method" not in msg:
                if "error" in msg:
                    raise RuntimeError(f"{method} failed: {msg['error'].get('message')}")
                return msg.get("result") or {}
            self._pending.append(msg)
        raise TimeoutError(f"no answer to {method}")

    def serve(self, inp: TextIO = sys.stdin, out: TextIO = sys.stdout) -> None:
        self._out, self._lines = out, iter(inp)
        while True:
            msg = self._pending.pop(0) if self._pending else self._read()
            if msg is None:
                return
            resp = self.handle(msg)
            if resp is not None:
                self._write(resp)


def _existing(path: str) -> Path:
    p = Path(path).expanduser()
    if not p.is_absolute():
        raise ValueError(f"give an absolute path, not {path!r}")
    if not p.is_file():
        raise ValueError(f"no such file: {p}")
    return p


def list_scripts(folder: Path, limit: int = 500) -> dict:
    out = []
    if folder.is_dir():
        for f in sorted(folder.rglob("*.y*ml")):
            if f.suffix.lower() in (".yaml", ".yml") and f.is_file():
                out.append({"name": str(f.relative_to(folder).with_suffix("")).replace("\\", "/"),
                            "path": str(f), "modified": datetime.fromtimestamp(f.stat().st_mtime).isoformat(timespec="seconds")})
                if len(out) >= limit:
                    break
    return {"folder": str(folder), "scripts": out}
