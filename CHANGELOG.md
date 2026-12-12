# Changelog

Each change adds a line under **Unreleased**. Before tagging, rename that section to the
version and date (`## 0.3.0 (2027-01-15)`) and start a new empty Unreleased above it. The release
job uses the tag's section as the release notes. Versions follow SemVer in PEP 440 form
(`0.3.0`, `0.3.0b1`).

## Unreleased

- Windows private desktops: the helper inside Windows Sandbox now answers only the giskard that
  started it (random token per desktop), so other programs can't see or drive the Sandbox.
- CI: actions pinned to commits and the token read-only. `SECURITY.md` says how to report a
  vulnerability.

## 0.1.0b1 (2026-12-12)

First beta. Unsigned Python package only (wheel and source); installers and signing come later.

- Find things on screen by picture or text, then click, wait, type, drag and scroll. Scripts in
  YAML or Python (`from giskard import Bot`).
- Record a flow from the edge panel and replay it as an editable script.
- Linux (GNOME Wayland): screen and input only through the desktop's own share prompt
  (xdg-desktop-portal), remembered after the first yes.
- Windows: capture and input built in, tested on Windows 11 and in CI.
- Background service with a job queue, schedules, custom hotkeys and one stop key
  (Ctrl+Alt+End). Pauses when you come back to the keyboard.
- Edge panel and tray owl showing what giskard is doing, in light, dark and high contrast.
- giskard window: Scripts, Failure (see why a run stopped, fix it, run again from that step)
  and Desktops.
- Private desktops: scripts run on their own hidden desktop while you keep working (Linux:
  headless mutter, opt-in; Windows: Windows Sandbox, one at a time).
- MCP server so AI agents can drive giskard, off by default, asks your consent per agent.
- Works fully offline: no network, no telemetry.
