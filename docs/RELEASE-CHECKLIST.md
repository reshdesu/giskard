# Release checklist: jander 0.1.0b2

Status as of 2026-12-12, 03:30 local time. ✅ means done; ⏳ means it waits for the person's yes.

## Ready
- ✅ The name `jander` is free on PyPI (404). `giskard` is taken.
- ✅ Changelog: a standalone `0.1.0b2` section. `tools/release/notes.py v0.1.0b2` prints it.
  `0.1.0b1` is marked not published.
- ✅ Version decision: 0.1.0b2, so the unpublished giskard-named v0.1.0b1 draft and tag can stay as they are.
- ✅ Local build: `jander-0.1.0b2` wheel and sdist pass `twine check --strict`; the wheel installs into a
  clean venv and `jander --version` prints 0.1.0b2.
- ✅ Tests: 287 pass (`-m "not live"`). Window fidelity, with the design-quality cap, is 94+ on
  every page in all four themes.
- ✅ CI on #11 and #12 is green. #13 had a Windows-only test-helper fix pushed; check its rerun.
- ⚠️ Pixel score: the drag hint (77) and four private-desktop setup cards (70–88) are below 90,
  as they are on main. The boards render text about 4% wider than the app; the cause isn't found yet.

## Steps
1. ✅ PRs #11 to #16 merged (2026-12-12, approved by the person).
2. ✅ `.github/workflows/pypi.yml`: when the draft release is published, uploads its own wheel and sdist
   (checked against SHA256SUMS) to PyPI with trusted publishing. GitHub environment `pypi` created.
3. ⏳ **The person, on pypi.org** (Account → Publishing → Add a pending publisher): project `jander`,
   owner `reshdesu`, repository `jander`, workflow `pypi.yml`, environment `pypi`.
4. ✅ Tag `v0.1.0b2` pushed; `release.yml` builds the draft release.
5. ⏳ The person reads the draft and presses Publish. That runs `pypi.yml`. Do step 3 before this one.
6. ✅ Old giskard-named v0.1.0b1 draft and tag deleted (approved by the person).
