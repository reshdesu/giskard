<p align="center"><img src="assets/logo-light.svg#gh-light-mode-only" width="96" alt="giskard owl logo"><img src="assets/logo-dark.svg#gh-dark-mode-only" width="96" alt="giskard owl logo"></p>

# giskard

Desktop automation that can **see** the screen: find a button by its picture or its text,
click it, wait for a window, close a popup, type. For the GUI work a command line can't reach.
In the spirit of AutoHotkey, built for Linux (Wayland) first and Windows next.

- Repository: https://github.com/reshdesu/giskard
- Spec: [docs/SPEC.md](docs/SPEC.md) · Plan and status: [docs/PLAN.md](docs/PLAN.md) · Decisions: [docs/DECISIONS.md](docs/DECISIONS.md)
- UI mockups (review before any UI is built): https://claude.ai/artifact/MzFtkoMdNhFKJSuPwUesLA

> Status: beta. Releases (unsigned Python package for now): https://github.com/reshdesu/giskard/releases. What changed: [CHANGELOG.md](CHANGELOG.md).

## How it works

- **Seeing**: on GNOME, one xdg-desktop-portal RemoteDesktop + ScreenCast session. Your desktop
  asks once (you can say no, and revoke it later); frames arrive over PipeWire.
- **Acting**: absolute pointer moves through the same portal session, in each monitor's own
  coordinates, so display scaling and pointer acceleration never shift a click.
- **Finding**: OpenCV template matching (multi-scale, regions), colour checks, optional OCR.
- **Scripts**: a small YAML step format, or Python with `from giskard import Bot`.

```python
from giskard import Bot

with Bot.connect() as bot:            # GNOME asks to share screens + input the first time
    bot.close_popup("assets/update_later.png")
    bot.click("assets/export.png")
    bot.wait("assets/done.png", timeout=30)
    bot.type("weekly-report.csv\n")
```

## Quick start (Ubuntu 26.04, GNOME, Wayland)

```bash
uv venv --python /usr/bin/python3 --system-site-packages .venv   # needs system python3-gi
uv pip install --python .venv -e ".[dev]"
.venv/bin/giskard doctor            # checks portals, PipeWire, OCR
.venv/bin/giskard doctor --live     # opens a session (GNOME asks), measures capture and click
.venv/bin/pytest
```

## License

Apache-2.0.
