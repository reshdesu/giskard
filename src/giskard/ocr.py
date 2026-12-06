"""Text on screen through Tesseract (optional: pip install giskard[ocr] + tesseract-ocr)."""

from __future__ import annotations

from dataclasses import dataclass

import cv2

from .frame import Frame
from .geometry import Rect


@dataclass(frozen=True)
class Word:
    text: str
    rect: Rect          # desktop coords
    confidence: float


def _tess():
    try:
        import pytesseract
    except ImportError as e:  # pragma: no cover
        raise RuntimeError("OCR needs pytesseract: pip install 'giskard[ocr]'") from e
    try:
        pytesseract.get_tesseract_version()
    except Exception as e:  # pragma: no cover
        raise RuntimeError("OCR needs the tesseract program (Ubuntu: sudo apt install tesseract-ocr)") from e
    return pytesseract


def _prep(frame: Frame, upscale: float):
    img = frame.gray
    if upscale != 1:
        img = cv2.resize(img, None, fx=upscale, fy=upscale, interpolation=cv2.INTER_CUBIC)
    return img


def read_text(frame: Frame, lang: str = "eng", upscale: float = 2.0) -> str:
    return _tess().image_to_string(_prep(frame, upscale), lang=lang).strip()


def words(frame: Frame, lang: str = "eng", upscale: float = 2.0, min_conf: float = 50) -> list[Word]:
    t = _tess()
    d = t.image_to_data(_prep(frame, upscale), lang=lang, output_type=t.Output.DICT)
    out = []
    for i, txt in enumerate(d["text"]):
        conf = float(d["conf"][i])
        if txt.strip() and conf >= min_conf:
            px, py = d["left"][i] / upscale, d["top"][i] / upscale
            pw, ph = d["width"][i] / upscale, d["height"][i] / upscale
            out.append(Word(txt.strip(), frame.rect_to_desktop(px, py, pw, ph), conf))
    return out


def find_text(frame: Frame, text: str, region: Rect | None = None, lang: str = "eng",
              case: bool = False) -> list[Word]:
    """Boxes where ``text`` appears. Multi-word text matches consecutive words on one line."""
    view = frame.crop(region) if region else frame
    ws = words(view, lang)
    want = text.split()
    norm = (lambda s: s) if case else (lambda s: s.lower())
    hits = []
    for i in range(len(ws) - len(want) + 1):
        group = ws[i:i + len(want)]
        if all(norm(w.text).strip(".,:;!?") == norm(t) for w, t in zip(group, want)):
            r = group[0].rect
            for w in group[1:]:
                r = r.union(w.rect)
            hits.append(Word(" ".join(w.text for w in group), r, min(w.confidence for w in group)))
    return hits
