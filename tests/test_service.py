"""The giskard service: socket, job queue, screen lock, client. Runs on Linux and Windows CI."""

import os
import shutil
import sys
import tempfile
import threading
import time
import uuid

import pytest

from giskard.service import Client, JobQueue, JobState, Service
from giskard.service.client import ServiceError


@pytest.fixture
def runtime(monkeypatch):
    d = tempfile.mkdtemp(prefix="gsk")              # short path: Unix socket paths max ~107 chars
    monkeypatch.setenv("GISKARD_RUNTIME_DIR", d)
    monkeypatch.setenv("GISKARD_PIPE_TAG", "-" + uuid.uuid4().hex[:8])
    monkeypatch.setenv("GISKARD_SCHEDULES_DIR", os.path.join(d, "schedules"))
    yield d
    shutil.rmtree(d, ignore_errors=True)


@pytest.fixture
def service(runtime):
    svc = Service("fake", debug_dir=os.path.join(runtime, "debug"))
    ready = threading.Event()
    t = threading.Thread(target=svc.serve, args=(ready,), daemon=True)
    t.start()
    assert ready.wait(5)
    yield svc
    svc.shutdown()
    t.join(5)


# -- queue on its own ----------------------------------------------------------------------
def _slow(job):
    end = time.monotonic() + job.params.get("s", 0.2)
    while time.monotonic() < end:
        job.check()
        time.sleep(0.005)
    return job.id


def test_screen_jobs_run_one_at_a_time_per_desktop():
    q = JobQueue()
    running, peak = [], [0]
    lock = threading.Lock()

    def screen(job):
        with lock:
            running.append(job.id)
            peak[0] = max(peak[0], len(running))
        time.sleep(0.05)
        with lock:
            running.remove(job.id)

    q.register("s", screen, screen=True)
    jobs = [q.submit("s") for _ in range(4)]
    for j in jobs:
        q.wait(j.id, 5)
    assert peak[0] == 1
    assert [j.state for j in jobs] == [JobState.DONE] * 4
    assert [j.started for j in jobs] == sorted(j.started for j in jobs)    # in order
    q.shutdown()


def test_two_desktops_and_background_jobs_run_in_parallel():
    q = JobQueue(background_workers=2)
    q.register("screen", _slow, screen=True)
    q.register("bg", _slow, screen=False)
    t0 = time.monotonic()
    jobs = [q.submit("screen", {"s": 0.3}, "local"), q.submit("screen", {"s": 0.3}, "hidden-0"),
            q.submit("bg", {"s": 0.3}), q.submit("bg", {"s": 0.3})]
    for j in jobs:
        q.wait(j.id, 5)
    assert time.monotonic() - t0 < 0.9, "the four jobs should overlap (serial would take 1.2 s)"
    assert all(j.state is JobState.DONE for j in jobs)
    q.shutdown()


def test_cancel_queued_and_running_and_failures_are_contained():
    q = JobQueue()
    q.register("screen", _slow, screen=True)
    q.register("boom", lambda job: 1 / 0, screen=True)
    a = q.submit("screen", {"s": 5})
    b = q.submit("screen", {"s": 5})
    c = q.submit("boom")
    d = q.submit("screen", {"s": 0.01})
    time.sleep(0.05)
    q.cancel(b.id)
    q.cancel(a.id)
    for j in (a, b, c, d):
        q.wait(j.id, 5)
    assert a.state is JobState.CANCELLED and b.state is JobState.CANCELLED
    assert c.state is JobState.FAILED and "ZeroDivisionError" in c.error
    assert d.state is JobState.DONE                     # the queue kept going after a failure
    q.shutdown()


def test_stop_all_cancels_everything():
    q = JobQueue()
    q.register("screen", _slow, screen=True)
    jobs = [q.submit("screen", {"s": 5}) for _ in range(3)]
    time.sleep(0.05)
    assert q.stop_all() == 3
    for j in jobs:
        q.wait(j.id, 5)
    assert {j.state for j in jobs} == {JobState.CANCELLED}
    q.shutdown()


def test_unknown_kind():
    with pytest.raises(KeyError):
        JobQueue().submit("nope")


# -- over the local connection -------------------------------------------------------------
def test_ping_status_and_jobs_over_the_socket(service):
    with Client() as c:
        assert c.call("ping") == "pong"
        st = c.call("status")
        assert st["backend"] == "fake" and st["screen_open"] is False
        assert st["kinds"]["play"] is True and st["kinds"]["sleep"] is False
        j = c.call("submit", kind="sleep", params={"seconds": 0.05})
        done = c.call("wait", id=j["id"], timeout=5)
        assert done["state"] == "done" and done["result"] == "slept"
        assert [x["id"] for x in c.call("jobs")] == [j["id"]]
        with pytest.raises(ServiceError):
            c.call("submit", kind="nope")
        with pytest.raises(ServiceError):
            c.call("no_such_method")


def test_two_front_doors_share_one_screen_queue(service):
    with Client() as a, Client() as b:
        ja = a.call("submit", kind="screen-sleep", params={"seconds": 0.2})
        jb = b.call("submit", kind="screen-sleep", params={"seconds": 0.2})
        ra, rb = a.call("wait", id=ja["id"], timeout=5), b.call("wait", id=jb["id"], timeout=5)
        assert rb["started"] >= ra["finished"] - 0.01       # the second waited for the screen


def test_play_runs_a_script_on_the_service_backend(service, tmp_path):
    script = tmp_path / "s.yaml"
    script.write_text("steps:\n  - click: [100, 200]\n  - type: hi\n")
    with Client() as c:
        j = c.call("submit", kind="play", params={"path": str(script)})
        r = c.call("wait", id=j["id"], timeout=10)
        assert r["state"] == "done", r
        assert r["result"] == {"steps": 2}
        assert any("click" in line for line in r["log"])
    events = service.bot().backend.events
    assert any(e[0] == "move" for e in events) and any(e[0] in ("type", "key") for e in events)


def test_wrong_key_is_refused(service, runtime):
    from multiprocessing import AuthenticationError
    from multiprocessing.connection import Client as Raw

    from giskard.service.transport import endpoint
    address, family = endpoint()
    with pytest.raises((AuthenticationError, EOFError, ConnectionError, OSError)):
        Raw(address, family, authkey=b"x" * 32).send_bytes(b'{"method":"ping"}')
    with Client() as c:                                  # still serving
        assert c.call("ping") == "pong"


@pytest.mark.skipif(sys.platform == "win32", reason="Unix permissions")
def test_socket_and_key_are_private(service, runtime):
    from giskard.service.transport import endpoint
    assert os.stat(endpoint()[0]).st_mode & 0o777 == 0o600
    assert os.stat(os.path.join(runtime, "service.key")).st_mode & 0o777 == 0o600


def test_client_says_when_not_running(runtime):
    from giskard.service import ServiceNotRunning
    with pytest.raises(ServiceNotRunning):
        Client(timeout=0.5)


def test_shutdown_over_the_socket(runtime):
    svc = Service("fake")
    ready = threading.Event()
    t = threading.Thread(target=svc.serve, args=(ready,), daemon=True)
    t.start()
    assert ready.wait(5)
    with Client() as c:
        assert c.call("shutdown") == "bye"
    t.join(5)
    assert not t.is_alive()
