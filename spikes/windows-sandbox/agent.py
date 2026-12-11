"""giskard's helper inside a Windows Sandbox (spike, 2026-12-10).

Runs in the sandbox's logged-on session (wsb exec -r ExistingLogin) and serves its screen and
input to the host over TCP, one JSON object per line:
  {"op": "ping"} | {"op": "grab", "w": 960, "h": 540, "q": 80} | {"op": "launch", "cmd": "notepad"}
  {"op": "type", "text": "hello"} | {"op": "click", "x": 100, "y": 200} | {"op": "session"}
Answers {"ok": true, ...} or {"ok": false, "error": "..."}. Uses giskard's own Windows backend.
"""
import base64
import json
import os
import socket
import subprocess
import sys
import time

import cv2

from giskard.backends.windows import WindowsBackend
from giskard.geometry import Point

PORT = int(os.environ.get("GISKARD_AGENT_PORT", "47800"))
BOX = {"text": None, "geom": None}     # a small text box of our own to type into (no Notepad in Sandbox)


def textbox() -> list:
    import threading
    import tkinter as tk
    ready = threading.Event()

    def run():
        root = tk.Tk(); root.title("giskard spike"); root.geometry("420x80+120+120"); root.attributes("-topmost", True)
        v = tk.StringVar(); e = tk.Entry(root, textvariable=v, font=("Segoe UI", 16)); e.pack(fill="both", expand=True)
        v.trace_add("write", lambda *a: BOX.__setitem__("text", v.get()))
        BOX["text"] = ""
        root.update(); e.focus_force()
        BOX["geom"] = [e.winfo_rootx(), e.winfo_rooty(), e.winfo_width(), e.winfo_height()]
        ready.set(); root.mainloop()
    threading.Thread(target=run, daemon=True).start()
    ready.wait(10)
    return BOX["geom"]


def session() -> dict:
    import ctypes
    sid = ctypes.c_ulong()
    ctypes.windll.kernel32.ProcessIdToSessionId(os.getpid(), ctypes.byref(sid))
    return {"session": sid.value, "user": os.environ.get("USERNAME"), "console": ctypes.windll.kernel32.WTSGetActiveConsoleSessionId()}


def handle(b: WindowsBackend, m: dict) -> dict:
    op = m["op"]
    if op == "ping":
        return {"ok": True}
    if op == "session":
        return {"ok": True, **session()}
    if op == "grab":
        t = time.perf_counter()
        img = b.grab().image
        small = cv2.resize(img, (int(m.get("w", 960)), int(m.get("h", 540))), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", small, [cv2.IMWRITE_JPEG_QUALITY, int(m.get("q", 80))])
        return {"ok": True, "jpg": base64.b64encode(buf.tobytes()).decode(), "ms": (time.perf_counter() - t) * 1000,
                "size": [img.shape[1], img.shape[0]], "mean": float(img.mean())}
    if op == "textbox":
        g = BOX["geom"] or textbox()
        b.move(Point(g[0] + g[2] / 2, g[1] + g[3] / 2)); b.button("left", True); b.button("left", False)
        return {"ok": True, "geom": g}
    if op == "read":
        return {"ok": True, "text": BOX["text"]}
    if op == "launch":
        subprocess.Popen(m["cmd"], shell=True)
        return {"ok": True}
    if op == "type":
        b.type_text(m["text"])
        return {"ok": True}
    if op == "click":
        b.move(Point(m["x"], m["y"])); b.button("left", True); b.button("left", False)
        return {"ok": True}
    return {"ok": False, "error": f"unknown op {op}"}


def main() -> None:
    b = WindowsBackend()
    srv = socket.socket(); srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", PORT)); srv.listen(1)
    print(f"agent listening on {PORT} {session()}", flush=True)
    import threading

    def serve(conn):                      # one thread per connection: a stale client can't block a new one
        f = conn.makefile("rwb")
        for line in f:
            try:
                out = handle(b, json.loads(line))
            except Exception as e:  # noqa: BLE001
                out = {"ok": False, "error": f"{type(e).__name__}: {e}"}
            f.write(json.dumps(out).encode() + b"\n"); f.flush()
        conn.close()
    while True:
        conn, _ = srv.accept()
        threading.Thread(target=serve, args=(conn,), daemon=True).start()


if __name__ == "__main__":
    sys.exit(main())
