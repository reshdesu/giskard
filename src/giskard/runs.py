"""How each script's last run went, for the Scripts and Failure pages (boards ScriptsPage, FailurePage).

One small JSON file per script (``<config>/runs``) with its last run: running, done, error or
idle (stopped). A failed step also keeps what giskard saw (the screen, unmarked), where its best
guess was and the bar it missed, so the Failure page can show them and fix the step.
Fixes change the YAML file; each keeps the old text so Ctrl+Z puts it back.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import threading
import time
from pathlib import Path

import cv2

VERB = {"click": "Click", "double_click": "Double-click", "right_click": "Right-click", "move": "Point at",
        "wait": "Wait for", "wait_gone": "Wait for the end of", "close_popup": "Close", "type": "Type",
        "press": "Press", "scroll": "Scroll", "sleep": "Wait", "click_text": "Click", "launch": "Open"}
FIXES = ("retake", "text", "loose", "optional")
LOOSE = 0.70


def runs_dir() -> Path:
    if os.environ.get("GISKARD_RUNS_DIR"):
        return Path(os.environ["GISKARD_RUNS_DIR"])
    from .mcp import config_dir
    return config_dir() / "runs"


def _key(path: str | Path) -> str:
    return hashlib.sha1(str(Path(path).resolve()).encode()).hexdigest()[:16]


def _b64(img, ext: str = ".png", quality: int = 85) -> str:
    ok, buf = cv2.imencode(ext, img, [cv2.IMWRITE_JPEG_QUALITY, quality] if ext == ".jpg" else [])
    return base64.b64encode(buf.tobytes()).decode() if ok else ""


_ocr_cache: dict = {}


def text_in(img) -> str | None:
    """The words in a small picture, if OCR is installed (it's optional); None otherwise."""
    try:
        from .frame import Frame
        from .ocr import read_text
        key = hashlib.sha1(img.tobytes()).hexdigest()
        if key not in _ocr_cache:
            t = " ".join(read_text(Frame.from_image(img)).split())
            _ocr_cache[key] = t if 0 < len(t) <= 40 else None
        return _ocr_cache[key]
    except Exception:  # noqa: BLE001  (no pytesseract / tesseract: fall back to the file name)
        return None


def picture_name(path: Path) -> str | None:
    """What to call a recorded picture: its words, else a file name that isn't just a number."""
    img = cv2.imread(str(path))
    t = text_in(img) if img is not None else None
    if t:
        return t
    return None if path.stem.isdigit() else path.stem


def step_words(script, step) -> tuple[str, str]:
    """(verb, what) as a step row writes them: ("Click", "“Email”"), ("Type", "text")."""
    a, v = step.action, step.value
    verb = VERB[a]
    if a == "type":
        return verb, "text"
    if a == "sleep":
        return verb, f"{float(v):g} s"
    if a == "scroll":
        n = int(v)
        return verb, f"{abs(n)} {'down' if n > 0 else 'up'}"
    if a == "launch":
        return verb, v if isinstance(v, str) else " ".join(v)
    if a in ("press", "click_text"):
        return verb, f"“{v}”" if a == "click_text" else str(v)
    if isinstance(v, (list, tuple)):
        return verb, f"{int(v[0])}, {int(v[1])}"
    name = picture_name(script.base / v)
    return verb, f"“{name}”" if name else "the recorded picture"


class Runs:
    def __init__(self, root: Path | None = None):
        self.root = Path(root) if root else runs_dir()
        self._lock = threading.Lock()
        self._undo: dict[str, list[str]] = {}

    # -- records ------------------------------------------------------------------------
    def _file(self, path) -> Path:
        return self.root / f"{_key(path)}.json"

    def _write(self, rec: dict) -> None:
        """Atomic: a temp file of this thread's own, then a rename (two desktops may run one script)."""
        self.root.mkdir(parents=True, exist_ok=True)
        dest = self._file(rec["script"])
        tmp = dest.with_name(f"{dest.stem}-{os.getpid()}-{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps(rec))
        with self._lock:
            os.replace(tmp, dest)

    def last(self, path) -> dict | None:
        try:
            rec = json.loads(self._file(path).read_text())
        except (OSError, ValueError):
            return None
        if rec.get("state") == "running" and rec.get("pid") != os.getpid():
            rec["state"] = "idle"           # the service that ran it is gone
        return rec

    def begin(self, path, steps: int, where: str = "") -> dict:
        rec = {"script": str(Path(path)), "state": "running", "started": time.time(), "finished": None,
               "steps": steps, "step": 0, "doing": "", "where": where, "pid": os.getpid(), "failure": None}
        self._write(rec)
        return rec

    def step(self, rec: dict, i: int, step) -> None:
        from .desktops import describe
        rec["step"], rec["doing"] = i + 1, describe(step)
        self._write(rec)

    def end(self, rec: dict, state: str) -> None:
        rec["state"], rec["finished"], rec["doing"] = state, time.time(), ""
        self._write(rec)

    def fail(self, rec: dict, e: Exception, script) -> None:
        """A step failed: keep what giskard saw, its best guess and what the step needed."""
        from .vision import NotFound
        f: dict = {"error": str(e) or type(e).__name__, "step": rec.get("step") or 1, "at": time.time()}
        if isinstance(e, NotFound):
            i = e.step if e.step is not None else f["step"] - 1
            f.update(step=i + 1, best=e.best, threshold=e.threshold, waited=getattr(e, "waited", None))
            st = script.steps[i]
            f["verb"], f["what"] = step_words(script, st)
            if isinstance(st.value, str) and st.action not in ("type", "press", "click_text", "launch"):
                f["picture"] = str(script.base / st.value)
            if e.frame is not None:
                seen = self.root / f"{_key(rec['script'])}-seen.png"
                self.root.mkdir(parents=True, exist_ok=True)
                cv2.imwrite(str(seen), e.frame.image)
                f["seen"], f["seen_rect"], f["seen_scale"] = str(seen), list(_rect(e.frame.rect)), e.frame.scale
            if e.where is not None:
                f["box"] = list(_rect(e.where))
        rec["failure"] = f
        self.end(rec, "error")

    # -- the Failure page ---------------------------------------------------------------
    def failure(self, path, width: int = 560) -> dict | None:
        """Everything the Failure page shows, with its pictures as base64 (PNG crop, JPEG screen)."""
        rec = self.last(path)
        if not rec or not rec.get("failure"):
            return None
        f = dict(rec["failure"])
        out = {**{k: rec[k] for k in ("script", "steps", "where", "started")}, **f}
        out["name"] = Path(path).stem
        try:
            from .script import Script
            out["screen"] = Script.load(path).screen
        except (OSError, ValueError):
            out["screen"] = None
        want = seen_word = None
        if f.get("picture"):
            img = cv2.imread(f["picture"])
            if img is not None:
                out["picture_png"] = _b64(img)
                out["recorded"] = Path(f["picture"]).stat().st_mtime
                want = text_in(img)
        if f.get("seen"):
            img = cv2.imread(f["seen"])
            if img is not None:
                h, w = img.shape[:2]
                k = width / w
                out["seen_jpg"] = _b64(cv2.resize(img, (width, round(h * k)), interpolation=cv2.INTER_AREA), ".jpg")
                out["seen_size"] = [w, h]
                if f.get("box"):
                    x, y, bw, bh = _to_pixels(f, f["box"])
                    out["box_px"] = [round(x * k), round(y * k), round(bw * k), round(bh * k)]
                    seen_word = text_in(img[max(0, y):y + bh, max(0, x):x + bw])
        out["target"] = f"“{want}”" if want else f.get("what", "")
        out["now_says"] = seen_word if (want and seen_word and seen_word.lower() != want.lower()) else None
        out["fixes"] = self.fixes(path, out)
        return out

    def fixes(self, path, f: dict) -> dict:
        """Which fixes apply to this failure: {kind: available}."""
        from .script import Script
        try:
            st = Script.load(path).steps[f["step"] - 1]
        except (OSError, IndexError, KeyError, ValueError):
            return {k: False for k in FIXES}
        pic = bool(f.get("picture"))
        return {"retake": pic and bool(f.get("box")) and bool(f.get("seen")),
                "text": st.action == "click" and pic and bool(f.get("now_says")),
                "loose": pic and not st.options.get("optional"),
                "optional": not st.options.get("optional")}

    def fix(self, path, kind: str) -> dict:
        """Change the failed step one way; the old text is kept for undo."""
        from .script import Script, Step
        path = Path(path)
        f = self.failure(path)
        if not f or not f["fixes"].get(kind):
            raise ValueError(f"that fix doesn't apply to {path.stem}")
        old = path.read_text()
        s = Script.load(path)
        i = f["step"] - 1
        st = s.steps[i]
        if kind == "retake":
            img = cv2.imread(f["seen"])
            x, y, w, h = _to_pixels(f, f["box"])
            pic = Path(f["picture"])
            new = pic.with_name(f"{pic.stem}-new{pic.suffix}")
            n = 2
            while new.exists():
                new, n = pic.with_name(f"{pic.stem}-new{n}{pic.suffix}"), n + 1
            cv2.imwrite(str(new), img[max(0, y):y + h, max(0, x):x + w])
            st.value = str(Path(st.value).with_name(new.name)).replace("\\", "/")
        elif kind == "text":
            s.steps[i] = Step("click_text", f["now_says"], {k: v for k, v in st.options.items()
                                                             if k in ("delay", "timeout", "region", "optional")})
        elif kind == "loose":
            best = f.get("best") or LOOSE
            st.options["threshold"] = round(max(0.5, min(LOOSE, best - 0.01)), 2)
        elif kind == "optional":
            st.options["optional"] = True
        s.save(path)
        with self._lock:
            self._undo.setdefault(str(path), []).append(old)
        self._mark(path, kind)
        return self.failure(path)

    def undo(self, path) -> bool:
        """Ctrl+Z: put back the script text from before the last fix."""
        with self._lock:
            stack = self._undo.get(str(Path(path)))
            if not stack:
                return False
            old = stack.pop()
        Path(path).write_text(old)
        self._mark(path, None)
        return True

    def _mark(self, path, kind: str | None) -> None:
        rec = self.last(path)
        if rec and rec.get("failure") is not None:
            rec["failure"]["applied"] = kind
            self._write(rec)


def _rect(r) -> tuple[float, float, float, float]:
    return (r.x, r.y, r.w, r.h)


def _to_pixels(f: dict, box) -> tuple[int, int, int, int]:
    """A desktop-coordinate box as pixels of the saved screen."""
    ox, oy = f["seen_rect"][0], f["seen_rect"][1]
    k = f.get("seen_scale", 1.0)
    return (round((box[0] - ox) * k), round((box[1] - oy) * k), round(box[2] * k), round(box[3] * k))


def script_detail(path) -> dict:
    """One script's steps, as the step list shows them (pictures as base64 PNG)."""
    from .script import Script
    s = Script.load(path)
    rows = []
    for st in s.steps:
        verb, what = step_words(s, st)
        row = {"verb": verb, "what": what, "sub": "", "when": "", "picture_png": ""}
        if st.action == "type":
            row["sub"] = "•" * min(max(len(str(st.value).rstrip("\n")), 1), 20)
        if isinstance(st.value, str) and st.action in ("click", "double_click", "right_click", "move", "wait",
                                                       "wait_gone", "close_popup"):
            img = cv2.imread(str(s.base / st.value))
            if img is not None:
                row["picture_png"] = _b64(img)
        if st.action in ("wait", "wait_gone") and "timeout" in st.options:
            row["when"] = f"up to {float(st.options['timeout']):g} s"
        elif st.options.get("delay"):
            row["when"] = f"after {float(st.options['delay']):g} s"
        rows.append(row)
    return {"path": str(path), "name": Path(path).stem, "steps": rows, "screen": s.screen}
