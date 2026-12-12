"""giskard's helper inside a Windows Sandbox (private desktops on Windows, docs/SPEC.md).

The host starts it in the Sandbox's logged-on session (``wsb exec -r ExistingLogin``) with the host's
own Python and giskard mapped read-only at the same paths. It serves that session's screen and input
over TCP, one JSON object per line, one thread per connection:

  {"op": "ping"}                                   -> {"ok": true}
  {"op": "grab"}                                   -> {"ok": true, "png": base64, "size": [w, h]}
  {"op": "move", "x": 10, "y": 20} | {"op": "button", "button": "left", "down": true}
  {"op": "scroll", "dx": 0, "dy": 1} | {"op": "key", "name": "enter", "down": true}
  {"op": "type", "text": "hi"} | {"op": "launch", "cmd": "notepad"}

Answers {"ok": false, "error": "...", "closed": true} when the session can't be seen or driven: the
Sandbox's window was closed, which disconnects the session (spike 2026-12-10). Offline; listens only
inside the Sandbox's own network.
"""
from __future__ import annotations

import base64
import json
import os
import socket
import subprocess
import sys
import threading

PORT = int(os.environ.get("GISKARD_AGENT_PORT", "47800"))


def handle(b, m: dict) -> dict:
    from .geometry import Point
    op = m.get("op")
    try:
        if op == "ping":
            return {"ok": True}
        if op == "grab":
            import cv2
            img = b.grab().image
            ok, buf = cv2.imencode(".png", img, [cv2.IMWRITE_PNG_COMPRESSION, 1])
            return {"ok": True, "png": base64.b64encode(buf.tobytes()).decode(), "size": [img.shape[1], img.shape[0]]}
        if op == "move":
            b.move(Point(float(m["x"]), float(m["y"])))
        elif op == "button":
            b.button(str(m["button"]), bool(m["down"]))
        elif op == "scroll":
            b.scroll(int(m.get("dx", 0)), int(m.get("dy", 0)))
        elif op == "key":
            b.key(str(m["name"]), bool(m["down"]))
        elif op == "type":
            b.type_text(str(m["text"]))
        elif op == "launch":
            subprocess.Popen(m["cmd"], shell=True, creationflags=0x00000008)      # DETACHED_PROCESS
        else:
            return {"ok": False, "error": f"unknown op {op}"}
        return {"ok": True}
    except Exception as e:  # noqa: BLE001
        # SendInput refused or the screen can't be copied: the session is disconnected (window closed)
        closed = op in ("grab", "move", "button", "scroll", "key", "type") and isinstance(e, (OSError, RuntimeError)) \
            or type(e).__name__ == "ScreenShotError"
        return {"ok": False, "error": f"{type(e).__name__}: {e}", "closed": bool(closed)}


def serve(b, conn: socket.socket) -> None:
    f = conn.makefile("rwb")
    try:
        for line in f:
            try:
                out = handle(b, json.loads(line))
            except ValueError as e:
                out = {"ok": False, "error": f"bad request: {e}"}
            f.write(json.dumps(out).encode() + b"\n")
            f.flush()
    except OSError:
        pass
    finally:
        conn.close()


def main(backend=None, port: int = PORT, ready=None) -> None:
    if backend is None:
        from .backends.windows import WindowsBackend
        backend = WindowsBackend()
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", port))
    srv.listen(4)
    print(f"giskard sandbox agent on {port}", flush=True)
    if ready is not None:
        ready(srv)
    while True:
        try:
            conn, _ = srv.accept()
        except OSError:
            return
        threading.Thread(target=serve, args=(backend, conn), daemon=True).start()


if __name__ == "__main__":
    sys.exit(main())
