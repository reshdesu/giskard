"""Start the giskard service at login, and give it its own app identity.

Linux: a systemd user unit named ``app-<app id>.service`` (the portal reads the app id from that
name), tied to the graphical session, plus a ``.desktop`` file and icon with the same id so
GNOME's screen-sharing dialog says "giskard". Windows: the MSIX StartupTask, once giskard is
packaged (never a Run key).

Only ever installed after the person says yes (first run asks; ``giskard autostart on`` is the
manual way). ``off`` removes everything it added.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from ..backends.portal import APP_ID

UNIT = f"app-{APP_ID}.service"
ASSETS = Path(__file__).resolve().parents[3] / "assets"


def service_command(python: str | None = None) -> list[str]:
    """The command that runs the service: this interpreter, ``-m giskard service``."""
    return [python or sys.executable, "-m", "giskard", "service"]


def _quote(arg: str) -> str:
    return f'"{arg}"' if (" " in arg or not arg) else arg


def unit_text(cmd: list[str]) -> str:
    return f"""[Unit]
Description=giskard service (desktop automation)
Documentation=https://github.com/reshdesu/giskard
PartOf=graphical-session.target
After=graphical-session.target

[Service]
Type=simple
ExecStart={' '.join(_quote(a) for a in cmd)}
Restart=on-failure
RestartSec=5

[Install]
WantedBy=graphical-session.target
"""


def desktop_text(cmd: list[str]) -> str:
    return f"""[Desktop Entry]
Type=Application
Name=giskard
Comment=Desktop automation that sees the screen
Icon={APP_ID}
Exec={' '.join(_quote(a) for a in cmd)}
Terminal=false
NoDisplay=true
Categories=Utility;
"""


class LinuxAutostart:
    def __init__(self, home: Path | None = None, run=subprocess.run):
        home = home or Path.home()
        cfg = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
        data = Path(os.environ.get("XDG_DATA_HOME") or home / ".local/share")
        self.unit = cfg / "systemd/user" / UNIT
        self.desktop = data / "applications" / f"{APP_ID}.desktop"
        self.icon = data / "icons/hicolor/scalable/apps" / f"{APP_ID}.svg"
        self._run = run

    def _systemctl(self, *args: str, check: bool = True):
        return self._run(["systemctl", "--user", *args], check=check, capture_output=True, text=True)

    def enable(self, cmd: list[str] | None = None, start: bool = True) -> list[Path]:
        cmd = cmd or service_command()
        for path, text in ((self.unit, unit_text(cmd)), (self.desktop, desktop_text(cmd))):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        logo = ASSETS / "app-icon.svg"
        if logo.exists():
            self.icon.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(logo, self.icon)
        self._systemctl("daemon-reload")
        self._systemctl("enable", *(["--now"] if start else []), UNIT)
        return [self.unit, self.desktop, self.icon]

    def disable(self) -> list[Path]:
        self._systemctl("disable", "--now", UNIT, check=False)
        removed = [p for p in (self.unit, self.desktop, self.icon) if p.exists()]
        for p in removed:
            p.unlink()
        self._systemctl("daemon-reload", check=False)
        return removed

    def status(self) -> dict:
        enabled = self._systemctl("is-enabled", UNIT, check=False).stdout.strip()
        active = self._systemctl("is-active", UNIT, check=False).stdout.strip()
        return {"installed": self.unit.exists(), "enabled": enabled == "enabled",
                "running": active == "active", "where": str(self.unit)}


class WindowsAutostart:
    """Windows starts giskard through the MSIX package's StartupTask (declared, and shown in
    Settings and Task Manager), never a Run key (SPEC "Starts at login"). Until giskard ships
    as an MSIX there is nothing to switch on."""

    MESSAGE = "on Windows, starting at login comes with the MSIX package (not built yet)"

    def enable(self, cmd=None, start=True):
        raise RuntimeError(self.MESSAGE)

    def disable(self):
        return []

    def status(self) -> dict:
        return {"installed": False, "enabled": False, "note": self.MESSAGE}


def autostart():
    return WindowsAutostart() if sys.platform == "win32" else LinuxAutostart()
