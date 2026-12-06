# Giskard design (v0.1)

Giskard is an AutoHotkey-like desktop automation tool that can **see** the screen and act on
it: find a button by its picture or its text, click it, wait for a window, close a popup, type.
It is for GUI work that a command line can't reach.

## Goals

1. Scripts that are readable and editable: a Python API first, and a small YAML step format
   that record-and-replay writes and people can hand-edit.
2. Clicks land exactly where intended, whatever the display scaling, monitor layout or
   pointer acceleration.
3. Never silent. Seeing the screen and driving input on Linux always goes through the
   desktop's own permission dialog (xdg-desktop-portal). A run can reuse a grant the user
   already gave (a restore token), but it never bypasses it.
4. Cross-platform by design: Linux/Wayland first, Windows next.

Project rules: mockups before any UI, KISS, and performance and UX together (never one for the
other). See CLAUDE.md. All logic above the backend is
   pure Python + OpenCV and is tested against saved screenshots, so it runs in CI on both OSes.

Non-goals for v1: LLM-driven agents, games with anti-cheat, X11.

Stack (decided 2026-12-06): Python core, **PySide6 (Qt)** UI built from the approved mockups,
OpenCV 5.x. Rust only as an optional escape hatch for the Linux PipeWire piece.

## Architecture

```
 scripts / CLI / recorder
          │
     Bot (actions)  ── click, wait, exists, type, press, close_popup, read_text
          │
   vision ─ template match (multi-scale), colour checks, OCR (Tesseract, optional)
          │
   Backend (thin)  ── Capture: grab() -> Frame (numpy BGR + geometry)
                      Input:   move_abs, button, scroll, key
          │
 ┌────────┼──────────────────────────┬────────────────────┐
 Portal (Linux)            uinput (Linux)          Windows             Fake
 RemoteDesktop+ScreenCast   input fallback          mss + SendInput     saved screenshots,
 PipeWire frames, input     absolute device         (CI-tested)         records actions
 via Notify* calls
```

### Coordinates

There is one coordinate space everywhere above the backend: **desktop logical pixels**, the
layout GNOME reports (for example HDMI-1 at 0,0 and DP-3 at 1920,0). A `Frame` carries the
monitor rectangles it was captured from and its own pixel scale, so a match found in a frame
maps back to logical desktop coordinates exactly, including fractional scaling where the
captured buffer is larger than the logical size.

### Linux capture and input: one portal session

GNOME 50 offers `org.freedesktop.portal.RemoteDesktop` v2 and `ScreenCast` v5. Giskard opens
**one RemoteDesktop session with screen cast attached**. The user sees one GNOME dialog that
says exactly what is shared (which monitors, plus keyboard and pointer) and can say no. With
`persist_mode=2` the portal returns a restore token, which Giskard stores in
`~/.config/giskard/portal.json`; later runs pass it so the user isn't asked every time, and the
grant can be revoked in GNOME Settings at any time.

- **Frames**: each shared monitor is a PipeWire stream. Giskard reads it with GStreamer
  (`pipewiresrc ! videoconvert ! appsink`), keeping the latest frame per stream.
- **Pointer**: `NotifyPointerMotionAbsolute(stream, x, y)` places the pointer at an exact
  position in that monitor's stream coordinates. Absolute motion skips pointer acceleration
  entirely, and stream coordinates are logical pixels, so scaling is handled by the compositor.
- **Buttons, wheel, keys**: `NotifyPointerButton`, `NotifyPointerAxisDiscrete`,
  `NotifyKeyboardKeycode` (Linux evdev keycodes).

Fallback input: a uinput virtual device (via python-evdev). It registers as an **absolute**
pointer (like a tablet), which also avoids acceleration. It needs write access to
`/dev/uinput`; on this machine the user already has it through a systemd `uaccess` ACL, so no
group change or ydotoold service is needed. The portal path is preferred because it asks.

