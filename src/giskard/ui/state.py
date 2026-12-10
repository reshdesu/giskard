"""Which owl state to show, from the service's status (docs/SPEC.md "Owl states"). No Qt here."""

from __future__ import annotations

STATES = ("idle", "running", "paused", "permission", "recording", "done", "error", "offline")
WORDS = {"idle": "Ready", "running": "Running", "paused": "Paused: you're using the computer",
         "permission": "Needs your OK", "recording": "Recording", "done": "Done",
         "error": "Needs a look", "offline": "Service not running"}


def owl_state(status: dict | None, seen: float = 0.0) -> str:
    """``status`` is the service's ``status`` result, or None when it can't be reached.
    ``seen`` is when the person last hovered or opened giskard: Done and Needs a look stay
    until then, not on a timer. Priority: Needs a look, Waiting for permission, Recording,
    Paused, Running, Done, Idle."""
    if status is None:
        return "offline"
    last = status.get("last_finished") or {}
    fresh = (last.get("finished") or 0) > seen
    desks = status.get("desktops") or {}
    if (fresh and last.get("state") == "failed") or desks.get("error"):
        return "error"
    if status.get("asking_permission"):
        return "permission"
    if status.get("recording"):
        return "recording"
    if status.get("paused"):
        return "paused"
    if status.get("running") or desks.get("running") or desks.get("starting"):
        return "running"
    if fresh and last.get("state") == "done":
        return "done"
    return "idle"


def tooltip(state: str, status: dict | None) -> str:
    word = WORDS[state]
    last = (status or {}).get("last_finished") or {}
    if state == "error" and last.get("error"):
        return f"giskard: {word}\n{last['kind']} #{last['id']}: {last['error']}"
    return f"giskard: {word}"
