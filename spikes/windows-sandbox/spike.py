"""Windows Sandbox as a giskard private desktop: the spike (2026-12-10).

Run in the test VM's logged-on desktop session (wsb needs it; over SSH use an /it scheduled task),
with the giskard venv:  .venv\\Scripts\\python spikes\\windows-sandbox\\spike.py
Writes C:\\gk-spike-out\\result.json, a log and JPEGs. Questions it answers, each timed:
 1. How long does a Sandbox take to start, and to stop?
 2. Does a command run as ExistingLogin before `wsb connect`? (docs: no user session until then)
 3. Can giskard's helper run inside from mapped folders (host Python + repo, read-only)?
 4. Frames and input over TCP: frame time and rate at 960 x 540, typing into Notepad.
 5. With the Sandbox window minimized, do frames still change and input still land?
 6. After `tscon <session> /dest:console` inside and the window closed, do they still work?
 7. Memory of one Sandbox.
"""
import base64
import ctypes
import json
import os
import re
import socket
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

OUT = Path(r"C:\gk-spike-out")
REPO = Path(__file__).resolve().parents[2]
PY = Path(sys.base_prefix)                        # the host's Python install, mapped at the same path
VENV = Path(sys.prefix)
PORT = 47800
R: dict = {"steps": {}, "notes": []}


