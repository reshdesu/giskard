"""Scheduled jobs from plain YAML files."""

from datetime import datetime, timedelta

import pytest

from giskard.service.schedule import Schedule, ScheduleError, Scheduler, load_all

MON = datetime(2026, 12, 7, 9, 0)        # a Monday


def test_daily_time_next_run():
    s = Schedule.parse('job: play\nparams: {path: a.yaml}\nat: "08:30"\n', "x")
    assert s.next_run(MON) == datetime(2026, 12, 8, 8, 30)
    assert s.next_run(MON.replace(hour=8, minute=0)) == datetime(2026, 12, 7, 8, 30)


def test_weekdays_and_several_times():
    s = Schedule.parse('job: play\nat: ["08:30", "13:00"]\ndays: [mon, wed]\n', "x")
    assert s.next_run(MON) == datetime(2026, 12, 7, 13, 0)
    assert s.next_run(datetime(2026, 12, 7, 13, 0)) == datetime(2026, 12, 9, 8, 30)   # strictly after
    fri = datetime(2026, 12, 11, 12, 0)
    assert s.next_run(fri) == datetime(2026, 12, 14, 8, 30)


def test_every_interval():
    s = Schedule.parse("job: sleep\nevery: 30m\n", "x")
    assert s.next_run(MON) == MON + timedelta(minutes=30)
    assert s.next_run(MON + timedelta(minutes=95), last=MON) == MON + timedelta(minutes=120)


@pytest.mark.parametrize("text", [
    "at: '08:00'\n",                          # no job
    "job: play\n",                            # neither at nor every
    "job: play\nat: '8:00'\nevery: 1h\n",     # both
    "job: play\nat: '25:00'\n",
    "job: play\nevery: 0m\n",
    "job: play\nevery: soon\n",
    "job: play\nat: '08:00'\ndays: [funday]\n",
])
def test_bad_schedules(text):
    with pytest.raises(ScheduleError):
        Schedule.parse(text, "x")


def test_home_in_path_is_expanded():
    s = Schedule.parse("job: play\nparams: {path: ~/d.yaml}\nevery: 1h\n", "x")
    assert "~" not in s.params["path"]


def test_load_all_reports_broken_files(tmp_path):
    (tmp_path / "good.yaml").write_text("job: sleep\nevery: 1h\n")
    (tmp_path / "bad.yaml").write_text("job: sleep\n")
    good, bad = load_all(tmp_path)
    assert [s.name for s in good] == ["good"] and "bad.yaml" in bad


def test_scheduler_fires_when_due_and_follows_file_changes(tmp_path):
    clock = [MON]
    fired = []
    sch = Scheduler(lambda k, p, d: fired.append((k, p, d)), folder=tmp_path, now=lambda: clock[0])
    (tmp_path / "deck.yaml").write_text('job: play\nparams: {path: /x/deck.yaml}\nat: "09:30"\n')
    assert sch.step() == []                                   # plans 09:30
    assert sch.info()["schedules"][0]["next"] == "2026-12-07T09:30:00"
    clock[0] = MON.replace(minute=29)
    assert sch.step() == []
    clock[0] = MON.replace(minute=30, second=5)
    assert sch.step() == ["deck"]
    assert fired == [("play", {"path": "/x/deck.yaml"}, "local")]
    assert sch.step() == []                                   # once, not every tick
    assert sch.info()["schedules"][0]["next"] == "2026-12-08T09:30:00"
    (tmp_path / "deck.yaml").write_text('job: play\nat: "09:30"\nenabled: false\n')
    clock[0] = datetime(2026, 12, 8, 9, 31)
    assert sch.step() == []                                   # disabled
    (tmp_path / "deck.yaml").unlink()
    sch.step()
    assert sch.info()["schedules"] == []


def test_missed_runs_are_not_replayed(tmp_path):
    clock = [MON]
    fired = []
    sch = Scheduler(lambda k, p, d: fired.append(k), folder=tmp_path, now=lambda: clock[0])
    (tmp_path / "s.yaml").write_text("job: sleep\nevery: 1h\n")
    sch.step()
    clock[0] = MON + timedelta(hours=5, minutes=10)           # laptop was off
    assert sch.step() == ["s"] and len(fired) == 1
    assert sch.info()["schedules"][0]["next"] == (clock[0] + timedelta(hours=1)).isoformat(timespec="seconds")
