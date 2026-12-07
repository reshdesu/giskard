"""giskard mcp: the stdio MCP front door."""

import io
import json
import os
import tempfile
import threading
import uuid

from giskard.mcp import McpServer


def _talk(server, *msgs):
    inp = io.StringIO("".join(json.dumps(m) + "\n" for m in msgs))
    out = io.StringIO()
    server.serve(inp, out)
    return [json.loads(line) for line in out.getvalue().splitlines()]


def test_handshake_and_tool_list():
    r = _talk(McpServer(lambda *a, **k: None),
              {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
              {"jsonrpc": "2.0", "method": "notifications/initialized"},
              {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert len(r) == 2                                  # no reply to the notification
    assert r[0]["result"]["serverInfo"]["name"] == "giskard"
    names = {t["name"] for t in r[1]["result"]["tools"]}
    assert {"giskard_run_script", "giskard_stop_all", "giskard_status"} <= names


def test_errors_are_reported_not_raised(tmp_path):
    def call(method, **p):
        raise ConnectionError("the giskard service is not running")
    r = _talk(McpServer(call),
              {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "giskard_status"}},
              {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "nope"}},
              {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
               "params": {"name": "giskard_run_script", "arguments": {"path": "relative.yaml"}}},
              {"jsonrpc": "2.0", "id": 4, "method": "bogus"})
    assert r[0]["result"]["isError"] and "not running" in r[0]["result"]["content"][0]["text"]
    assert r[1]["error"]["code"] == -32602
    assert r[2]["result"]["isError"] and "absolute" in r[2]["result"]["content"][0]["text"]
    assert r[3]["error"]["code"] == -32601


def test_run_script_through_the_real_service(tmp_path, monkeypatch):
    from giskard.service import Service
    monkeypatch.setenv("GISKARD_RUNTIME_DIR", tempfile.mkdtemp(prefix="gsk"))
    monkeypatch.setenv("GISKARD_PIPE_TAG", "-" + uuid.uuid4().hex[:8])
    monkeypatch.setenv("GISKARD_SCHEDULES_DIR", str(tmp_path / "schedules"))
    svc = Service("fake", debug_dir=os.path.join(tmp_path, "debug"))
    ready = threading.Event()
    t = threading.Thread(target=svc.serve, args=(ready,), daemon=True)
    t.start()
    assert ready.wait(5)
    script = tmp_path / "s.yaml"
    script.write_text("steps:\n  - click: [10, 20]\n")
    try:
        r = _talk(McpServer(), {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                "params": {"name": "giskard_run_script",
                                           "arguments": {"path": str(script), "wait": True, "timeout": 10}}},
                  {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "giskard_jobs"}})
        job = json.loads(r[0]["result"]["content"][0]["text"])
        assert job["state"] == "done", job
        jobs = json.loads(r[1]["result"]["content"][0]["text"])
        assert jobs[0]["kind"] == "play"
    finally:
        svc.shutdown()
        t.join(5)
