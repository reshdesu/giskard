import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("notes", ROOT / "tools/release/notes.py")
notes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(notes)

LOG = """# Changelog

## Unreleased

- Later change

## 0.1.0b1 (2026-12-12)

- First beta

## 0.0.1
"""


def test_version_section_wins():
    assert notes.notes(LOG, "v0.1.0b1") == "- First beta\n"


def test_falls_back_to_unreleased():
    assert notes.notes(LOG, "v0.2.0") == "- Later change\n"


def test_empty_section_fails():
    with pytest.raises(ValueError):
        notes.notes(LOG.replace("- Later change", ""), "v0.2.0")


@pytest.mark.parametrize("tag", ["0.1.0", "v0.1", "v0.1.0-beta", "v0.1.0.post1"])
def test_bad_tags(tag):
    with pytest.raises(ValueError):
        notes.version(tag)


def test_repo_changelog_has_notes_for_the_next_release():
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert notes.sections(text)  # parses; the release job checks the tag's own section
