# Overnight report, 2026-12-12

## Done (all on draft PRs, chained: #11 ← #12 ← #13 ← #14 ← #15 ← #16)
- **#13 Delete a script**: trash icon set apart from a joined icon group (Edit as text, Run on a private
  desktop, Run). Asks first and moves the script and its crops to the Trash. Delete key in the list works too.
  Tested once on odin with your OK.
- **Icons**: joined icon groups on every window toolbar (boards approved). Play and hand icons are
  optically centred. `tests/test_icon_centring.py` fails on an off-centre icon.
- **Fidelity**: the score is now capped by design quality (`tools/fidelity/quality.py`, `docs/FIDELITY.md`):
  cut-off text, off-centre icons, mismatched button heights, contrast. Minimum is **94** on every page
  in all four themes.
- **Why the theme looked light**: my test passed `--theme light`, and that option sat on the wrong command
  (`autostart`, default light). It's fixed in #12 and now defaults to dark under `protected`. The app,
  service and settings never force light; odin is set to `prefer-dark`. The protected window also drew
  no background in dark themes, so its heading was unreadable; that's fixed in #13.
- **Protected-apps toggle (#12)**: checked end to end. Turning it off asks first, the choice is remembered,
  doctor warns while it's off, `on` turns it back on, and the window works. CI is green.
- **Release prep**: 0.1.0b2 decided, so the giskard-named v0.1.0b1 draft and tag stay untouched. The
  changelog has standalone 0.1.0b2 notes. The local wheel and sdist pass `twine check --strict`, and a
  clean install reports 0.1.0b2. The steps are in `docs/RELEASE-CHECKLIST.md`.
- **Windows CI fix (#13)**: the fidelity helper wrote to `/tmp`, which doesn't exist on Windows.
- **#14 Typing**: Windows line endings type a single Enter. On Windows, Tab presses the Tab key and
  emoji type correctly (surrogate pairs).
- **#15 Pausing inside long waits**: runs now pause or stop during long waits and recorded delays too,
  not only between steps. Paused time doesn't count against a wait's timeout.
- **#16 Missed-screen check**: `jander doctor` and the service status name any screen that wasn't
  shared in GNOME's dialog. It reads odin's DP-3 and HDMI-1 correctly.

## Needs your yes
1. Merge #11 → #12 → #13 → #14 → #15 → #16, retargeting each to main after the one below it merges.
2. Push the tag `v0.1.0b2`. That runs `release.yml`, which builds a **draft** release. Then press Publish.
3. PyPI: either set up trusted publishing and add a publish step, or do a one-off `twine upload`.
4. Optional: delete the old giskard v0.1.0b1 draft and tag. This can't be undone.
5. Approve the **Follow the system theme** board. I haven't built it; the start was blocked pending
   your approval.
6. Decide whether high-contrast themes get a stronger outline on the joined button groups.
7. OCR default (Tesseract vs RapidOCR): comparing them needs an apt install of Tesseract.

## Open, needs odin's screen or a board
- Replaying a recording with the Linux recorder; live checks of the stop shortcut and the GNOME
  "An app" dialog.
- On-screen notice for a missed screen, with an Ask again button (needs a board).
- Where the protected-apps window opens from: tray or panel (needs a board).
- Pixel score: the drag hint (77) and the setup cards (70–88) are still below 90. Board text renders
  about 4.5% wider than Qt's (398 vs 381 px). Kerning, opsz, letter-spacing and hinting are all ruled
  out; the cause is still open.
