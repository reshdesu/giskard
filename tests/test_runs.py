"""Last runs, the Failure page's data and its fixes (boards ScriptsPage, FailurePage)."""
import time

import cv2
import pytest

from conftest import draw_button, make_screen
from jander import Bot, Frame, NotFound, Script
from jander.backends.fake import FakeBackend
from jander.runs import Runs, script_detail


@pytest.fixture(autouse=True)
def no_ocr(monkeypatch):
    """These tests describe jander without OCR (step names from file names, no text fixes), so they
    give the same answers whether or not Tesseract is installed on this computer."""
    import jander.ocr
    import jander.runs

    def missing():
        raise RuntimeError("OCR switched off for this test")
    monkeypatch.setattr(jander.ocr, "_tess", missing)
    monkeypatch.setattr(jander.runs, "_ocr_cache", {})


def setup(tmp_path, clock, label="Sign"):
    """A script recorded on a Save button; the screen now says something else in its place."""
    rec = make_screen(popup=False)
    (tmp_path / "crops").mkdir()
    cv2.imwrite(str(tmp_path / "crops" / "save.png"), rec[542:574, 702:788])
    path = tmp_path / "report.yaml"
    path.write_text("jander: 1\nscreen: [1280, 800]\nsteps:\n  - press: ctrl+n\n    delay: 0.4\n"
                    "  - click: crops/save.png\n    timeout: 2\n  - type: secret\n")
    now = make_screen(popup=False)
    draw_button(now, 700, 540, 90, 36, label)
    be = FakeBackend([Frame.from_image(now)])
    bot = Bot(be, sleep=clock.sleep, clock=clock, debug_dir=None)
    return path, bot


def run(runs, path, bot):
    s = Script.load(path)
    rec = runs.begin(path, len(s.steps))
    try:
        s.run(bot, on_step=lambda i, st: runs.step(rec, i, st))
    except NotFound as e:
        runs.fail(rec, e, s)
        return e
    runs.end(rec, "done")


def test_a_failed_step_keeps_what_jander_saw(tmp_path, clock):
    path, bot = setup(tmp_path, clock)
    runs = Runs(tmp_path / "runs")
    e = run(runs, path, bot)
    assert e is not None and e.step == 1 and e.where is not None
    last = runs.last(path)
    assert last["state"] == "error" and last["step"] == 2
    f = runs.failure(path)
    assert f["step"] == 2 and f["steps"] == 3 and f["verb"] == "Click"
    assert 0.3 < f["best"] < 0.88 and f["threshold"] == 0.88 and f["waited"] == 2
    assert f["picture_png"] and f["seen_jpg"] and f["seen_size"] == [1280, 800]
    x, y, w, h = f["box_px"]                      # the best guess is where Save was (560 px wide picture)
    assert abs(x - 702 * 560 / 1280) < 4 and abs(y - 542 * 560 / 1280) < 4
    assert f["fixes"] == {"retake": True, "text": False, "loose": True, "optional": True}   # no OCR here


def test_fixes_change_the_step_and_ctrl_z_puts_it_back(tmp_path, clock):
    path, bot = setup(tmp_path, clock)
    runs = Runs(tmp_path / "runs")
    run(runs, path, bot)
    before = path.read_text()
    f = runs.fix(path, "retake")
    st = Script.load(path).steps[1]
    assert st.value == "crops/save-new.png" and (tmp_path / "crops" / "save-new.png").exists()
    assert f["applied"] == "retake"
    assert run(runs, path, bot) is None and runs.last(path)["state"] == "done"   # now it finds it
    assert runs.undo(path) and path.read_text() == before
    assert not runs.undo(path)


@pytest.mark.parametrize("kind,check", [
    ("loose", lambda st: 0.5 <= st.options["threshold"] <= 0.70),
    ("optional", lambda st: st.options["optional"] is True),
])
def test_other_fixes(tmp_path, clock, kind, check):
    path, bot = setup(tmp_path, clock)
    runs = Runs(tmp_path / "runs")
    run(runs, path, bot)
    runs.fix(path, kind)
    assert check(Script.load(path).steps[1])
    assert Script.load(path).screen == [1280, 800]        # the rest of the script is kept


def test_find_by_text_needs_the_new_word(tmp_path, clock, monkeypatch):
    path, bot = setup(tmp_path, clock)
    runs = Runs(tmp_path / "runs")
    run(runs, path, bot)
    import jander.runs as R
    words = iter(["Save", "Sign"] * 3)            # the recorded picture, then what is there now
    monkeypatch.setattr(R, "text_in", lambda img: next(words))
    f = runs.failure(path)
    assert f["target"] == "“Save”" and f["now_says"] == "Sign" and f["fixes"]["text"]
    runs.fix(path, "text")
    st = Script.load(path).steps[1]
    assert st.action == "click_text" and st.value == "Sign" and st.options == {"timeout": 2}


def test_a_fix_that_does_not_apply_is_refused(tmp_path, clock):
    path, bot = setup(tmp_path, clock)
    runs = Runs(tmp_path / "runs")
    run(runs, path, bot)
    with pytest.raises(ValueError):
        runs.fix(path, "text")


