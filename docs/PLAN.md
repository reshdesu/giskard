# giskard plan

The plan to follow and resume from. Tick boxes as work lands, and keep **Now** current.
How things work: [SPEC.md](SPEC.md). Why: [DECISIONS.md](DECISIONS.md).
Mockups: https://claude.ai/artifact/MzFtkoMdNhFKJSuPwUesLA

## Now

- **Last done (2026-12-07):** spec, plan and decision log; Windows CI edge panel test green;
  theme moved to pearl and slate (no pure white or black) on every board; soft shadow on the
  edge tab; 4/8 px corner rule; first-run share step redrawn from a real GNOME screenshot. Antivirus review: distribution and
  signing plan confirmed (SPEC "Release and antivirus"); its proposed architecture changes (login task via
  MSIX, no Windows hidden desktop, hooks only while recording, untrusted scripts need an allow) await review
  with the architecture page.
- **Waiting on the person:** architecture review (8 decisions on the diagram page), mockup sign-off (Theme, Type, EdgePanel, and the re-themed screens).
- **Mockup feedback to apply first (2026-12-07):** Error tab keeps its arrow with a small amber "!"
  badge instead of turning fully amber (asked; waiting for a yes). Add a visible green status: Running
  keeps the green sweep plus a static green dot, and a short green "Done" tick after a run finishes.
- **Next step:** architecture rethink. New use cases (deck builder, background and scheduled jobs,
  hidden desktop, app packs, testing, MCP) need a fresh architecture; an architecture diagram
  is posted (Phase 1.5) and waiting for the person's review. After sign-off: spikes, then Phase 2.
- **Mockup sources:** `design/mockups/` holds the generators and board files. Rebuild with
  `python3 design/build_theme.py`, then the `gen_*.py` scripts, and publish the boards to the
  mockups artifact as files under `project/`.

## How to resume

1. Read this file's **Now**, then the first unticked box in the current phase.
2. `uv venv --python /usr/bin/python3 --system-site-packages .venv && uv pip install --python .venv -e ".[dev]"`
3. `.venv/bin/pytest` must pass before and after a change.
4. Live checks on odin: `.venv/bin/giskard bench` and `.venv/bin/python spikes/edge_panel.py`.
   GNOME asks once to share: click each screen (no "all screens" button), "Allow remote interaction" on, "Remember" ticked.
   `giskard forget` drops the saved grant.
5. Any UI change: update the mockups first and get the person's review.
6. Commit small, push to main, keep CI green (Ubuntu and Windows), update **Now**.

## Phase 0: foundation (done)

- [x] Repo, licence, README with repo and mockups links
- [x] Stack decided: Python + PySide6, OpenCV 5
- [x] Core: geometry, frames, vision (coarse-to-fine), Bot actions, YAML scripts, CLI
- [x] FakeBackend tests (24), CI on Ubuntu and Windows, Python 3.12 and 3.13
- [x] Linux portal backend: RemoteDesktop + ScreenCast, restore token, PipeWire via GStreamer
- [x] Windows backend: mss + SendInput, live-tested in CI
- [x] Final logo (filled owl) in `assets/`

## Phase 1: prove it on odin (done)

- [x] Live bench: 3.8 ms capture -> find -> move; 256 ms reconnect with the saved grant
- [x] Both screens shared (one PipeWire connection per stream)
- [x] View-only grant detected and explained
- [x] Always-on-top: works under XWayland, not native Wayland
- [x] Edge panel spike: invisible strip + tab, opens on every touch on all five outer edges,
      drag to any edge or monitor, snap, remember, 4 ms frames on a 180 Hz screen
- [x] Theme tokens with WCAG and colour-blind checks (`design/tokens.json`)
- [x] Theme, Type and EdgePanel mockup boards; Inter everywhere
- [x] Pearl and slate neutrals (no pure white or black); every board moved onto the tokens

## Phase 1.5: architecture rethink

- [x] Architecture diagram covering every use case in SPEC, both OSes, offline:
      https://claude.ai/artifact/FQ4yLY17Sw1J3W2DcTedy3 (source `docs/architecture/index.html`)
- [ ] Person reviews and approves it; record the outcome in DECISIONS
- [ ] Update SPEC architecture sections and re-order the phases below to match

## Phase 2: core gaps (both OSes)

- [x] Windows CI: edge panel opens and hides (green on windows-latest, 3.12 and 3.13)
- [ ] Recorder without grabbing: evdev events + ScreenCast cursor metadata (PyO3 or ctypes);
      Windows: low-level mouse/keyboard hooks. Accept: record 10 clicks, replay finds all 10
