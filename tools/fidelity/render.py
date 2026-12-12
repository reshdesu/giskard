"""Template a .dc.html board for one theme (render_preview) and point its fonts at the bundled files."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FONTS = ROOT / "src/giskard/ui/fonts"
FACE = (f"<style>@font-face{{font-family:Inter;src:url('file://{FONTS}/InterVariable.ttf');font-weight:100 900}}"
        f"@font-face{{font-family:'JetBrains Mono';src:url('file://{FONTS}/JetBrainsMono-Variable.ttf');font-weight:100 900}}</style>")


def render(board: Path, theme: str, out: Path, **props) -> Path:
    subprocess.run([sys.executable, str(ROOT / "design/mockups/render_preview.py"), str(board), str(out),
                    json.dumps({"theme": theme, "themeB": theme, **props})], check=True)
    h = out.read_text(encoding="utf-8")
    import re
    h = re.sub(r'<link href="https://fonts.googleapis.com[^>]*>', FACE, h)
    out.write_text(h, encoding="utf-8")
    return out


def dump(board: Path, theme: str, workdir: Path, root: str = "giskard-window") -> list[dict]:
    workdir.mkdir(parents=True, exist_ok=True)
    html = render(board, theme, workdir / "board.html")
    subprocess.run(["node", str(Path(__file__).with_name("board_dump.cjs")), str(html), str(workdir), root], check=True)
    return json.loads((workdir / "frames.json").read_text())


def elements(board: Path, theme: str, workdir: Path, names: list[str], **props) -> dict[str, list[dict]]:
    """Screenshots of every element with these data-ui names (and what's behind each), by name."""
    workdir.mkdir(parents=True, exist_ok=True)
    html = render(board, theme, workdir / "board.html", **props)
    out = {}
    for n in names:
        subprocess.run(["node", str(Path(__file__).with_name("elem_dump.cjs")), str(html), str(workdir), n], check=True)
        out[n] = json.loads((workdir / f"{n}.json").read_text())
    return out
