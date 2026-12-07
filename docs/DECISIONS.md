# Decisions

Short log of decisions and why. Newest last. Details live in [SPEC.md](SPEC.md).

| Date | Decision | Why |
| --- | --- | --- |
| 2026-12-06 | Name: giskard. Apache-2.0. Repo github.com/reshdesu/giskard | The person's choice |
| 2026-12-06 | Mockups before any UI; UI built to match (fidelity score) | Person's rule |
| 2026-12-06 | KISS, performance and UX together, never traded | Person's rule |
| 2026-12-06 | Desktop app, not web | Needs screen capture and input |
| 2026-12-06 | Python core + PySide6 UI, OpenCV 5; Rust dropped (escape hatch only) | Fastest path; Qt covers Linux and Windows; measured speed is ample |
| 2026-12-06 | Linux capture and input only through one xdg portal session with a restore token | Never silent: the user's own yes/no in GNOME's dialog |
| 2026-12-06 | No mouse grabbing in shipped code; recorder uses cursor metadata | A crash with a grab leaves a dead mouse |
| 2026-12-06 | Windows backend from day one, live-tested on `windows-latest` CI | Both OSes |
| 2026-12-07 | Logo: filled green owl #468C4E, wing swooshes, solid eyes; small sizes keep outline, eyes and beak | Person approved |
| 2026-12-07 | giskard sees all screens by default | Person agreed; anything on an unshared screen is invisible to it |
| 2026-12-07 | No floating window; an edge panel with only an arrow tab when hidden | Person's idea; spike proved it on GNOME (XWayland override-redirect) |
| 2026-12-07 | Tab is draggable to any outer edge of any monitor, snaps, remembers; left by default | Person's request; top/bottom cost 3 px of the bar or dock |
| 2026-12-07 | Activity on the tab: sweep (running), pulsing dot (recording), amber "!" (error); theme-coloured; still with reduced motion | UX call, person approved |
| 2026-12-07 | Smooth 200 ms ease-out slide, respects reduce-animations | Person's request; measured 4 ms frames |
| 2026-12-07 | Fonts: Inter (text optical size, +0.01em, no ligatures, tabular numbers) and JetBrains Mono, bundled | Readability; person dislikes letters crowding |
| 2026-12-07 | One theme palette for everyone: light, dark, two high-contrast; status by icon + word + lightness; colour-blind simulated | Person's request; per-type themes not needed |
| 2026-12-07 | `design/tokens.json` is the single source of design values | Code, mockups and fidelity score agree |
| 2026-12-07 | Every feature on both Ubuntu and Windows, with a Windows test plan | Person's standing rule |
| 2026-12-07 | Local vision fallback: Holo2-4B default, Qwen3-VL-2B and GroundGUI-8B optional, llama.cpp; no OmniParser/Moondream | Free to redistribute; person approved; benchmark before final |
| 2026-12-07 | Works fully offline; no telemetry or update checks unless opted in | Person's request (air-gapped use) |
| 2026-12-07 | Antivirus-safe releases: signing, no one-file packer, CI scans | Person's request |
| 2026-12-07 | MCP server so agents can use giskard; off by default, consent, stop wins | Person's idea; others exist on Linux, giskard adds deterministic image/text targets and both OSes |
| 2026-12-07 | No pure white or black in the theme: pearl for light, dark slate for dark, slate/pearl text, also in high contrast | Person's request; still AA everywhere and colour-blind checks unchanged |
| 2026-12-07 | Edge tab and panel are raised with a soft slate shadow, not an outline; high-contrast themes keep the outline | Person's suggestion; shadows read softer, but are too faint for high contrast |
| 2026-12-07 | Corners: 4 px for buttons, fields, chips and the tab; 8 px for panels, cards and dialogs; nested corners never larger; compact spacing | Native on GNOME and Windows 11 without losing space; person approved |
| 2026-12-07 | Flagship use case: screenshots to PowerPoint with user-defined multi-shot layouts, built with python-pptx from the user's template | Person's request; works on Linux and Windows without PowerPoint |
| 2026-12-07 | Background daemon with job queue and scheduler; screen jobs run when idle or on a hidden desktop | Person's request (scheduled decks) |
| 2026-12-07 | Also in scope: quick lookups, app packs (teach a tool or website), visual testing of desktop apps and websites, agents via MCP | Person's requests |
| 2026-12-07 | Rethink the architecture for these use cases; diagram for the person's review before building further | Person's request |
| 2026-12-07 | Windows: signed MSIX on GitHub Releases + winget, no Microsoft Store; Ubuntu: Flathub + .deb; folder build, never one-file | Person dislikes the Store; one file works online and air-gapped; onefile and packers are top false-positive triggers |
| 2026-12-07 | Signing free with SignPath Foundation; Certum Open Source cert (EUR 49/yr) only if a Smart App Control VM test blocks the unsigned numpy/OpenCV DLLs; no EV, no Azure | Person: $10 a month too steep for a hobby project; EV gives no SmartScreen advantage since 2024 |
| 2026-12-07 | Releases: SemVer tags on main (`v0.3.0`, `v0.3.0b1`), version from tag, stable and beta channels, hand-kept CHANGELOG; tag triggers build, SignPath, scans, draft release, person publishes | KISS for a solo project; no release-please or Conventional Commits, which would change the commit style |
| 2026-12-07 | Pre-commit hooks (ruff, file checks, gitleaks), SHA-pinned; CI runs the same set as the real gate | Repo had no hooks; catches problems sooner without a second source of truth |
