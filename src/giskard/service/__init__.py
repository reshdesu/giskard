"""The giskard service: one per user, owns the screen, runs jobs for every front door.

Front doors (CLI, MCP, UI, hotkeys, scheduler) talk to it with :class:`Client` over a local
connection only the current user can open. See docs/SPEC.md, "Target architecture".
"""

from .client import Client, ServiceNotRunning
from .jobs import Job, JobQueue, JobState
from .server import Service

__all__ = ["Client", "Job", "JobQueue", "JobState", "Service", "ServiceNotRunning"]
