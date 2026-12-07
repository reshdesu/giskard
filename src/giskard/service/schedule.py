"""Scheduled jobs, one plain YAML file each, in the user's config folder.

    # ~/.config/giskard/schedules/monday-deck.yaml  (Windows: %APPDATA%\\giskard\\schedules)
    job: play                     # any job kind
    params: {path: ~/giskard/decks/monday.yaml}
    at: "08:30"                   # local time, 24 h; or a list: ["08:30", "13:00"]
    days: [mon, tue, wed, thu, fri]   # optional; default every day
    # every: 30m                  # instead of at/days: 45s, 30m, 2h
    desktop: local                # optional
    enabled: true                 # optional

Runs missed while the computer was off are not replayed (KISS); the next one is.
"""

from __future__ import annotations

import os
import re
import sys
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable

import yaml

DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def schedules_dir() -> Path:
    if os.environ.get("GISKARD_SCHEDULES_DIR"):
        return Path(os.environ["GISKARD_SCHEDULES_DIR"])
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA", Path.home())) / "giskard" / "schedules"
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "giskard" / "schedules"


class ScheduleError(ValueError):
    pass


def _interval(text: str) -> timedelta:
    m = re.fullmatch(r"\s*(\d+)\s*([smhd])\s*", str(text))
    if not m:
        raise ScheduleError(f"bad 'every' {text!r}: use 45s, 30m, 2h or 1d")
    n, unit = int(m[1]), m[2]
    if n <= 0:
        raise ScheduleError("'every' must be more than zero")
    return timedelta(**{{"s": "seconds", "m": "minutes", "h": "hours", "d": "days"}[unit]: n})


def _times(at) -> list[tuple[int, int]]:
    out = []
    for t in at if isinstance(at, list) else [at]:
        m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", str(t))
        if not m or int(m[1]) > 23 or int(m[2]) > 59:
            raise ScheduleError(f"bad time {t!r}: use HH:MM, 24 h")
        out.append((int(m[1]), int(m[2])))
    return sorted(out)


@dataclass
class Schedule:
    name: str
    job: str
    params: dict = field(default_factory=dict)
    times: list[tuple[int, int]] = field(default_factory=list)
    days: list[int] = field(default_factory=lambda: list(range(7)))
    every: timedelta | None = None
    desktop: str = "local"
    enabled: bool = True

    @classmethod
    def parse(cls, text: str, name: str) -> "Schedule":
        d = yaml.safe_load(text) or {}
        if not isinstance(d, dict) or "job" not in d:
            raise ScheduleError("a schedule needs 'job:'")
        if ("at" in d) == ("every" in d):
            raise ScheduleError("give exactly one of 'at:' or 'every:'")
        days = list(range(7))
        if "days" in d:
            try:
                days = sorted({DAYS.index(str(x).lower()[:3]) for x in d["days"]})
            except ValueError as e:
                raise ScheduleError(f"bad days {d['days']!r}: use mon..sun") from e
        params = dict(d.get("params") or {})
        if "path" in params:
            params["path"] = str(Path(os.path.expanduser(str(params["path"]))))
        return cls(name=d.get("name", name), job=str(d["job"]), params=params,
                   times=_times(d["at"]) if "at" in d else [],
                   days=days, every=_interval(d["every"]) if "every" in d else None,
                   desktop=str(d.get("desktop", "local")), enabled=bool(d.get("enabled", True)))

    def next_run(self, after: datetime, last: datetime | None = None) -> datetime:
        """The first run strictly after ``after`` (local, naive datetimes)."""
        if self.every is not None:
            base = last or after
            nxt = base + self.every
            while nxt <= after:
                nxt += self.every
            return nxt
        day = after.date()
        for _ in range(8):
            if day.weekday() in self.days:
                for h, m in self.times:
                    t = datetime(day.year, day.month, day.day, h, m)
                    if t > after:
                        return t
            day += timedelta(days=1)
        raise ScheduleError("no run time found")       # unreachable with valid days


def load_all(folder: Path | None = None) -> tuple[list[Schedule], dict[str, str]]:
    """Every schedule in the folder, plus {file: error} for the ones that don't parse."""
    folder = folder or schedules_dir()
    good, bad = [], {}
    if not folder.is_dir():
        return good, bad
    for f in sorted(folder.glob("*.y*ml")):
        try:
            good.append(Schedule.parse(f.read_text(), f.stem))
        except (ScheduleError, yaml.YAMLError, OSError) as e:
            bad[f.name] = str(e)
    return good, bad


class Scheduler:
    """Re-reads the folder every ``tick`` seconds and submits due jobs through ``submit``."""

    def __init__(self, submit: Callable[[str, dict, str], object], *, folder: Path | None = None,
                 tick: float = 10.0, now: Callable[[], datetime] = datetime.now):
        self.submit, self.folder, self.tick, self.now = submit, folder, tick, now
        self._next: dict[str, datetime] = {}
        self._last: dict[str, datetime] = {}
        self.errors: dict[str, str] = {}
        self.schedules: list[Schedule] = []
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def step(self) -> list[str]:
        """One pass: reload, submit what's due, plan the next runs. Returns names submitted."""
        now = self.now()
        self.schedules, self.errors = load_all(self.folder)
        fired = []
        names = set()
        for s in self.schedules:
            names.add(s.name)
            if not s.enabled:
                self._next.pop(s.name, None)
                continue
            due = self._next.get(s.name)
            if due is None:
                self._next[s.name] = s.next_run(now, self._last.get(s.name))
                continue
            if due <= now:
                try:
                    self.submit(s.job, s.params, s.desktop)
                    fired.append(s.name)
                except Exception as e:  # noqa: BLE001
                    self.errors[s.name] = f"couldn't start: {e}"
                self._last[s.name] = now
                self._next[s.name] = s.next_run(now, now)
        for gone in set(self._next) - names:
            del self._next[gone]
        return fired

    def info(self) -> dict:
        return {"folder": str(self.folder or schedules_dir()),
                "schedules": [{"name": s.name, "job": s.job, "enabled": s.enabled,
                               "next": self._next[s.name].isoformat(timespec="seconds") if s.name in self._next else None,
                               "last": self._last[s.name].isoformat(timespec="seconds") if s.name in self._last else None}
                              for s in self.schedules],
                "errors": self.errors}

    def start(self) -> None:
        def loop():
            while not self._stop.is_set():
                self.step()
                self._stop.wait(self.tick)
        self._thread = threading.Thread(target=loop, name="giskard-scheduler", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
