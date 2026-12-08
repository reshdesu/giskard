"""`giskard mcp`: a Model Context Protocol server on stdio, so agents can use giskard.

Off by default: it only runs when the person adds ``giskard mcp`` to an agent's config. It is a
thin front door: every tool call goes to the giskard service, so agents share the same queue,
screen lock, "person is back" pause and stop shortcut as everyone else (stop wins).

No MCP library is needed (works offline): newline-delimited JSON-RPC 2.0, as in the MCP stdio
transport.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Callable, TextIO

from . import __version__

PROTOCOL = "2025-06-18"

TOOLS = [
    {"name": "giskard_status", "description": "Is the giskard service running, what is queued, and is the person using the computer.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "giskard_run_script", "description": "Queue a giskard YAML script to run on the screen. Screen jobs run one at a time and pause while the person uses the computer.",
     "inputSchema": {"type": "object", "properties": {
         "path": {"type": "string", "description": "Absolute path of the .yaml script"},
         "wait": {"type": "boolean", "description": "Wait for it to finish (default false)"},
         "timeout": {"type": "number", "description": "Seconds to wait at most (default 300)"}},
         "required": ["path"]}},
    {"name": "giskard_jobs", "description": "List giskard jobs and their states.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "giskard_job", "description": "One job's state, result, error and log.",
     "inputSchema": {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"]}},
    {"name": "giskard_cancel", "description": "Cancel one job.",
     "inputSchema": {"type": "object", "properties": {"id": {"type": "integer"}}, "required": ["id"]}},
    {"name": "giskard_stop_all", "description": "Stop everything giskard is doing.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "giskard_schedules", "description": "List scheduled jobs and their next run.",
     "inputSchema": {"type": "object", "properties": {}}},
]


def _default_call(method: str, **params) -> Any:
    from .service import Client
    with Client() as c:
        return c.call(method, **params)


class McpServer:
    def __init__(self, call: Callable[..., Any] = _default_call):
        self.call = call

    def tool(self, name: str, args: dict) -> Any:
        if name == "giskard_status":
            return self.call("status")
        if name == "giskard_run_script":
            path = Path(args["path"]).expanduser()
            if not path.is_absolute():
                raise ValueError("give an absolute path")
            if not path.is_file():
                raise ValueError(f"no such script: {path}")
            job = self.call("submit", kind="play", params={"path": str(path)})
            if args.get("wait"):
                job = self.call("wait", id=job["id"], timeout=float(args.get("timeout", 300)))
            return job
        if name == "giskard_jobs":
            return [{k: j[k] for k in ("id", "kind", "state", "params", "error")} for j in self.call("jobs")]
        if name == "giskard_job":
            return self.call("job", id=int(args["id"]))
        if name == "giskard_cancel":
            return self.call("cancel", id=int(args["id"]))
        if name == "giskard_stop_all":
            return {"stopped": self.call("stop_all")}
        if name == "giskard_schedules":
            return self.call("schedules")
        raise KeyError(name)

    def handle(self, msg: dict) -> dict | None:
        mid, method = msg.get("id"), msg.get("method")
        if mid is None:                      # a notification (e.g. notifications/initialized)
            return None
        try:
            if method == "initialize":
                result = {"protocolVersion": msg.get("params", {}).get("protocolVersion", PROTOCOL),
                          "capabilities": {"tools": {}},
                          "serverInfo": {"name": "giskard", "version": __version__}}
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": TOOLS}
            elif method == "tools/call":
                p = msg.get("params", {})
                if p.get("name") not in {t["name"] for t in TOOLS}:
                    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": f"unknown tool {p.get('name')}"}}
                try:
                    out = self.tool(p["name"], p.get("arguments") or {})
                    result = {"content": [{"type": "text", "text": json.dumps(out, default=str)}], "isError": False}
                except Exception as e:  # noqa: BLE001 - tool errors go back to the agent
                    result = {"content": [{"type": "text", "text": f"{type(e).__name__}: {e}"}], "isError": True}
            else:
                return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"no method {method}"}}
        except Exception as e:  # noqa: BLE001
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32603, "message": str(e)}}
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def serve(self, inp: TextIO = sys.stdin, out: TextIO = sys.stdout) -> None:
        for line in inp:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
            else:
                resp = self.handle(msg)
            if resp is not None:
                out.write(json.dumps(resp) + "\n")
                out.flush()
