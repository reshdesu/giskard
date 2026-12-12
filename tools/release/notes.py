"""Print the release notes for a tag from CHANGELOG.md.

Uses the section whose heading starts with the version (``## 0.1.0b1 (2026-12-12)``), or the
``## Unreleased`` section if there is none. Fails if that section is empty, so a release always
says what changed. Usage: ``python tools/release/notes.py v0.1.0b1``
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

TAG = re.compile(r"^v(\d+\.\d+\.\d+(?:(?:a|b|rc)\d+)?)$")


def version(tag: str) -> str:
    m = TAG.match(tag)
    if not m:
        raise ValueError(f"{tag!r} is not a release tag like v0.3.0 or v0.3.0b1")
    return m.group(1)


def sections(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    name = None
    for line in text.splitlines():
        if line.startswith("## "):
            name = line[3:].split()[0] if line[3:].strip() else ""
            out[name] = ""
        elif name is not None:
            out[name] += line + "\n"
    return {k: v.strip() for k, v in out.items()}


def notes(text: str, tag: str) -> str:
    ver = version(tag)
    found = sections(text)
    body = found.get(ver) or found.get("Unreleased", "")
    if not body:
        raise ValueError(f"CHANGELOG.md has no notes for {ver} (and Unreleased is empty)")
    return body + "\n"


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    sys.stdout.write(notes((root / "CHANGELOG.md").read_text(encoding="utf-8"), sys.argv[1]))


if __name__ == "__main__":
    main()
