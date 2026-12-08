import pytest

from giskard.ui.state import STATES, owl_state, tooltip
from giskard.ui import drawing


def st(**kw):
    base = {"running": 0, "paused": 0, "recording": None, "asking_permission": False, "last_finished": None}
    return {**base, **kw}


def test_states_and_priority():
    assert owl_state(None) == "offline"
    assert owl_state(st()) == "idle"
    assert owl_state(st(running=1)) == "running"
    assert owl_state(st(running=1, paused=1)) == "paused"
    assert owl_state(st(running=1, recording={"since": 1})) == "recording"
    assert owl_state(st(recording={"since": 1}, asking_permission=True)) == "permission"
    failed = {"id": 3, "kind": "play", "state": "failed", "finished": 100.0, "error": "not found"}
    assert owl_state(st(asking_permission=True, last_finished=failed), seen=50) == "error"
    assert owl_state(st(last_finished=failed), seen=150) == "idle"      # seen: back to idle
    done = {**failed, "state": "done", "error": None}
    assert owl_state(st(last_finished=done), seen=50) == "done"
    assert owl_state(st(running=1, last_finished=done), seen=50) == "running"
    assert "not found" in tooltip("error", st(last_finished=failed))


@pytest.mark.parametrize("state", STATES)
def test_every_state_has_a_tray_icon_and_tab_drawing(state):
    assert drawing.tray_icon_path(state).exists()
    c = drawing.colours("dark")
    parts = drawing.tab_parts(state, c)
    assert len(parts) == 2 and all(p[0].startswith("<svg") for p in parts)


def test_service_reports_recording(tmp_path, monkeypatch):
    import os
    from giskard.service.server import Service
    s = Service("fake", schedules=False)
    assert s.status()["recording"] is None
    s.set_recording(True, pid=os.getpid())
    assert s.status()["recording"]["pid"] == os.getpid()
    s.set_recording(True, pid=2**22 + 12345)          # a recorder that died without saying stop
    assert s.status()["recording"] is None
