"""Windows private desktops: the Sandbox backend and the manager's Windows rules, with a stand-in
``wsb`` and giskard's real helper serving a fake screen over localhost (runs on any OS)."""
import socket
import subprocess
import threading
import time

import numpy as np
import pytest

from giskard import sandbox_agent
from giskard.backends.fake import FakeBackend
from giskard.backends.sandbox import SandboxClosed, SandboxDesktop, SandboxError, config_xml
from giskard.geometry import Point

SID = "0f1e2d3c-4b5a-6978-8796-a5b4c3d2e1f0"
TOKEN = "0123456789abcdef0123456789abcdef"


class Screen(FakeBackend):
    """The Sandbox's screen: refuses input like Windows does once its window is closed."""
    def __init__(self):
        super().__init__([np.full((599, 1008, 3), 90, np.uint8)])
        self.shut = False

    def _check(self):
        if self.shut:
            raise OSError(5, "SendInput was blocked (UAC prompt or secure desktop?)")

    def grab(self, region=None):
        self._check()
        return super().grab(region)

    def move(self, p):
        self._check(); super().move(p)

    def type_text(self, text, interval=0.0):
        self._check(); self.events.append(("type", text))


def agent(screen):
    got = {}
    ready = threading.Event()

    def on(srv):
        got["port"] = srv.getsockname()[1]
        got["srv"] = srv
        ready.set()
    threading.Thread(target=sandbox_agent.main, kwargs={"backend": screen, "port": 0, "ready": on, "token": TOKEN}, daemon=True).start()
    assert ready.wait(5)
    return got


class Wsb:
    def __init__(self, login_after=2):
        self.calls, self.login_after, self.tries = [], login_after, 0

    def __call__(self, *args, timeout=0):
        self.calls.append(args)
        out = ""
        rc = 0
        if args[0] == "start":
            out = f"Windows Sandbox started: {SID}"
        elif args[0] == "exec" and "ExistingLogin" in args and "exit 0" in args[args.index("-c") + 1]:
            self.tries += 1
            rc = 0 if self.tries >= self.login_after else 0x520
        elif args[0] == "ip":
            out = "127.0.0.1"
        return subprocess.CompletedProcess(["wsb", *args], rc, out, "")


class Proc:
    def __init__(self, argv):
        self.argv, self.done = argv, None

    def poll(self):
        return self.done

    def terminate(self):
        self.done = 0


def open_desktop(port, wsb=None):
    wsb = wsb or Wsb()
    procs = []
    stages = []
    d = SandboxDesktop("Desktop 1", run=wsb, popen=lambda a: procs.append(Proc(a)) or procs[-1], minimize=lambda timeout=0: True,
                       folders=[(r"C:\Py", r"C:\Py", True)], port=port, poll=0.05, connect_timeout=5,
                       agent_timeout=5, on_stage=stages.append, token=TOKEN)
    return d, wsb, procs, stages


def test_starts_like_the_spike_and_drives_the_screen():
    screen = Screen()
    a = agent(screen)
    d, wsb, procs, stages = open_desktop(a["port"])
    try:
        kinds = [c[0] for c in wsb.calls]
        assert kinds[0] == "start" and "<MappedFolder>" in wsb.calls[0][2]
        fw = wsb.calls[1]
        assert fw[0] == "exec" and "System" in fw and "localport=" in fw[fw.index("-c") + 1]
        assert procs[0].argv == ["wsb", "connect", "--id", SID]        # opens its window: the session
        assert stages == ["starting", "connecting"]
        assert d.grab().image.shape == (599, 1008, 3)                 # its screen is its window's size
        assert d.monitors()[0].rect.w == 1008
        d.move(Point(100, 200)); d.type_text("12+30")
        assert ("move", 100.0, 200.0) in screen.events and ("type", "12+30") in screen.events
        d.keycode(28, True)                                           # evdev Enter -> VK name
        assert ("key", "enter", True) in screen.events
        assert d.memory_mb() == 2150
        t = time.monotonic()
        while d.frames < 2 and time.monotonic() - t < 2:
            time.sleep(0.02)
        assert d.latest() is not None and d.frames >= 2               # live preview keeps coming
    finally:
        d.close()
    assert ("stop", "--id", SID) in wsb.calls
    a["srv"].close()


def test_closed_window_then_reconnect():
    screen = Screen()
    a = agent(screen)
    d, wsb, procs, _ = open_desktop(a["port"])
    try:
        screen.shut = True                                            # the person closed the Sandbox window
        with pytest.raises(SandboxClosed):
            d.type_text("x")
        assert d.window_closed
        with pytest.raises(SandboxClosed):
            d.grab()
        screen.shut = False
        d.reconnect()                                                 # Start again: wsb connect, check we see it
        assert not d.window_closed and len(procs) == 2
        d.type_text("y")
        assert ("type", "y") in screen.events
    finally:
        d.close()
    a["srv"].close()


def test_failed_start_says_why():
    def bad(*args, timeout=0):
        return subprocess.CompletedProcess(["wsb", *args], 1, "", "Windows Sandbox is not enabled")
    with pytest.raises(SandboxError, match="not enabled"):
        SandboxDesktop(run=bad, popen=Proc, minimize=lambda timeout=0: True, folders=[])


def test_config_maps_read_only_and_a_work_folder():
    x = config_xml([(r"C:\Python312", r"C:\Python312", True)], r"C:\Temp\gk")
    assert "<HostFolder>C:\\Python312</HostFolder>" in x and "<ReadOnly>true</ReadOnly>" in x
    assert "<SandboxFolder>C:\\gk</SandboxFolder><ReadOnly>false</ReadOnly>" in x
    assert "<Networking>Enable</Networking>" in x


