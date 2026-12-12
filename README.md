<p align="center"><img src="https://raw.githubusercontent.com/reshdesu/jander/main/assets/logo-light.svg#gh-light-mode-only" width="96" alt="jander owl logo"><img src="https://raw.githubusercontent.com/reshdesu/jander/main/assets/logo-dark.svg#gh-dark-mode-only" width="96" alt="jander owl logo"></p>

# jander

Desktop automation that can **see** the screen, on Linux (GNOME Wayland) and Windows. It finds a
button by its picture or its words, clicks, types and waits, and it watches for a light turning
red or a bar draining. Record a flow once and replay it as an editable script, run it on a
schedule or a hotkey, or let an AI agent drive it over **MCP**. For the GUI work a command line
can't reach, in the spirit of AutoHotkey.

> Status: beta (0.1.0b2), an unsigned Python package. Installers come later.
> [Releases](https://github.com/reshdesu/jander/releases) · [Changelog](https://github.com/reshdesu/jander/blob/main/CHANGELOG.md)

## What it does

- **Sees and acts.** OpenCV picture matching (multi-scale, colour-aware), OCR with Tesseract, and
  area watches: `wait_color` (a light turns red) and `wait_gauge` (a bar drops below half). Clicks,
  drags, scrolling, any-language typing and key combos.
- **Records.** Do a task once from the edge panel. jander saves each click as a small picture
  plus a step, so replay finds the button even after the window has moved.
- **Scripts.** A short YAML step format, or Python with `from jander import Bot`.
- **Agents (MCP).** `jander mcp` gives Claude and other agents screenshots, find, click, type,
  `jander_area`, and the ability to run your scripts. Each agent asks you once, and its actions
  queue on the jander service like any other job.
- **Runs in the background.** The jander service starts at login and runs jobs one screen at a
  time. It pauses while you use the computer, on schedules (YAML) and on your own hotkeys.
  A stop shortcut (Ctrl+Alt+End) cancels everything.
- **Private desktops.** A script can run on a hidden desktop while you keep working: Mutter on
  Linux, Windows Sandbox on Windows. You can watch it or take over.
- **Shows what it's doing.** A tray owl and an edge tab with a panel show the state, and the
  jander window shows scripts, runs and failures with what jander saw. The look follows your
  desktop's light, dark or high-contrast theme.
- **Respectful.** On Linux, screen and input only go through your desktop's own share dialog
  (xdg-desktop-portal). jander never grabs them silently. It also pauses while a game or other
  protected app runs. Nothing leaves your computer.

## Install

```bash
pip install --pre "jander[ui,ocr]"       # Windows: add ,windows
jander doctor                            # checks what's set up
```

On Ubuntu, create the environment with the system's PyGObject
(`uv venv --system-site-packages`), and for OCR, `sudo apt install tesseract-ocr`.

## Use it

```python
from jander import Bot

with Bot.connect() as bot:                 # GNOME asks to share the screen the first time
    bot.close_popup("update_later.png")
    bot.click("export.png")
    bot.wait("done.png", timeout=30)
    bot.wait_gauge((50, 2, 120, 12), "#3fae49", below=0.5, anchor="hp-label.png")
    bot.type("weekly-report.csv\n")
```

```yaml
jander: 1
steps:
  - click: crops/export.png
  - wait_color: "#d33"          # wait until the light turns red
    box: 1240,600,12,12
  - type: "weekly-report.csv\n"
```

```bash
jander record flows/report.yaml           # record a flow
jander play flows/report.yaml             # replay it
jander autostart on                       # start the service at login
claude mcp add jander -- jander mcp       # let Claude Code use jander
```

## Learn more

[How it works (SPEC)](https://github.com/reshdesu/jander/blob/main/docs/SPEC.md) ·
[Plan and status](https://github.com/reshdesu/jander/blob/main/docs/PLAN.md) ·
[Decisions](https://github.com/reshdesu/jander/blob/main/docs/DECISIONS.md) ·
[Security](https://github.com/reshdesu/jander/blob/main/SECURITY.md)

## License

Apache-2.0.
