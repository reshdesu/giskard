"""Where giskard's data files are: inside the package when installed from a wheel, else the repo."""

from pathlib import Path

_PACKED = Path(__file__).resolve().parent / "_data"   # filled by the wheel build (pyproject)
_REPO = Path(__file__).resolve().parents[2]

ASSETS = _PACKED / "assets" if (_PACKED / "assets").is_dir() else _REPO / "assets"
TOKENS = _PACKED / "tokens.json" if (_PACKED / "tokens.json").is_file() else _REPO / "design" / "tokens.json"