- [ ] Stop shortcut: GlobalShortcuts portal / RegisterHotKey. Accept: stops a run within 100 ms
- [ ] OCR default chosen (Tesseract vs RapidOCR) after a quick accuracy and speed check; ask
      before any apt install
- [ ] Missed-screen check: compare shared streams with the OS's monitors and name any screen
      giskard can't see, with a button to ask again. Accept: share one of two screens, get told
- [ ] GNOME's share dialog says "An app": install a `.desktop` file and register the app id
      (host Registry portal) so it says giskard. Accept: dialog names giskard
- [ ] Typing beyond US layout (keysym path on Linux, Unicode SendInput on Windows)

## Phase 3: UI from the mockups (after sign-off)

- [ ] Mockup sign-off from the person
- [ ] Qt theme from `design/tokens.json` (light, dark, both high-contrast), follows the OS
      setting; Inter and JetBrains Mono bundled and subset
- [ ] Edge panel (EdgePanel board): tab, panel, activity indicator, drag/snap/remember,
      reduced motion. Linux XWayland override-redirect; Windows tool window
- [ ] First run, Scripts, Recorder, Failure, Target editor windows
- [ ] Fidelity score test per screen and theme; 100% or approved gaps
- [ ] Windows: screenshots of each screen in CI, VM checklist run once

## Phase 4: agents and smarts

- [ ] Demand and market review, including current agent workflows (see SPEC, To research)
- [ ] Screenshots to PowerPoint: user-defined multi-shot layouts, template placeholders, reorder,
      python-pptx export; LibreOffice render + snapshot test in CI
- [ ] Background daemon, job queue and scheduler; idle/away runs that pause on input; hidden
      desktop on Linux (nested headless session) and Windows (separate session or VM)
- [ ] Quick lookup templates (search, chat site)
- [ ] App packs: label elements, name actions, loop over data lists, share packs
- [ ] Visual testing mode: assertions, failure shots, CI exit codes, MCP-driven runs

- [ ] MCP server (`giskard mcp`, stdio, off by default, consent, indicator, stop wins)
- [ ] Local vision fallback: benchmark Holo2-4B vs Qwen3-VL-2B on odin, pick the default,
      llama.cpp server integration, confirm-and-save-template flow, optional bigger models
- [ ] Offline mode setting; offline model import with SHA-256 check; CI run with no network

## Phase 5: release

- [ ] Hooks: `.pre-commit-config.yaml` (ruff, file checks, 500 KB guard, gitleaks; SHA-pinned) + CI lint job
- [ ] CI: offline job, pip-audit, nightly unsigned package build + Defender scan
- [ ] Versions from tags (`hatch-vcs`), `CHANGELOG.md` with an Unreleased section
- [ ] `release.yml` on `v*` tags: build, SignPath, rescan, draft release with checksums/SBOM/provenance,
      `release` environment approval, PyPI trusted publishing, winget + Flathub updates for stable only
- [ ] Packaging spike: embeddable CPython + signed launcher vs Nuitka standalone (folder), scanned side by side
- [ ] Windows: MSIX on GitHub Releases + winget manifest (no Store); Linux: Flathub + .deb; PyPI for pipx
- [ ] Apply to SignPath Foundation after the first public release; "Code signing policy" page; sign every own PE
- [ ] Drop OpenCV's FFmpeg DLL; test the signed package on a Windows 11 VM with Smart App Control on;
      Certum Open Source cert (EUR 49/yr) only if third-party DLLs are blocked
- [ ] CI release gate: Defender (MpCmdRun) on windows-latest, ClamAV on Ubuntu, signtool verify of every PE;
      SHA-256 hashes, SBOM, build attestation; manual VirusTotal check; false-positive report routine
- [ ] Enterprise allowlisting docs page (publisher, thumbprint, hashes, WDAC/AppLocker rules, behaviours)
- [ ] Offline installer; no telemetry or update checks unless opted in
- [ ] Docs: user guide, script format, MCP setup

## Reference: measured on odin (2026-12-07)

| Step | Median |
| --- | --- |
| Capture -> find (400x300 region) -> pointer move | 3.8 ms |
| Find 64 px target, both screens | 17.6 ms |
| Reconnect with saved grant | 256 ms |
| Edge touched -> panel fully open (200 ms slide) | 230-270 ms |
| Slide frame interval | 4.1 ms median, 19 ms worst |
