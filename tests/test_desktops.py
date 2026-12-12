"""Private desktops: the manager with a fake desktop, and (opt-in) a real headless mutter."""

import os
import shutil
import time
from pathlib import Path

import numpy as np
import pytest

from giskard.backends.fake import FakeBackend
from giskard.desktops import Desktops, describe
from giskard.script import Script, Step


class FakeDesktop(FakeBackend):
    def __init__(self, label, size):
        super().__init__([np.full((size[1], size[0], 3), 40, np.uint8)])
        self.label, self.closed, self.codes = label, False, []

    def latest(self):
        return self.frames[0].image

    def memory_mb(self):
        return 250.0

    def keycode(self, code, down):
        self.codes.append((code, down))

    def close(self):
        self.closed = True


def ready(on):
    return {"on": on, "ready": on, "reason": None if on else "off"}


def make(tmp_path, opener=FakeDesktop, single=False):
    made = []

    def op(label, size):
        d = opener(label, size)
        made.append(d)
        return d
    ds = Desktops(op, config=tmp_path / "desktops.json", avail=ready, single=single)
    return ds, made


def script(tmp_path, steps, name="demo"):
    p = tmp_path / f"{name}.yaml"
    Script([Step.from_dict(s) for s in steps]).save(p)
    return str(p)


