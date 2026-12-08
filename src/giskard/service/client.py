"""Thin client every front door uses to talk to the service."""

from __future__ import annotations

import itertools
import json
import threading
from multiprocessing.connection import Client as _Conn

from .transport import authkey, endpoint


class ServiceNotRunning(ConnectionError):
    pass


class ServiceError(RuntimeError):
    pass


class Client:
    def __init__(self, timeout: float = 5.0):
        address, family = endpoint()
        try:
            key = authkey()
        except FileNotFoundError as e:
            raise ServiceNotRunning("the giskard service is not running (start it with: giskard service)") from e
        result: dict = {}

        def connect():
            try:
                result["conn"] = _Conn(address, family, authkey=key)
            except Exception as e:  # noqa: BLE001
                result["err"] = e

        t = threading.Thread(target=connect, daemon=True)
        t.start()
        t.join(timeout)
        if "conn" not in result:
            raise ServiceNotRunning(f"can't reach the giskard service at {address}: {result.get('err', 'timed out')}")
        self._conn = result["conn"]
        self._ids = itertools.count(1)

    def call(self, method: str, **params):
        rid = next(self._ids)
        self._conn.send_bytes(json.dumps({"id": rid, "method": method, "params": params}).encode())
        resp = json.loads(self._conn.recv_bytes())
        if "error" in resp:
            raise ServiceError(resp["error"])
        return resp["result"]

    def close(self) -> None:
        self._conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
