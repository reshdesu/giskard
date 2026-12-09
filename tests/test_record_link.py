"""The panel is the Recorder: steps go from `giskard record` to the service, presses come back."""

from pathlib import Path

import numpy as np

from giskard.frame import Frame
from giskard.geometry import Point, Rect
from giskard.record import StepBuilder
from giskard.record_link import RecordLink, describe
from giskard.script import Step
from giskard.service import Service


def _frame():
    img = np.random.default_rng(1).integers(0, 255, (200, 300, 3), dtype=np.uint8)
    return Frame(img, Rect(0, 0, 300, 200))


def test_describe_hides_typed_text(tmp_path):
    assert describe(Step("type", "hunter2"), tmp_path)["text"] == "••••••• (hidden)"
    d = describe(Step("click", "crops/001.png"), tmp_path)
    assert d["verb"] == "Click" and Path(d["crop"]) == tmp_path / "crops" / "001.png"
    assert describe(Step("press", "ctrl+s"), tmp_path) == {"verb": "Press", "text": "ctrl+s", "crop": None}


def test_pause_captures_nothing_and_undo_drops_the_last_step(tmp_path):
    b = StepBuilder(tmp_path)
    b.click(_frame(), Point(50, 50))
    b.paused = True
    assert b.click(_frame(), Point(60, 60)) is None
    b.key("a", True); b.scroll(3); b.text("x")
    assert len(b.steps) == 1
    b.paused = False
    b.key("a", True)
    b.undo()                           # flushes the typing, then drops it
    assert [s.action for s in b.steps] == ["click"]
    crop = tmp_path / b.steps[0].value
    assert crop.exists()
    b.undo()
    assert b.steps == [] and not crop.exists()
    b.undo()                           # nothing left: no error


def test_service_relays_steps_and_presses(tmp_path):
    svc = Service(backend="fake")
    assert svc.recording_cmd("pause") is False            # nothing recording
    svc.set_recording(True, pid=None, name="sign-in")
    b = StepBuilder(tmp_path)
    b.click(_frame(), Point(50, 50))
    b.key("a", True)
    calls = []

    def call(method, **kw):
        calls.append(method)
        return getattr(svc, method)(**kw)

    link = RecordLink(b, call=call, every=0)
    assert link.poll() is False
    assert svc.recording["count"] == 2 and svc.recording["name"] == "sign-in"   # typing in progress shows

    svc.recording_cmd("undo")
    svc.recording_cmd("pause")
    assert link.poll() is False
    assert [s.action for s in b.steps] == ["click"] and b.paused
    assert svc.recording["paused"] and svc.recording["count"] == 1

    svc.recording_cmd("resume")
    link.poll()
    assert not b.paused

    svc.stop_pressed()                                     # the stop keys also stop and save
    assert link.poll() is True
    assert svc.recording_cmd("bogus") is False


def test_no_service_keeps_recording(tmp_path):
    def down(*_, **__):
        raise ConnectionRefusedError
    assert RecordLink(StepBuilder(tmp_path), call=down, every=0).poll() is False


def test_clicks_on_the_tab_and_panel_are_not_steps(tmp_path):
    svc = Service(backend="fake")
    svc.set_recording(True, name="x")
    svc.set_panel_rects([[0, 100, 320, 400], [320, 280, 20, 58]])
    link = RecordLink(StepBuilder(tmp_path), call=lambda m, **kw: getattr(svc, m)(**kw), every=0)
    link.poll()
    assert link.ignored(Point(150, 300)) and link.ignored(Point(330, 300))
    assert not link.ignored(Point(900, 300))
    svc.recording_cmd("stop")
    assert link.poll() is True and link.poll() is True      # a stop is never lost