### Windows backend (later, CI from day one)

Capture with `mss` (DXcam later if speed matters). Input with `SendInput` through ctypes,
using `MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK` (absolute, no acceleration) and making
the process per-monitor DPI aware so logical = physical. A GitHub Actions `windows-latest`
runner has a real interactive desktop, so CI can capture, move the pointer and read it back
with `GetCursorPos`.

## Vision

- **Templates**: `cv2.matchTemplate` with `TM_CCOEFF_NORMED`, coarse-to-fine (half-scale pass,
  then confirm at full size) for big searches, optional search region, optional
  scale range (for templates recorded at another scaling), non-maximum suppression for
  `find_all`. Grayscale by default; colour mode when the button only differs by colour.
- **Colours**: `pixel(x, y)` and `color_at(..., tolerance)` for state checks (a green LED, a
  disabled button).
- **Text**: Tesseract through `pytesseract`, optional. `find_text("Save")` returns word boxes
  in desktop coordinates. Needs the `tesseract-ocr` system package.

## Actions (the Bot)

```python
from giskard import Bot
bot = Bot.connect()                     # portal on Linux, asks once
bot.click("assets/save.png")            # find then click the centre
bot.wait("assets/done.png", timeout=30) # poll until visible
bot.close_popup("assets/popup_x.png")   # click it if present, no error if not
bot.type("hello\n")
bot.press("ctrl+s")
```

Every action that targets an image takes `region=`, `threshold=`, `timeout=` and an `offset=`
for clicking beside the match. Failures raise `NotFound` with the best score seen and save a
debug screenshot with the search region and best candidate drawn on it.

## Teaching

v1 is **record and replay**. `giskard record flow.yaml` watches mouse and keyboard. At each
click it saves a crop around the pointer (a 64x64 patch by default) and the click offset inside
it, and writes a step. On replay each click step finds its crop on screen (so the button can
have moved) and clicks at the same offset. Typing is collected into `type` steps. The YAML is
meant to be edited: change thresholds, add `wait`, delete noise.

Pointer position on Wayland: clients can't read the global pointer position, and no portal lets
an app observe input. The plan (from the stack review) is read-only evdev for button and key
events plus the pointer position from the ScreenCast stream's cursor metadata, cropping from the
frame just before the click. GStreamer's `pipewiresrc` doesn't expose cursor metadata, so this
needs either a small PyO3 module (pipewire-rs) or libpipewire through ctypes. The draft in
`record.py` grabs the mouse instead; it is a stopgap and must not ship (a crash would leave a dead
mouse). Recording stays opt-in and says plainly that it reads keyboard and mouse events.

Later: a point-and-label editor (draw a box on a screenshot, name it), and a vision-LLM
fallback for "click the thing that looks like X" when templates fail (research item).
Playwright is a separate optional add-on for web pages, where DOM selectors beat pixels.

## Testing

- Unit tests use synthetic screenshots drawn with OpenCV, and saved screenshots under
  `tests/data/`. The `FakeBackend` serves frames and records every input call, so actions,
  replay and the recorder's cropping are tested without a display.
- GitHub Actions runs the suite on `ubuntu-latest` and `windows-latest`; the Windows job also
  runs a live smoke test of the Windows backend.
- `giskard doctor` checks the live setup on a real desktop (portal versions, PipeWire, uinput
  access, Tesseract) and `giskard doctor --live` opens a portal session and does a round trip.

## Roadmap

| Step | What |
| --- | --- |
| 0.1 | Scaffold, design, vision, Bot, fake backend, YAML replay, CLI, CI |
| 0.2 | Portal backend live-tested on odin; uinput fallback; recorder |
| 0.3 | Windows backend in CI; OCR actions; debug screenshots |
| 0.4 | Hotkeys (GlobalShortcuts portal) so scripts can be triggered like AHK |
| 0.5 | Point-and-label editor |
| later | Vision-LLM fallback, Playwright add-on |
