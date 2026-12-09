# giskard: notes for Claude Code

giskard is an AutoHotkey-like desktop automation tool that sees the screen (OpenCV, OCR) and
acts (portal input). Solo project by Resh (GitHub `reshdesu`), Apache-2.0.
Repo: https://github.com/reshdesu/giskard

## Read first
- `docs/PLAN.md`: **Now** (last done, waiting on, next step), how to resume, and the phases
  with checkboxes. If the user just says "continue", do the next step there.
- `docs/SPEC.md`: how everything works, on Ubuntu and Windows.
- `docs/DECISIONS.md`: what was decided and why. Add a row for every new decision.
- Mockups (design canvas): https://claude.ai/artifact/MzFtkoMdNhFKJSuPwUesLA

## Project rules
- **Mockups first.** Before any UI is built or changed, make or update the mockups and get the
  person's review. UI is then built to match them (fidelity score, region names = `data-ui` tags), with nothing
  extra: no tooltip, menu, state or interaction that no board shows (`tests/test_no_extras.py`).
- **KISS, and performance and UX together.** Pick the simplest design that is both fast and
  pleasant; never trade one for the other. Measure speed (show real timings), don't assume it.
- **Never silent.** Screen capture and input on Linux only go through xdg-desktop-portal with
  the user's own yes/no. Never bypass it.
- **Both OSes.** Every feature ships on Ubuntu (GNOME Wayland) and Windows, with a Windows test
  plan (CI on `windows-latest` where possible). See the table in docs/SPEC.md.
- **Ask before system changes.** No apt installs, group changes, udev rules or services without
  the person's go-ahead.

## Stack
- Python 3.11+ core, PySide6 (Qt) for the UI (decided 2026-12-06), OpenCV 5.x.
- Linux backend: one RemoteDesktop + ScreenCast portal session (restore token), PipeWire frames
  through GStreamer, absolute pointer moves in stream coordinates. Windows backend: mss/WGC
  capture + SendInput, tested on GitHub Actions `windows-latest`.
- Keep logic testable without a display: `FakeBackend` + saved or synthetic screenshots.

## Layout
- `src/giskard/`: `geometry`, `frame`, `vision`, `keys`, `actions` (Bot), `script` (YAML steps),
  `record`, `ocr`, `cli`, `backends/` (`base`, `fake`, `portal`, `uinput`, `windows`).
- `tests/`: pytest; `-m live` for tests that need a real desktop session.
- `assets/`: final logo (approved 2026-12-07): filled green owl #468C4E, face cut out with SVG masks (heart-topped face line, two wing swooshes, big solid eyes, beak). App icon tiles: full face at 48 px and up (`app-icon*.svg`, `app-icon*-48.svg`); 32/24 and 16 px keep the outline, eyes and beak only. Tray: `giskard-symbolic.svg` (with eyes; `-plain` has none). Tray and every other state display use the owl state family in docs/SPEC.md "Owl states" (owl colour, or a corner badge below 48 px and a speech bubble at 48 px and up).

## Conventions
- venv: `uv venv --python /usr/bin/python3 --system-site-packages .venv` (system PyGObject).
  Run tests with `.venv/bin/pytest`.
- Git identity is repo-local: `reshdesu` <12244870+reshdesu@users.noreply.github.com>. Push with
  `git -c credential.helper= -c credential.helper='!gh auth git-credential' push origin main`.
- Keep changes small and tested. After each piece of work, tick PLAN.md and update its **Now**.
