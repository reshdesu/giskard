"""Live smoke test of the Windows backend. Runs only on Windows with JANDER_WINDOWS_LIVE=1
(set in CI on the windows-latest runner, which has an interactive desktop)."""

import os
import sys

import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != "win32" or os.environ.get("JANDER_WINDOWS_LIVE") != "1",
    reason="needs a Windows desktop session")


def _tk_root():
    """A Tk window for a test, or a skip when the runner's Tcl install is broken (GitHub's
    Python 3.13 image sometimes ships without init.tcl): that is the runner, not jander."""
    import tkinter as tk
    try:
        return tk.Tk()
    except tk.TclError as e:
        pytest.skip(f"Tcl/Tk not usable on this runner: {str(e).splitlines()[0]}")


def test_capture_and_exact_pointer_move():
    from jander.backends.windows import WindowsBackend, cursor_pos
    from jander.geometry import Point

    with WindowsBackend() as be:
        mons = be.monitors()
        assert mons, "no monitors reported"
        f = be.grab()
        assert f.image.shape[0] > 100 and f.image.shape[1] > 100
        r = mons[0].rect
        for p in (Point(r.x + 10, r.y + 10), r.center, Point(r.right - 11, r.bottom - 11)):
            be.move(p)
            got = cursor_pos()
            assert abs(got.x - p.x) <= 1 and abs(got.y - p.y) <= 1, (p, got)


def test_bot_finds_what_it_captured():
    from jander import Bot, Rect
    from jander.backends.windows import WindowsBackend

    with Bot(WindowsBackend(), debug_dir=None) as bot:
        f = bot.screenshot()
        c = bot.backend.monitors()[0].rect.center
        crop = f.crop(Rect.around(c, 80, 80)).image
        if crop.std() < 3:
            pytest.skip("screen centre is a flat colour; nothing distinctive to find")
        m = bot.find(crop)
        assert m is not None


def test_idle_clock_and_injected_input():
    """Spike: does our own SendInput reset Windows' idle clock (GetLastInputInfo)?
    The service needs this to tell 'user is away' from 'jander is moving the mouse'."""
    import ctypes
    import time
    from ctypes import wintypes

    from jander.backends.windows import WindowsBackend
    from jander.geometry import Point

    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]

    def idle_ms():
        li = LASTINPUTINFO(ctypes.sizeof(LASTINPUTINFO), 0)
        assert ctypes.windll.user32.GetLastInputInfo(ctypes.byref(li))
        return ctypes.windll.kernel32.GetTickCount() - li.dwTime

    time.sleep(1.5)
    before = idle_ms()
    with WindowsBackend() as be:
        c = be.monitors()[0].rect.center
        be.move(Point(c.x + 3, c.y + 3))
        time.sleep(0.1)
        after = idle_ms()
    import warnings
    warnings.warn(f"SPIKE idle before {before} ms, after our SendInput {after} ms: "
                  f"injected input {'resets' if after < before else 'does not reset'} the idle clock")
    assert before >= 1000


def test_recorder_hooks_record_clicks_and_typing_then_replay_finds_them(tmp_path):
    """Plays the user with SendInput on a test window, records it, then finds every crop again."""
    import threading
    import time
    import tkinter as tk

    from jander import Bot
    from jander.backends.windows import WindowsBackend
    from jander.geometry import Point
    from jander.record_windows import WindowsRecorder

    root = _tk_root()
    root.geometry("600x400+100+100")
    root.attributes("-topmost", True)
    cv = tk.Canvas(root, width=600, height=400, bg="#EEECE5", highlightthickness=0)
    cv.pack()
    shapes = [((80, 80), "#2E7638", "A"), ((300, 200), "#C0392B", "B"), ((500, 320), "#1F4E9C", "C")]
    for (x, y), col, label in shapes:
        cv.create_rectangle(x - 30, y - 20, x + 30, y + 20, fill=col, outline="")
        cv.create_text(x, y, text=label, fill="white", font=("Segoe UI", 14, "bold"))
    entry = tk.Entry(root)
    cv.create_window(300, 370, window=entry, width=200)
    for _ in range(20):
        root.update()
        time.sleep(0.02)
    ox, oy = cv.winfo_rootx(), cv.winfo_rooty()

    be = WindowsBackend()
    rec = WindowsRecorder(be, tmp_path, include_injected=True, log=lambda s: None)
    result = {}
    t = threading.Thread(target=lambda: result.setdefault("s", rec.run()), daemon=True)
    t.start()
    rec.hooked.wait(5)
    time.sleep(0.3)
    targets = [Point(ox + x, oy + y) for (x, y), _, _ in shapes]
    for p in targets:
        be.move(p)
        be.button("left", True)
        be.button("left", False)
        for _ in range(10):
            root.update()
            time.sleep(0.03)
    be.move(Point(ox + 300, oy + 370))
    be.button("left", True)
    be.button("left", False)
    root.update()
    be.type_text("hi")
    for _ in range(10):
        root.update()
        time.sleep(0.03)
    rec.stop()
    t.join(10)
    script = result["s"]
    actions = [s.action for s in script.steps]
    assert actions[:4] == ["click"] * 4, actions
    assert script.steps[-1].action == "type" and script.steps[-1].value == "hi", script.steps

    with Bot(be, debug_dir=None) as bot:
        for p, step in zip(targets, script.steps[:3]):
            m = bot.find(str(tmp_path / step.value))
            assert m is not None, step.value
            assert abs(m.click.x - p.x) <= 2 and abs(m.click.y - p.y) <= 2, (step.value, p, m.click)
    root.destroy()


