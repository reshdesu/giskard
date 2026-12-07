"""Job queue: screen jobs run one at a time per desktop; background jobs run in parallel."""

from __future__ import annotations

import enum
import itertools
import queue
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, Callable


class JobState(str, enum.Enum):
    QUEUED = "queued"
    RUNNING = "running"
    PAUSED = "paused"            # waiting for the person to leave the computer alone
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Cancelled(Exception):
    """Raised inside a job when it was cancelled or stopped."""


@dataclass
class Job:
    id: int
    kind: str
    params: dict
    screen: bool                 # needs the screen (takes the desktop's screen lock)
    desktop: str = "local"
    state: JobState = JobState.QUEUED
    created: float = field(default_factory=time.time)
    started: float | None = None
    finished: float | None = None
    result: Any = None
    error: str | None = None
    log: list[str] = field(default_factory=list)
    _cancel: threading.Event = field(default_factory=threading.Event, repr=False)

    def check(self) -> None:
        """Call between steps; raises Cancelled once the job is cancelled."""
        if self._cancel.is_set():
            raise Cancelled()

    def info(self) -> dict:
        return {"id": self.id, "kind": self.kind, "params": self.params, "screen": self.screen,
                "desktop": self.desktop, "state": self.state.value, "created": self.created,
                "started": self.started, "finished": self.finished, "result": self.result,
                "error": self.error, "log": self.log[-50:]}


Runner = Callable[[Job], Any]


class JobQueue:
    """Runs jobs. Each kind has a runner and says whether it needs the screen."""

    def __init__(self, background_workers: int = 2):
        self._kinds: dict[str, tuple[Runner, bool]] = {}
        self._jobs: dict[int, Job] = {}
        self._ids = itertools.count(1)
        self._lock = threading.Lock()
        self._screen_queues: dict[str, queue.Queue] = {}
        self._screen_threads: dict[str, threading.Thread] = {}
        self._pool = ThreadPoolExecutor(max_workers=background_workers, thread_name_prefix="giskard-bg")
        self._closed = False

    def register(self, kind: str, runner: Runner, *, screen: bool) -> None:
        self._kinds[kind] = (runner, screen)

    def kinds(self) -> dict[str, bool]:
        return {k: s for k, (_, s) in self._kinds.items()}

    def submit(self, kind: str, params: dict | None = None, desktop: str = "local") -> Job:
        if self._closed:
            raise RuntimeError("the job queue is shut down")
        if kind not in self._kinds:
            raise KeyError(f"unknown job kind {kind!r}; known: {', '.join(sorted(self._kinds))}")
        runner, screen = self._kinds[kind]
        with self._lock:
            job = Job(next(self._ids), kind, dict(params or {}), screen, desktop)
            self._jobs[job.id] = job
        if screen:
            self._screen_queue(desktop).put(job)
        else:
            self._pool.submit(self._run, job)
        return job

    def _screen_queue(self, desktop: str) -> queue.Queue:
        with self._lock:
            if desktop not in self._screen_queues:
                q: queue.Queue = queue.Queue()
                t = threading.Thread(target=self._screen_worker, args=(q,), name=f"giskard-screen-{desktop}", daemon=True)
                self._screen_queues[desktop], self._screen_threads[desktop] = q, t
                t.start()
            return self._screen_queues[desktop]

    def _screen_worker(self, q: queue.Queue) -> None:
        while True:
            job = q.get()
            if job is None:
                return
            self._run(job)

    def _run(self, job: Job) -> None:
        if job._cancel.is_set():
            job.state, job.finished = JobState.CANCELLED, time.time()
            return
        runner, _ = self._kinds[job.kind]
        job.state, job.started = JobState.RUNNING, time.time()
        try:
            job.result = runner(job)
            job.state = JobState.DONE
        except Cancelled:
            job.state = JobState.CANCELLED
        except Exception as e:  # noqa: BLE001 - a failing job must never take the service down
            job.state, job.error = JobState.FAILED, f"{type(e).__name__}: {e}"
            job.log.append(traceback.format_exc(limit=5))
        finally:
            job.finished = time.time()

    def get(self, job_id: int) -> Job:
        return self._jobs[job_id]

    def list(self) -> list[Job]:
        return sorted(self._jobs.values(), key=lambda j: j.id)

    def cancel(self, job_id: int) -> Job:
        job = self._jobs[job_id]
        job._cancel.set()
        return job

    def stop_all(self) -> int:
        """The stop shortcut: cancel everything queued or running."""
        n = 0
        for j in self._jobs.values():
            if j.state in (JobState.QUEUED, JobState.RUNNING, JobState.PAUSED):
                j._cancel.set()
                n += 1
        return n

    def wait(self, job_id: int, timeout: float | None = None) -> Job:
        end = None if timeout is None else time.monotonic() + timeout
        job = self._jobs[job_id]
        while job.state in (JobState.QUEUED, JobState.RUNNING, JobState.PAUSED):
            if end is not None and time.monotonic() > end:
                break
            time.sleep(0.01)
        return job

    def shutdown(self) -> None:
        self._closed = True
        self.stop_all()
        for q in self._screen_queues.values():
            q.put(None)
        self._pool.shutdown(wait=False, cancel_futures=True)
