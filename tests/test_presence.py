"""Own-input bookkeeping: giskard's input must not look like the person coming back."""

import threading
import time

from giskard.backends.fake import FakeBackend
from giskard.geometry import Point
from giskard.service import Client, JobState, Service
from giskard.service.presence import Presence, TrackedBackend


class World:
    """A fake clock and OS idle counter: any input (ours or the person's) resets the idle clock."""

    def __init__(self):
        self.now = 100.0
        self.last_input = 0.0

    def clock(self):
        return self.now

    def idle(self):
        return self.now - self.last_input

    def input(self):
        self.last_input = self.now


def test_own_input_is_not_the_person():
    w = World()
    p = Presence(w.idle, clock=w.clock, quiet=3.0)
    assert p.person_active() is False            # idle for 100 s
    p.mark_own_input(); w.input()                 # giskard moves the mouse
    w.now += 0.05
    assert p.user_input_ago() is None
    assert p.person_active() is False


def test_person_input_after_ours_is_noticed_and_then_times_out():
    w = World()
    p = Presence(w.idle, clock=w.clock, quiet=3.0, margin=0.15)
    p.mark_own_input(); w.input()
    w.now += 1.0
    w.input()                                     # the person touches the mouse
    w.now += 0.1
    assert p.person_active() is True
    w.now += 3.0
    assert p.person_active() is False             # quiet long enough


def test_within_margin_counts_as_ours():
    w = World()
    p = Presence(w.idle, clock=w.clock, margin=0.15)
    p.mark_own_input()
    w.now += 0.1
    w.input()                                     # the OS saw our event a little late
    assert p.person_active() is False


def test_no_idle_source_means_away():
    assert Presence(None).person_active() is False


def test_tracked_backend_marks_every_input():
    w = World()
    p = Presence(w.idle, clock=w.clock)
    b = TrackedBackend(FakeBackend(), p)
    w.now = 200.0
    b.move(Point(5, 5))
    assert p._own == 200.0
    w.now = 201.0
    b.key("a", True)
    assert p._own == 201.0
    assert [e[0] for e in b.inner.events][:1] == ["move"]


def test_wait_until_away_pauses_then_resumes():
    active = [True]
    p = Presence(lambda: 0.0)
    p.person_active = lambda: active[0]           # drive it directly
    events = []
    threading.Timer(0.15, lambda: active.__setitem__(0, False)).start()
    assert p.wait_until_away(on_pause=lambda: events.append("pause"),
                             on_resume=lambda: events.append("resume"), poll=0.02) is True
    assert events == ["pause", "resume"]


def test_play_job_pauses_while_the_person_is_active(tmp_path, monkeypatch):
    import tempfile
    import uuid
    monkeypatch.setenv("GISKARD_RUNTIME_DIR", tempfile.mkdtemp(prefix="gsk"))
    monkeypatch.setenv("GISKARD_PIPE_TAG", "-" + uuid.uuid4().hex[:8])
    monkeypatch.setenv("GISKARD_SCHEDULES_DIR", str(tmp_path / "schedules"))
    active = [True]
    pres = Presence(None)
    pres.person_active = lambda: active[0]
    svc = Service("fake", presence=pres, debug_dir=str(tmp_path / "debug"))
    ready = threading.Event()
    t = threading.Thread(target=svc.serve, args=(ready,), daemon=True)
    t.start()
    assert ready.wait(5)
    script = tmp_path / "s.yaml"
    script.write_text("steps:\n  - click: [10, 20]\n")
    try:
        with Client() as c:
            j = c.call("submit", kind="play", params={"path": str(script)})
            deadline = time.monotonic() + 5
            while c.call("job", id=j["id"])["state"] != JobState.PAUSED.value:
                assert time.monotonic() < deadline
                time.sleep(0.02)
            assert svc.bot().backend.inner.events == []          # nothing sent while paused
            active[0] = False
            r = c.call("wait", id=j["id"], timeout=5)
            assert r["state"] == "done", r
            assert "paused: you're using the computer" in r["log"]
            assert any(e[0] == "move" for e in svc.bot().backend.inner.events)
    finally:
        svc.shutdown()
        t.join(5)


def test_platform_idle_source_reads_a_number():
    import sys

    import pytest

    from giskard.service.presence import mutter_idle, windows_idle
    if sys.platform == "win32":
        v = windows_idle()
    else:
        v = mutter_idle()
        if v is None:
            pytest.skip("no GNOME Mutter session")
    assert v is not None and v >= 0