def test_mcp_agent_sees_finds_and_clicks_on_the_real_desktop(tmp_path, monkeypatch):
    """An agent over MCP: screenshot, save a template, find it, click it, through the service."""
    import io
    import json
    import tempfile
    import threading
    import uuid

    from jander.backends.windows import cursor_pos
    from jander.mcp import Consent, McpServer
    from jander.service import Service

    monkeypatch.setenv("JANDER_RUNTIME_DIR", tempfile.mkdtemp(prefix="gsk"))
    monkeypatch.setenv("JANDER_PIPE_TAG", "-" + uuid.uuid4().hex[:8])
    monkeypatch.setenv("JANDER_SCHEDULES_DIR", str(tmp_path / "schedules"))
    monkeypatch.setenv("JANDER_AGENTS_FILE", str(tmp_path / "agents.json"))
    Consent().set("CI Agent", True)
    svc = Service("windows", debug_dir=str(tmp_path / "debug"))
    ready = threading.Event()
    t = threading.Thread(target=svc.serve, args=(ready,), daemon=True)
    t.start()
    assert ready.wait(10)
    try:
        def talk(*calls):
            msgs = [{"jsonrpc": "2.0", "id": 0, "method": "initialize",
                     "params": {"protocolVersion": "2025-06-18", "clientInfo": {"name": "CI Agent"}}}]
            msgs += [{"jsonrpc": "2.0", "id": i + 1, "method": "tools/call",
                      "params": {"name": n, "arguments": a}} for i, (n, a) in enumerate(calls)]
            out = io.StringIO()
            McpServer().serve(io.StringIO("".join(json.dumps(m) + "\n" for m in msgs)), out)
            res = [json.loads(line)["result"] for line in out.getvalue().splitlines()[1:]]
            for r in res:
                assert not r["isError"], r
            return res

        shot = talk(("jander_screenshot", {}))[0]
        assert shot["content"][0]["type"] == "image"
        meta = json.loads(shot["content"][1]["text"])
        cx, cy = meta["x"] + meta["width"] / 2, meta["y"] + meta["height"] / 2
        png = str(tmp_path / "centre.png")
        r = talk(("jander_save_template", {"region": [cx - 40, cy - 40, 80, 80], "path": png}),
                 ("jander_find", {"image": png}),
                 ("jander_click", {"at": [cx + 7, cy + 5]}))
        found = json.loads(r[1]["content"][0]["text"])
        assert found["matches"] and found["matches"][0]["score"] > 0.95, found   # (a flat centre may match elsewhere)
        got = cursor_pos()
        assert abs(got.x - (cx + 7)) <= 1 and abs(got.y - (cy + 5)) <= 1, got
    finally:
        svc.shutdown()
        t.join(5)


def test_watch_area_sees_a_light_turn_red_and_a_bar_drain():
    """A test window turns its light red and drains its bar; wait_color and wait_gauge react on
    the real desktop within a poll or two (SPEC "Watching an area")."""
    import threading
    import time
    import tkinter as tk

    from jander import Bot
    from jander.backends.windows import WindowsBackend

    root = _tk_root()
    root.geometry("400x200+120+120")
    root.attributes("-topmost", True)
    cv = tk.Canvas(root, width=400, height=200, bg="#1E1E20", highlightthickness=0)
    cv.pack()
    light = cv.create_rectangle(40, 40, 70, 70, fill="#3FAE49", outline="")
    cv.create_rectangle(100, 100, 340, 116, fill="#3A3A3C", outline="")
    fill = cv.create_rectangle(100, 100, 340, 116, fill="#3FAE49", outline="")
    for _ in range(20):
        root.update()
        time.sleep(0.02)
    ox, oy = cv.winfo_rootx(), cv.winfo_rooty()
    result, changed = {}, {}

    def watch():
        with Bot(WindowsBackend(), debug_dir=None, poll=0.05) as bot:
            result["share"] = bot.wait_color((ox + 45, oy + 45, 20, 20), "#d33a2c", timeout=10)
            result["red_after"] = time.monotonic() - changed["red"]
            result["level"] = bot.wait_gauge((ox + 100, oy + 100, 240, 16), "#3FAE49", timeout=10, below=0.5)
            result["bar_after"] = time.monotonic() - changed["bar"]

    t = threading.Thread(target=watch, daemon=True)
    t.start()
    start = time.monotonic()
    while t.is_alive() and time.monotonic() - start < 25:
        el = time.monotonic() - start
        if el > 1.0 and "red" not in changed:
            cv.itemconfig(light, fill="#D33A2C"); changed["red"] = time.monotonic()
        if el > 2.0 and "bar" not in changed:
            cv.coords(fill, 100, 100, 100 + int(240 * 0.4), 116); changed["bar"] = time.monotonic()
        root.update()
        time.sleep(0.01)
    root.destroy()
    t.join(1)
    assert result.get("share", 0) >= 0.6, result
    assert abs(result["level"] - 0.4) < 0.03, result
    assert result["red_after"] < 1.0 and result["bar_after"] < 1.0, result
