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

## Needs the person's yes, in this order
1. ⏳ Merge #11 (rename) into main, then retarget #12 to main and merge it, then retarget #13 and merge it.
2. ⏳ Tag and push: `git tag v0.1.0b2 && git push origin v0.1.0b2`. This runs `release.yml`: build,
   tests, ClamAV and Windows scans, SBOM, checksums, provenance, then a **draft** GitHub release.
3. ⏳ Read the draft release, then press Publish.
4. ⏳ PyPI: `release.yml` has no PyPI upload step. Pick one:
   - trusted publishing: add publisher `reshdesu/jander`, workflow `release.yml`, on pypi.org, then add
     a `pypa/gh-action-pypi-publish` step (`id-token: write` is already granted); or
   - a one-off upload by hand: `twine upload dist/jander-0.1.0b2*` from the release assets.
5. Optional: delete the old giskard-named v0.1.0b1 draft release and tag. This can't be undone.

## Also waiting on the person
- The "Follow the system theme" board (Needs your review). Not built.
- Whether high-contrast themes get a stronger outline on the joined button groups.