def test_step_list_words(tmp_path, clock):
    path, _ = setup(tmp_path, clock)
    d = script_detail(path)
    assert [(r["verb"], r["what"]) for r in d["steps"]] == [("Press", "ctrl+n"), ("Click", "“save”"), ("Type", "text")]
    assert d["steps"][0]["when"] == "after 0.4 s" and d["steps"][1]["picture_png"]
    assert d["steps"][2]["sub"] == "••••••" and d["screen"] == [1280, 800]


def test_run_from_a_step(tmp_path, clock):
    path, bot = setup(tmp_path, clock)
    seen = []
    Script.load(path).run(bot, on_step=lambda i, st: seen.append(i), start=2)
    assert seen == [2]


def test_a_stale_running_record_reads_as_idle(tmp_path, clock):
    import json
    runs = Runs(tmp_path / "runs")
    path, _ = setup(tmp_path, clock)
    rec = runs.begin(path, 3)
    f = runs._file(path)
    f.write_text(json.dumps({**rec, "pid": -1}))
    assert runs.last(path)["state"] == "idle"


def test_service_scripts_methods(tmp_path, clock):
    from jander.service.server import Service
    path, bot = setup(tmp_path, clock)
    svc = Service("fake", schedules=False, runs_dir=tmp_path / "runs", scripts_folder=tmp_path,
                  desktops_config=tmp_path / "d.json")
    run(svc.runs, path, bot)
    lst = svc._methods["scripts_list"]()
    s = next(s for s in lst["scripts"] if s["name"] == "report")
    assert s["steps"] == 3 and s["last"]["state"] == "error"
    assert svc._methods["script_detail"](path=str(path))["last"]["failure"]["step"] == 2
    assert svc._methods["script_fix"](path=str(path), kind="optional")["applied"] == "optional"
    assert svc._methods["script_undo"](path=str(path)) is True
    new = svc._methods["script_new"]()
    assert Script.load(new).steps == []
    with pytest.raises(ValueError):
        svc._methods["script_undo"](path=str(tmp_path / "x.txt"))


def test_desktop_failure_is_recorded_and_runs_again_here(tmp_path, clock):
    from jander.desktops import Desktops
    path, bot = setup(tmp_path, clock)
    runs = Runs(tmp_path / "runs")
    ds = Desktops(lambda label, size: bot.backend, config=tmp_path / "d.json",
                  avail=lambda on: {"on": True, "ready": True, "reason": None},
                  bot_factory=lambda b: bot, runs=runs)
    d = ds.new(str(path), (1280, 800))
    for _ in range(200):
        if ds._get(d["id"]).state == "error":
            break
        time.sleep(0.01)
    assert runs.last(path)["where"] == "Desktop 1" and runs.failure(path)["step"] == 2
    runs.fix(path, "optional")
    ds.rerun(d["id"], 1)
    for _ in range(200):
        if ds._get(d["id"]).state == "done":
            break
        time.sleep(0.01)
    assert ds._get(d["id"]).state == "done" and runs.last(path)["state"] == "done"


def test_two_desktops_on_one_script_both_finish(tmp_path):
    """Live check on odin, 2026-12-10: both desktops wrote one .tmp file; the second thread died
    and its desktop stayed "running" forever."""
    import numpy as np
    from jander.desktops import Desktops
    path = tmp_path / "s.yaml"
    path.write_text("jander: 1\nsteps:\n" + "  - press: a\n" * 30)
    runs = Runs(tmp_path / "runs")
    ds = Desktops(lambda label, size: FakeBackend([np.zeros((72, 128, 3), np.uint8)]), config=tmp_path / "d.json",
                  avail=lambda on: {"on": True, "ready": True, "reason": None}, runs=runs)
    ids = [ds.new(str(path), (128, 72))["id"] for _ in range(4)]
    for _ in range(300):
        if all(ds._get(i).state in ("done", "error") for i in ids):
            break
        time.sleep(0.01)
    assert [ds._get(i).state for i in ids] == ["done"] * 4
    assert not list((tmp_path / "runs").glob("*.tmp"))


def test_a_crash_in_a_desktop_run_shows_as_an_error(tmp_path):
    import numpy as np
    from jander.desktops import Desktops

    class Broken(Runs):
        def begin(self, *a, **k):
            raise OSError("disk full")
    path = tmp_path / "s.yaml"
    path.write_text("jander: 1\nsteps:\n  - press: a\n")
    ds = Desktops(lambda label, size: FakeBackend([np.zeros((72, 128, 3), np.uint8)]), config=tmp_path / "d.json",
                  avail=lambda on: {"on": True, "ready": True, "reason": None}, runs=Broken(tmp_path / "runs"))
    i = ds.new(str(path), (128, 72))["id"]
    for _ in range(200):
        if ds._get(i).state == "error":
            break
        time.sleep(0.01)
    assert ds._get(i).state == "error" and ds._get(i).error == "disk full"
