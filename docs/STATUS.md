# giskard status and handoff

Last updated: 2026-12-06.

## Steps

| Step | What | Status |
| --- | --- | --- |
| 0.1 | Repo, design, final owl logo (assets/), mockups (6 boards, reviewed once) | Done |
| 0.1 | Core: geometry, frames, vision (coarse-to-fine), Bot, YAML scripts, CLI, FakeBackend tests | Done (24 tests) |
| 0.1 | Linux portal backend (RemoteDesktop + ScreenCast, restore token, PipeWire via GStreamer) | Written, not yet run live |
| 0.1 | Windows backend (mss + SendInput) + CI on windows-latest | Written; CI runs it live |
| 0.2 | Live bench on odin: session open, capture, match, capture-to-click (`giskard bench`) | Done 2026-12-07 (results below) |
| 0.2 | Always-on-top spike (`spikes/always_on_top.py`: Qt on Wayland vs XWayland) | Done: XWayland stays on top, native Wayland doesn't |
| 0.2 | Edge panel spike: hover, drag to any edge/monitor, snap, remember, 4 ms frames | Done (see design.md) |
| 0.2 | Theme tokens (design/tokens.json) and the Theme, Type and EdgePanel boards | Done; awaiting review |
| 0.2 | Recorder without grabbing: evdev events + ScreenCast cursor metadata | Open (pipewiresrc lacks cursor meta) |
| 0.3 | GlobalShortcuts stop key, notifications, Background portal | |
| 0.4 | PySide6 UI built from the approved mockups, fidelity score | After mockup approval |

## Live results on odin (2026-12-07, GNOME 50 Wayland, one 1920x1080 screen shared)

| Step | Median | p90 |
| --- | --- | --- |
| Portal session open, first run (includes the person answering GNOME's dialog) | 10.8 s | |
| Portal session open, second run (restore token, no dialog) | 256 ms | |
| Grab whole screen 1920x1080 | 0.7-0.9 ms | 1.1 ms |
| Find 64 px target, whole screen | 8.3 ms | 8.9 ms |
| Find 64 px target, 400x300 region | 2.1 ms | 2.2 ms |
| Capture -> find (region) -> pointer move sent | 3.8 ms | 4.0 ms |
| Single portal pointer call | 0.5 ms | 0.6 ms |

Always on top: a Qt window with WindowStaysOnTopHint is covered by a focused fullscreen window
on native Wayland, but stays on top under XWayland (`QT_QPA_PLATFORM=xcb`). Screenshots in
`debug/aot-*.png` (not committed).

## Run

```bash
uv venv --python /usr/bin/python3 --system-site-packages .venv
uv pip install --python .venv -e ".[dev]"
.venv/bin/pytest
.venv/bin/giskard doctor            # static checks
.venv/bin/giskard bench             # live: GNOME asks to share once
.venv/bin/python spikes/always_on_top.py
```

## Handoff

**Built:** core library and CLI (`doctor`, `shot`, `find`, `click`, `play`, `record`, `bench`,
`forget`), FakeBackend tests, Windows backend + CI, portal backend (untested live), logo assets.
Whole-desktop match on 3840x1080 went from ~115 ms to ~28 ms with coarse-to-fine; a 400x300
region match is ~2 ms.

**Decided:** Python + PySide6. Mockups first for any UI. KISS, performance and UX together.
Linux input and capture only through the portal. No mouse grabbing in shipped code.

**Next, in order:**
1. Mockup sign-off (Theme, Type and EdgePanel boards are new; every board now uses Inter).
2. Windows CI smoke test for the edge panel (launch, SendInput to the edge, screenshots).
3. Recorder: cursor position from ScreenCast metadata (PyO3/pipewire-rs or ctypes), drop the grab.
4. GlobalShortcuts portal for the stop shortcut.
5. Benchmark Holo2-4B vs Qwen3-VL-2B on odin for the vision fallback.

**Notes from odin:** sharing both screens works (one PipeWire connection per stream). If GNOME's
"Allow remote interaction" switch is off, the backend now forgets the grant and says so.

**Open questions:** Tesseract vs RapidOCR as the OCR default (nothing installed yet; ask before
apt installs).