def wait_for(fn, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if fn():
            return True
        time.sleep(0.01)
    return False


def test_off_until_turned_on(tmp_path):
    ds, _ = make(tmp_path)
    assert ds.status()["reason"] == "off"
    with pytest.raises(RuntimeError, match="turned off"):
        ds.new(script(tmp_path, [{"sleep": 0}]))
    assert ds.set_on(True)["ready"] is True
    assert ds.is_on()


def test_run_to_done_and_stays_open(tmp_path):
    ds, made = make(tmp_path)
    ds.set_on(True)
    info = ds.new(script(tmp_path, [{"launch": "gnome-calculator"}, {"type": "12+30\n"}, {"press": "ctrl+c"}]),
                  (1280, 720))
    assert info["label"] == "Desktop 1" and info["steps"] == 3
    assert wait_for(lambda: ds.status()["desktops"][0]["state"] == "done")
    d = ds.status()["desktops"][0]
    assert d["step"] == 3 and d["memory_mb"] == 250
    assert made[0].events[0] == ("launch", "gnome-calculator")
    assert ("type", "12+30\n") in made[0].events
    assert not made[0].closed                       # stays after the run until closed
    ds.close(1)
    assert wait_for(lambda: made[0].closed) and ds.status()["desktops"] == []


def test_pause_resume_and_stop(tmp_path):
    ds, made = make(tmp_path)
    ds.set_on(True)
    ds.new(script(tmp_path, [{"sleep": 0.05}] * 40))
    assert wait_for(lambda: ds.status()["desktops"][0]["state"] == "running")
    ds.pause(1)
    time.sleep(0.15)
    step = ds.status()["desktops"][0]["step"]
    time.sleep(0.2)
    d = ds.status()["desktops"][0]
    assert d["state"] == "paused" and d["step"] == step        # no progress while paused
    ds.resume(1)
    assert wait_for(lambda: ds.status()["desktops"][0]["step"] > step)
    assert ds.stop_all() == 1
    assert wait_for(lambda: made[0].closed)


def test_take_over_sends_the_persons_input_and_give_back_resumes(tmp_path):
    ds, made = make(tmp_path)
    ds.set_on(True)
    ds.new(script(tmp_path, [{"sleep": 0.05}] * 40))
    assert wait_for(lambda: made and ds.status()["desktops"][0]["state"] == "running")
    with pytest.raises(PermissionError):
        ds.input(1, [["move", 10, 10]])
    d = ds.take_over(1)
    assert d["taken"] and d["state"] == "paused"
    ds.input(1, [["move", 100, 50], ["button", "left", True], ["button", "left", False], ["key", 30, True]])
    assert ("move", 100.0, 50.0) in made[0].events and made[0].codes == [(30, True)]
    d = ds.give_back(1)
    assert not d["taken"] and d["state"] == "running"
    ds.close(1)


def test_failed_start_says_why(tmp_path):
    def broken(label, size):
        raise RuntimeError("mutter quit after 0.4 s (exit code 1)")
    ds, _ = make(tmp_path, broken)
    ds.set_on(True)
    ds.new(script(tmp_path, [{"sleep": 0}]))
    assert wait_for(lambda: ds.status()["desktops"][0]["state"] == "error")
    d = ds.status()["desktops"][0]
    assert d["failed_start"] and "exit code 1" in d["error"]


def test_not_found_reads_as_a_name(tmp_path):
    ds, _ = make(tmp_path)
    ds.set_on(True)
    crop = tmp_path / "rename.png"
    import cv2
    img = np.zeros((20, 20, 3), np.uint8)
    cv2.rectangle(img, (3, 3), (16, 16), (255, 255, 255), -1)
    cv2.imwrite(str(crop), img)
    ds.new(script(tmp_path, [{"click": "rename.png", "timeout": 0.1}]))
    assert wait_for(lambda: ds.status()["desktops"][0]["state"] == "error")
    assert ds.status()["desktops"][0]["error"] == "“rename” not found"


def test_frame_is_a_small_jpeg_and_fast(tmp_path):
    ds, _ = make(tmp_path)
    ds.set_on(True)
    ds.new(script(tmp_path, [{"sleep": 1}]), (1920, 1080))
    assert wait_for(lambda: ds.status()["desktops"][0]["state"] == "running")
    t = time.perf_counter()
    for _ in range(20):
        f = ds.frame(1, 480, 270)
    ms = (time.perf_counter() - t) / 20 * 1000
    assert (f["w"], f["h"]) == (480, 270) and f["jpeg"]
    import warnings
    warnings.warn(f"TIMING desktop_frame 1920x1080 -> 480x270 jpeg: {ms:.1f} ms")
    assert ms < 50
    ds.close(1)


def test_describe_never_shows_typed_text():
    assert describe(Step("type", "hunter2")) == "Type text"
    assert describe(Step("click", "crops/sign-in.png")) == "Click “sign-in”"
    assert describe(Step("launch", "/usr/bin/gnome-calculator --mode basic")) == "Open gnome-calculator"
    assert describe(Step("press", "ctrl+s")) == "Press “ctrl+s”"


def test_service_methods_and_stop_everything(tmp_path):
    from giskard.service.server import Service
    svc = Service("fake", schedules=False, desktop_opener=FakeDesktop, desktops_config=tmp_path / "d.json")
    svc.desktops.avail = ready
    m = svc._methods
    m["desktops_on"](on=True)
    m["desktop_new"](script=script(tmp_path, [{"sleep": 0.05}] * 40))
    assert wait_for(lambda: m["desktops"]()["desktops"][0]["state"] == "running")
    assert svc.status()["desktops"]["open"] == 1
    assert svc.stop_all() >= 1
    assert m["desktops"]()["desktops"] == []


needs_mutter = pytest.mark.skipif(
    not (os.environ.get("GISKARD_TEST_MUTTER") and shutil.which("mutter")),
    reason="set GISKARD_TEST_MUTTER=1 (needs mutter, PipeWire and WirePlumber; never touches your own screen)")


@needs_mutter
def test_real_private_desktop_types_into_an_app(tmp_path):
    from giskard.backends.mutter import MutterDesktop
    d = MutterDesktop("test", (1280, 720), log_dir=tmp_path)
    try:
        # odin and a warm container: ~0.4 s. A cold CI runner (first mutter start, software
        # rendering) took 6.4 s, so the gate is the backend's own start timeout; the time is reported.
        assert d.timings["first_frame_s"] < 10
        d.launch("gnome-calculator")
        time.sleep(4)
        before = d.grab().image.copy()
        d.type_text("12+30\n")
        time.sleep(1)
        assert np.abs(d.grab().image.astype(int) - before).sum() > 0      # the app reacted
        f0, t = d.frames, time.perf_counter()
        from giskard.geometry import Point
        for i in range(60):
            d.move(Point(100 + i * 10, 300))
            time.sleep(1 / 60)
        fps = (d.frames - f0) / (time.perf_counter() - t)
        import warnings
        warnings.warn(f"TIMING private desktop: compositor up {d.timings['compositor_s']*1000:.0f} ms, "
                      f"{d.timings['first_frame_s']*1000:.0f} ms to first frame, "
                      f"{fps:.0f} fps while the pointer moves, {d.memory_mb():.0f} MB")
        assert fps > 15
        home = d.home
    finally:
        d.close()
    assert not Path(home).exists()                 # throwaway home is gone
