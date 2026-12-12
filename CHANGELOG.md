# Changelog

Each change adds a line under **Unreleased**. Before tagging, rename that section to the
version and date (`## 0.3.0 (2027-01-15)`) and start a new empty Unreleased above it. The release
job uses the tag's section as the release notes. Versions follow SemVer in PEP 440 form
(`0.3.0`, `0.3.0b1`).

## Unreleased

## 0.1.0b3 (2026-12-12)

Beta. Unsigned Python package only (wheel and source); `pip install --pre jander`.

- Watch an area: `wait_color` (a light turns red) and `wait_gauge` (a bar drops below or rises above a level) in scripts and Python, boxes anchored to a picture so they follow the window; `jander_area` for agents.
- `jander_area` MCP tool: measure an area's colour share or a bar's level for agents.
- OCR default stays Tesseract after a speed and accuracy check against RapidOCR.
- README and PyPI page describe everything jander does, including the MCP server for agents.

## 0.1.0b2 (2026-12-12)

First beta under the jander name (0.1.0b1 was built as giskard and never published). Unsigned Python
package only (wheel and source); installers and signing come later.

- Find things on screen by picture or text, then click, wait, type, drag and scroll. Scripts in
  YAML or Python (`from jander import Bot`).
- Record a flow from the edge panel and replay it as an editable script.
- Linux (GNOME Wayland): screen and input only through the desktop's own share prompt
  (xdg-desktop-portal), remembered after the first yes.
- Windows: capture and input built in, tested on Windows 11 and in CI.
- Background service with a job queue, schedules, custom hotkeys and one stop key
  (Ctrl+Alt+End). Pauses when you come back to the keyboard.
- Edge panel and tray owl showing what jander is doing, in light, dark and high contrast.
- jander window: Scripts, Failure (see why a run stopped, fix it, run again from that step)
  and Desktops.
- Private desktops: scripts run on their own hidden desktop while you keep working (Linux:
  headless mutter, opt-in; Windows: Windows Sandbox, one at a time).
- MCP server so AI agents can drive jander, off by default, asks your consent per agent.
- Works fully offline: no network, no telemetry.
- The helper inside Windows Sandbox answers only the jander that started it (random token per
  desktop). `SECURITY.md` says how to report a vulnerability privately.

New since the giskard build:

- Renamed from giskard to jander (the giskard name is taken on PyPI): package, `jander` command,
  `import jander`, app id `io.github.reshdesu.jander`, `JANDER_*` environment variables, MCP tools
  `jander_*` and settings in `~/.config/jander`.
- Delete a script from the jander window (trash icon on the script, or the Delete key in the list). It asks first and moves the script and its pictures to the Trash.
- Window toolbars use joined icon buttons with tooltips.
- `jander protected off | on | status`: people can turn off the protected-apps (game) check
  themselves, after a caution about bans. On by default; `jander doctor` warns while it is off. `jander protected window` shows the
  same switch on screen, with the caution, a confirm step and a warning while off.
- Tests no longer read your real protected-apps list, so a running game can't fail them.
- The protected-apps window draws its own background in dark themes.
- The fidelity score also counts design quality (cut-off text, off-centre icons, button heights, contrast).
- `jander doctor` names any screen left out of GNOME's share dialog (the service reports it as `missed_screens`).
- Runs pause (and stop) inside long waits and recorded delays too, not only between steps; time paused doesn't use up a wait's timeout.
- Typing: Windows line endings type one Enter, tab presses Tab on Windows, and emoji type correctly on Windows.
- jander follows the desktop's light/dark and high-contrast setting, live: window, edge panel, tab and tray owl switch within a second without a restart. Dark when the desktop says nothing; `--theme` still forces one.
- Published to PyPI when the GitHub release is published (trusted publishing, no stored token).

## 0.1.0b1 (2026-12-12, not published)

First beta. Unsigned Python package only (wheel and source); installers and signing come later.

- Find things on screen by picture or text, then click, wait, type, drag and scroll. Scripts in
  YAML or Python (`from jander import Bot`).
- Record a flow from the edge panel and replay it as an editable script.
- Linux (GNOME Wayland): screen and input only through the desktop's own share prompt
  (xdg-desktop-portal), remembered after the first yes.
- Windows: capture and input built in, tested on Windows 11 and in CI.
- Background service with a job queue, schedules, custom hotkeys and one stop key
  (Ctrl+Alt+End). Pauses when you come back to the keyboard.
- Edge panel and tray owl showing what jander is doing, in light, dark and high contrast.
- jander window: Scripts, Failure (see why a run stopped, fix it, run again from that step)
  and Desktops.
- Private desktops: scripts run on their own hidden desktop while you keep working (Linux:
  headless mutter, opt-in; Windows: Windows Sandbox, one at a time).
- MCP server so AI agents can drive jander, off by default, asks your consent per agent.
- Works fully offline: no network, no telemetry.
- The helper inside Windows Sandbox answers only the jander that started it (random token per
  desktop). `SECURITY.md` says how to report a vulnerability privately.
