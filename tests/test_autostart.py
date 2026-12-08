"""Autostart: unit/desktop files on Linux (systemctl faked), Run key on Windows (real registry in CI)."""
import sys
from pathlib import Path

import pytest

from giskard.backends.portal import APP_ID
from giskard.service import autostart as A


def test_unit_and_desktop_text():
    cmd = ["/opt/my env/bin/python", "-m", "giskard", "service"]
    unit = A.unit_text(cmd)
    assert 'ExecStart="/opt/my env/bin/python" -m giskard service' in unit
    assert "WantedBy=graphical-session.target" in unit and "PartOf=graphical-session.target" in unit
    d = A.desktop_text(cmd)
    assert f"Icon={APP_ID}" in d and "Name=giskard" in d
    assert A.UNIT == f"app-{APP_ID}.service"       # the portal reads the app id from this name


def test_linux_enable_disable(tmp_path, monkeypatch):
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    calls = []

    class R:
        stdout = "enabled\n"

    def run(argv, **kw):
        calls.append(argv)
        return R()

    a = A.LinuxAutostart(home=tmp_path, run=run)
    paths = a.enable(["/usr/bin/python3", "-m", "giskard", "service"])
    assert a.unit.read_text().startswith("[Unit]")
    assert a.desktop.name == f"{APP_ID}.desktop" and a.desktop.exists()
    assert ["systemctl", "--user", "enable", "--now", A.UNIT] in calls
    assert all(Path(p).is_relative_to(tmp_path) for p in paths)
    assert a.status()["installed"]
    removed = a.disable()
    assert a.unit in removed and not a.unit.exists() and not a.desktop.exists()
    assert ["systemctl", "--user", "disable", "--now", A.UNIT] in calls


def test_windows_waits_for_msix():
    a = A.WindowsAutostart()
    assert not a.status()["enabled"] and a.disable() == []
    with pytest.raises(RuntimeError, match="MSIX"):
        a.enable()