def log(*a):
    line = " ".join(str(x) for x in a)
    print(line, flush=True)
    with open(OUT / "spike.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def step(name, value):
    R["steps"][name] = value
    log(f"{name}: {value}")
    (OUT / "result.json").write_text(json.dumps(R, indent=2))


def wsb(*args, timeout=120) -> subprocess.CompletedProcess:
    return subprocess.run(["wsb", *args], capture_output=True, text=True, timeout=timeout)


def exec_(sid, cmd, as_="ExistingLogin", timeout=60) -> int:
    return wsb("exec", "--id", sid, "-c", cmd, "-r", as_, timeout=timeout).returncode


def config() -> str:
    def m(host, sandbox, ro=True):
        return (f"<MappedFolder><HostFolder>{host}</HostFolder><SandboxFolder>{sandbox}</SandboxFolder>"
                f"<ReadOnly>{'true' if ro else 'false'}</ReadOnly></MappedFolder>")
    return ("<Configuration><Networking>Enable</Networking><MappedFolders>"
            + m(PY, PY) + m(REPO, REPO) + m(OUT, r"C:\gk-out", ro=False)
            + "</MappedFolders></Configuration>")


class Agent:
    def __init__(self, ip):
        self.s = socket.create_connection((ip, PORT), timeout=20)
        self.f = self.s.makefile("rwb")

    def __call__(self, **m):
        self.f.write(json.dumps(m).encode() + b"\n"); self.f.flush()
        return json.loads(self.f.readline())

    def save(self, name, **kw):
        r = self(op="grab", **kw)
        if r.get("ok"):
            (OUT / f"{name}.jpg").write_bytes(base64.b64decode(r["jpg"]))
        return r


def sandbox_windows() -> list[int]:
    """Top-level windows of the Sandbox's own client (the connect window)."""
    user32 = ctypes.windll.user32
    out = []
    names = ("WindowsSandbox", "mstsc", "msrdc", "WindowsSandboxRemoteSession", "WindowsSandboxClient")

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    def cb(h, _):
        if not user32.IsWindowVisible(h):
            return True
        pid = wintypes.DWORD(); user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
        try:
            exe = subprocess.run(["powershell", "-NoProfile", "-c", f"(Get-Process -Id {pid.value}).Name"],
                                 capture_output=True, text=True, timeout=10).stdout.strip()
        except Exception:  # noqa: BLE001
            exe = ""
        title = ctypes.create_unicode_buffer(256); user32.GetWindowTextW(h, title, 256)
        if any(n.lower() in exe.lower() for n in names) or "sandbox" in title.value.lower():
            out.append((h, exe, title.value))
        return True
    user32.EnumWindows(cb, 0)
    R["notes"].append(f"sandbox windows: {[(e, t) for _, e, t in out]}")
    return [h for h, _, _ in out]


def changed(a, b) -> bool:
    return a.get("jpg") != b.get("jpg")


def probe(agent, tag):
    """Type into the helper's own text box: does the picture change and does the text land?"""
    step(f"{tag}: text box", agent(op="textbox"))
    before = agent.save(f"{tag}-before", w=960, h=540, q=80)
    agent(op="type", text=f" {tag} 42")
    time.sleep(1.0)
    after = agent.save(f"{tag}-after", w=960, h=540, q=80)
    step(f"{tag}: grab ok", bool(before.get("ok") and after.get("ok")))
    step(f"{tag}: picture changed after typing", changed(before, after))
    step(f"{tag}: mean before/after", [before.get("mean"), after.get("mean"), before.get("error"), after.get("error")])
    step(f"{tag}: text box now holds", agent(op="read").get("text"))


def main():
    OUT.mkdir(exist_ok=True)
    for f in OUT.glob("*"):
        f.unlink()
    step("python", str(PY)); step("repo", str(REPO))
    t = time.perf_counter()
    r = wsb("start", "--config", config())
    m = re.search(r"[0-9a-fA-F-]{36}", r.stdout + r.stderr)
    step("1 start s", round(time.perf_counter() - t, 2))
    if not m:
        step("start failed", r.stdout + r.stderr); return
    sid = m.group(0)
    try:
        step("2 exec System exit", exec_(sid, r"cmd /c echo system> C:\gk-out\system.txt", "System"))
        step("2 exec ExistingLogin before connect exit", exec_(sid, r"cmd /c echo user> C:\gk-out\user0.txt"))
        t = time.perf_counter()
        conn = subprocess.Popen(["wsb", "connect", "--id", sid])
        ok = False
        while time.perf_counter() - t < 90:
            if exec_(sid, r"cmd /c echo user> C:\gk-out\user1.txt", timeout=30) == 0:
                ok = True; break
            time.sleep(1)
        step("2 user session after connect s", round(time.perf_counter() - t, 2) if ok else None)
        if not ok:
            return
        # The host's Python (mapped at the same path) with the repo and the venv's packages on the path:
        # no venv launcher inside the Sandbox. First a foreground check, then the helper detached.
        env = (f'set "PYTHONPATH={REPO / "src"};{VENV / "Lib" / "site-packages"}"\n'
               f'set "PATH={PY};{PY / "Scripts"};%PATH%"\n')
        py = PY / "python.exe"
        (OUT / "diag.cmd").write_text(
            "@echo off\necho marker> C:\\gk-out\\marker.txt\n" + env
            + f'"{py}" -c "import sys; print(sys.version)" > C:\\gk-out\\py.txt 2>&1\n'
            + f'"{py}" -c "import numpy, cv2; print(numpy.__version__, cv2.__version__)" > C:\\gk-out\\cv2.txt 2>&1\n'
            + f'"{py}" -c "import giskard.backends.windows as w; print(w.WindowsBackend().monitors())" > C:\\gk-out\\backend.txt 2>&1\n')
        step("3a diag exec exit", exec_(sid, r"cmd /c C:\gk-out\diag.cmd", timeout=120))
        for name in ("marker", "py", "cv2", "backend"):
            p = OUT / f"{name}.txt"
            step(f"3a {name}", p.read_text(errors="replace").strip()[-400:] if p.exists() else "(missing)")
        (OUT / "agent.cmd").write_text("@echo off\n" + env + f'"{py}" "{REPO / "spikes" / "windows-sandbox" / "agent.py"}"'
                                       + " > C:\\gk-out\\agent.log 2>&1\n")
        step("3 firewall rule exit", exec_(sid, f"netsh advfirewall firewall add rule name=giskard-agent dir=in "
                                                f"action=allow protocol=TCP localport={PORT}", "System"))
        step("3 agent exec exit", exec_(sid, 'powershell -NoProfile -c "Start-Process cmd -ArgumentList '
                                             "'/c C:\\gk-out\\agent.cmd' -WindowStyle Hidden\""))
        r = wsb("ip", "--id", sid)
        ip = r.stdout.strip().split()[-1] if r.returncode == 0 and r.stdout.strip() else ""
        step("3 sandbox ip", ip)
        agent, t = None, time.perf_counter()
        while time.perf_counter() - t < 60:
            try:
                agent = Agent(ip); agent(op="ping"); break
            except OSError:
                agent = None; time.sleep(1)
        step("3 agent up s", round(time.perf_counter() - t, 2) if agent else None)
        tnc = subprocess.run(["powershell", "-NoProfile", "-c", f"Test-NetConnection {ip} -Port {PORT} -InformationLevel Detailed | Out-String"],
                             capture_output=True, text=True, timeout=60).stdout
        step("3 host reaches sandbox port", " ".join(tnc.split())[-400:])
        if agent is None:
            step("3 agent log", (OUT / "agent.log").read_text(errors="replace") if (OUT / "agent.log").exists() else "")
            return
        step("3 agent session", agent(op="session"))
        ts = []
        for _ in range(30):
            t = time.perf_counter(); g = agent(op="grab", w=960, h=540, q=80); ts.append(time.perf_counter() - t)
        step("4 grab 960x540 round trip ms (avg, max)", [round(sum(ts) / len(ts) * 1000, 1), round(max(ts) * 1000, 1)])
        step("4 grab inside ms", round(g.get("ms", 0), 1)); step("4 sandbox screen", g.get("size"))
        probe(agent, "4-shown")
        user32 = ctypes.windll.user32
        wins = sandbox_windows()
        for h in wins:                                    # does the Sandbox screen follow its window's size?
            user32.SetWindowPos(h, 0, 40, 40, 1296, 760, 0x0004)     # SWP_NOZORDER
        time.sleep(4)
        step("4 sandbox screen after resizing its window", agent(op="grab", w=320, h=180, q=50).get("size"))
        for h in wins:
            user32.ShowWindow(h, 6)                       # SW_MINIMIZE
        time.sleep(2)
        probe(agent, "5-minimized")
        for h in wins:
            user32.ShowWindow(h, 9)                       # SW_RESTORE
        time.sleep(2)
        sess = agent(op="session").get("session")
        step("6 tscon exit", exec_(sid, f"cmd /c tscon {sess} /dest:console", "System"))
        time.sleep(2)
        conn.terminate()
        for h in sandbox_windows():
            user32.PostMessageW(h, 0x0010, 0, 0)         # WM_CLOSE
        time.sleep(3)
        try:
            agent.s.close()
            agent = Agent(ip)
            probe(agent, "6-closed-after-tscon")
            step("6 agent session after close", agent(op="session"))
        except OSError as e:
            step("6 agent after close", f"unreachable: {e}")
            (OUT / "after.cmd").write_text("@echo off\nquery session > C:\\gk-out\\sessions.txt 2>&1\n"
                                           'tasklist /fi "imagename eq python.exe" > C:\\gk-out\\tasks.txt 2>&1\n')
            exec_(sid, r"cmd /c C:\gk-out\after.cmd", "System")
            for n in ("sessions", "tasks"):
                p = OUT / f"{n}.txt"
                step(f"6 {n} after close", " | ".join(p.read_text(errors="replace").split("\n")) if p.exists() else "(missing)")
        mem = subprocess.run(["powershell", "-NoProfile", "-c",
                              "Get-Process | ? { $_.Name -match 'vmmem|Sandbox' } | % { '{0} {1}' -f $_.Name, [int]($_.WorkingSet64/1MB) }"],
                             capture_output=True, text=True).stdout
        step("7 memory MB", mem.strip().splitlines())
    finally:
        t = time.perf_counter()
        wsb("stop", "--id", sid)
        step("1 stop s", round(time.perf_counter() - t, 2))


if __name__ == "__main__":
    main()