# -- the manager's Windows rules -----------------------------------------------------------------
from test_desktops import script, wait_for  # noqa: E402


class FakeSandbox(FakeBackend):
    def __init__(self, label, size):
        super().__init__([np.full((599, 1008, 3), 40, np.uint8)])
        self.window_closed, self.reconnects, self.closed = False, 0, False

    def type_text(self, text, interval=0.0):
        if text == "close-window":
            self.window_closed = True
            raise SandboxClosed()
        self.events.append(("type", text))

    def reconnect(self):
        self.reconnects += 1
        self.window_closed = False

    def latest(self):
        return self.frames[0].image

    def memory_mb(self):
        return 2150.0

    def close(self):
        self.closed = True


def sandboxes(tmp_path):
    from giskard.desktops import Desktops
    made = []

    def op(label, size):
        made.append(FakeSandbox(label, size))
        return made[-1]
    ds = Desktops(op, config=tmp_path / "d.json", avail=lambda on: {"on": on, "ready": on, "reason": None}, single=True)
    ds.set_on(True)
    return ds, made


def test_one_sandbox_at_a_time(tmp_path):
    ds, _ = sandboxes(tmp_path)
    st = ds.status()
    assert st["one_at_a_time"] and st["sizes"] == [] and st["each_mb"] == 2150 and st["start_s"] == 50
    ds.new(script(tmp_path, [{"sleep": 0}]))
    with pytest.raises(RuntimeError, match="one Sandbox at a time: close Desktop 1"):
        ds.new(script(tmp_path, [{"sleep": 0}], "two"))


def test_closed_window_stops_at_its_step_and_starts_again_there(tmp_path):
    ds, made = sandboxes(tmp_path)
    s = script(tmp_path, [{"type": "a"}, {"type": "b"}, {"type": "close-window"}, {"type": "d"}])
    ds.new(s)
    assert wait_for(lambda: ds.status()["desktops"][0]["state"] == "error")
    d = ds.status()["desktops"][0]
    assert d["window_closed"] and d["step"] == 3 and d["error"] == "Its Windows Sandbox window was closed"
    from giskard.script import Script, Step
    Script([Step.from_dict(x) for x in [{"type": "a"}, {"type": "b"}, {"type": "c"}, {"type": "d"}]]).save(s)  # window stays open now
    ds.rerun(1, start=2)
    assert wait_for(lambda: ds.status()["desktops"][0]["state"] == "done")
    assert made[0].reconnects == 1 and not ds.status()["desktops"][0]["window_closed"]
    assert [e for e in made[0].events if e[0] == "type"][-2:] == [("type", "c"), ("type", "d")]


def test_elevated_giskard_gets_a_clear_reason(monkeypatch):
    import giskard.backends.sandbox as S
    monkeypatch.setattr(S, "elevated", lambda: True)

    def cancelled(*args, timeout=0):
        return subprocess.CompletedProcess(["wsb", *args], 1, "", 'Status(StatusCode="Cancelled", Detail="")')
    with pytest.raises(SandboxError, match="running as administrator"):
        SandboxDesktop(run=cancelled, popen=Proc, minimize=lambda timeout=0: True, folders=[])


def test_window_is_minimized_again_once_the_session_is_up():
    screen = Screen()
    a = agent(screen)
    calls = []
    d = SandboxDesktop("Desktop 1", run=Wsb(), popen=Proc, minimize=lambda timeout=0: calls.append(timeout) or True,
                       folders=[], port=a["port"], poll=0.05, connect_timeout=5, agent_timeout=5, token=TOKEN)
    d.close()
    a["srv"].close()
    assert 5 in calls and len(calls) >= 2


def _ask(port, *lines):
    s = socket.create_connection(("127.0.0.1", port), timeout=5)
    f = s.makefile("rwb")
    for ln in lines:
        f.write(ln + b"\n")
    f.flush()
    out = f.read()                      # until the agent hangs up
    s.close()
    return out


def test_agent_answers_only_the_host_that_knows_the_token():
    screen = Screen()
    a = agent(screen)
    try:
        assert _ask(a["port"], b'{"op": "type", "text": "rm -rf"}') == b""
        assert _ask(a["port"], b'{"op": "hello", "token": "wrong-token-wrong-token"}', b'{"op": "ping"}') == b""
        assert _ask(a["port"], b'{"op": "launch", "cmd": "calc"}') == b""
        assert ("type", "rm -rf") not in screen.events
        s = socket.create_connection(("127.0.0.1", a["port"]), timeout=5)
        f = s.makefile("rwb")
        f.write(b'{"op": "hello", "token": "%s"}\n{"op": "ping"}\n' % TOKEN.encode()); f.flush()
        assert f.readline().strip() == b'{"ok": true}' and f.readline().strip() == b'{"ok": true}'
        s.close()
    finally:
        a["srv"].close()


def test_agent_refuses_to_listen_without_a_token(monkeypatch):
    monkeypatch.delenv("GISKARD_AGENT_TOKEN", raising=False)
    with pytest.raises(SystemExit, match="refusing"):
        sandbox_agent.main(backend=Screen(), port=0)


def test_host_puts_a_fresh_token_in_the_agent_script():
    screen = Screen()
    a = agent(screen)
    d, *_ = open_desktop(a["port"])
    try:
        cmd = (d.work / "agent.cmd").read_text()
        assert f'set "GISKARD_AGENT_TOKEN={TOKEN}"' in cmd
    finally:
        d.close()
        a["srv"].close()
