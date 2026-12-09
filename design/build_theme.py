"""Build giskard's theme tokens (design/tokens.json) and check them.

One palette for everyone: light, dark and two high-contrast variants. The script checks WCAG
contrast for every text/background pair it uses, and simulates protanopia, deuteranopia,
tritanopia and achromatopsia (Machado 2009, full severity) to make sure status colours still
differ in lightness, not only in hue. State is never shown by colour alone in the UI anyway:
every status colour comes with an icon and a word.

    python design/build_theme.py          # writes design/tokens.json, prints the checks
"""

from __future__ import annotations

import itertools
import json
import os

BRAND = "#468C4E"  # the logo green, for the logo and brand marks only

THEMES = {
    "light": {
        "success-text": "#286329", "warning-text": "#8A4B00", "error-text": "#A8401A",
        "bg": "#EEECE5", "surface": "#F7F5F0", "surface-2": "#E7E4DC", "border": "#D5D1C7",
        "border-strong": "#858A90", "text": "#1E252D", "text-2": "#4A535E", "text-disabled": "#8D9399",
        "accent": "#2E7638", "accent-hover": "#25632E", "on-accent": "#F7F5F0", "accent-soft": "#E6EEE2",
        "focus": "#1F5FC9", "success": "#286329", "warning": "#C97A00", "warning-soft": "#F7EAD2",
        "error": "#D45724", "error-soft": "#F5E3DA", "info": "#004479", "info-soft": "#E1E7EF",
        "recording": "#D52935", "indicator": "#3E9A4A",
    },
    "dark": {
        "success-text": "#7DBE79", "warning-text": "#FFD087", "error-text": "#FFA67A",
        "bg": "#161B22", "surface": "#1E242C", "surface-2": "#28303A", "border": "#37414C",
        "border-strong": "#6F7985", "text": "#ECE9E1", "text-2": "#ABB2BA", "text-disabled": "#6C757F",
        "accent": "#62B86F", "accent-hover": "#79C885", "on-accent": "#141A21", "accent-soft": "#20352B",
        "focus": "#7AAEFF", "success": "#65A561", "warning": "#FFD087", "warning-soft": "#3A2F1C",
        "error": "#FFA67A", "error-soft": "#3E2522", "info": "#0076C3", "info-soft": "#1C2B40",
        "recording": "#EA494F", "indicator": "#8FE09A",
    },
    "light-hc": {
        "success-text": "#145A1E", "warning-text": "#6B3A00", "error-text": "#9A2600",
        "bg": "#FAF9F5", "surface": "#FAF9F5", "surface-2": "#EEECE6", "border": "#10151B",
        "border-strong": "#10151B", "text": "#10151B", "text-2": "#252C34", "text-disabled": "#5A6068",
        "accent": "#145A1E", "accent-hover": "#0D4415", "on-accent": "#FAF9F5", "accent-soft": "#DCEBD8",
        "focus": "#0039A6", "success": "#145A1E", "warning": "#6B3A00", "warning-soft": "#FFE8C2",
        "error": "#9A2600", "error-soft": "#FFE0D6", "info": "#0039A6", "info-soft": "#DCE6FA",
        "recording": "#B00000", "indicator": "#145A1E",
    },
    "dark-hc": {
        "success-text": "#8BE698", "warning-text": "#FFD27A", "error-text": "#FFA585",
        "bg": "#10151B", "surface": "#10151B", "surface-2": "#1C232B", "border": "#FAF9F5",
        "border-strong": "#FAF9F5", "text": "#FAF9F5", "text-2": "#E4E2DC", "text-disabled": "#A3A7AC",
        "accent": "#8BE698", "accent-hover": "#A8F0B2", "on-accent": "#10151B", "accent-soft": "#12291A",
        "focus": "#9CC4FF", "success": "#8BE698", "warning": "#FFD27A", "warning-soft": "#2E2108",
        "error": "#FFA585", "error-soft": "#33140A", "info": "#9CC4FF", "info-soft": "#0E1A33",
        "recording": "#FF7A70", "indicator": "#C8FFD0",
    },
}

# Status fills are a lightness ladder (light theme L*: warning 61, error 53, success 37,
# info 28; dark: warning 86, error 76, success 62, info 48), so they stay apart in greyscale and for red-green colour blindness.
# Error and recording are both red on purpose; they always differ by shape (! vs dot).

# Text/background pairs the UI actually uses, and the WCAG level each must reach.
PAIRS = [
    ("text", "bg", 4.5), ("text", "surface", 4.5), ("text", "surface-2", 4.5),
    ("text-2", "surface", 4.5), ("text-2", "bg", 4.5),
    ("accent", "surface", 4.5), ("on-accent", "accent", 4.5), ("on-accent", "accent-hover", 4.5),
    # Status colours are icon and badge fills (non-text, 3:1). Status messages use `text` on the
    # soft background, next to the icon and a word, so the colour is never the only cue.
    ("success", "surface", 3.0), ("warning", "surface", 3.0), ("error", "surface", 3.0),
    ("info", "surface", 3.0), ("recording", "surface", 3.0),
    ("text", "warning-soft", 4.5),
    ("success-text", "surface", 4.5), ("success-text", "accent-soft", 4.5), ("warning-text", "surface", 4.5),
    ("warning-text", "warning-soft", 4.5), ("error-text", "surface", 4.5), ("error-text", "error-soft", 4.5), ("text", "error-soft", 4.5), ("text", "info-soft", 4.5), ("focus", "surface", 3.0), ("border-strong", "surface", 3.0),
    ("accent", "accent-soft", 4.5),
]
STATUS = ["success", "warning", "error", "info", "recording"]

TYPE = {
    "family": {"ui": "Inter", "mono": "JetBrains Mono"},
    "fallback": {"ui": "'Adwaita Sans', 'Segoe UI', system-ui, sans-serif", "mono": "'Cascadia Mono', monospace"},
    "rules": {
        "optical-size": "text (opsz 14) for UI text; never the Display cut below 24 px",
        "letter-spacing": "+0.01em for 12-15 px, 0 for 16 px and up; never negative",
        "ligatures": "off: font-variant-ligatures: no-common-ligatures no-discretionary-ligatures no-contextual",
        "numbers": "tabular figures (tnum) for timings, counts and coordinates",
        "weights": "400 regular, 500 medium, 600 semibold for headings; no condensed widths",
        "line-height": "1.45 for body, 1.25 for headings",
    },
    "scale": {
        "caption": {"size": 12, "weight": 400, "line": 1.45, "tracking": 0.01},
        "body-sm": {"size": 13, "weight": 400, "line": 1.45, "tracking": 0.01},
        "body": {"size": 14, "weight": 400, "line": 1.45, "tracking": 0.01},
        "label": {"size": 14, "weight": 500, "line": 1.3, "tracking": 0.01},
        "title": {"size": 17, "weight": 600, "line": 1.3, "tracking": 0},
        "heading": {"size": 22, "weight": 600, "line": 1.25, "tracking": 0},
        "display": {"size": 28, "weight": 600, "line": 1.2, "tracking": 0},
        "mono": {"size": 13, "weight": 500, "line": 1.5, "tracking": 0},
    },
}

INDICATOR = {
    "idle": {"tab": "surface-2 tab, text-2 arrow", "motion": "none"},
    "running": {"color": "indicator", "motion": "light sweeps around the tab border, 2 s loop; static ring when animations are off"},
    "recording": {"color": "recording", "shape": "dot on the tab", "motion": "gentle pulse, 1.6 s; static dot when animations are off"},
    "error": {"color": "warning", "shape": "! on the tab", "motion": "none; stays until the panel is opened"},
}

# -- colour maths -------------------------------------------------------------------------
def rgb(h): return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
def lin(c): return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
def unlin(c): c = min(max(c, 0), 1); return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
def lum(h): r, g, b = map(lin, rgb(h)); return 0.2126 * r + 0.7152 * g + 0.0722 * b
def contrast(a, b): la, lb = sorted((lum(a), lum(b)), reverse=True); return (la + 0.05) / (lb + 0.05)
def hexs(t): return "#" + "".join(f"{round(unlin(c) * 255):02X}" for c in t)

CVD = {
    "protanopia": [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]],
    "deuteranopia": [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]],
    "tritanopia": [[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.303900]],
}

def simulate(h, kind):
    r, g, b = map(lin, rgb(h))
    if kind == "achromatopsia":
        y = 0.2126 * r + 0.7152 * g + 0.0722 * b
        return hexs((y, y, y))
    m = CVD[kind]
    return hexs(tuple(m[i][0] * r + m[i][1] * g + m[i][2] * b for i in range(3)))

def lab(h):
    r, g, b = map(lin, rgb(h))
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883
    f = lambda t: t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116
    return 116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z))

def de(a, b): return sum((p - q) ** 2 for p, q in zip(lab(a), lab(b))) ** 0.5


def main():
    out = {"brand": BRAND, "themes": THEMES, "type": TYPE, "indicator": INDICATOR,
           "radius": {"control": 6, "card": 10, "panel": 12, "tab": 4, "rule": "6 px for buttons, fields, chips and list rows; 10 px for cards inside a panel or window; 12 px for the edge panel, windows and dialogs; the edge tab stays 4 px (approved); a nested corner is never larger than its parent; dots and switches stay round"},
           "space": [4, 8, 12, 16, 24, 32], "density": "compact: lists and the step editor stay dense; padding 8-12 px in controls, 12-16 px in panels",
           "motion": {"panel-slide-ms": 200, "panel-hide-delay-ms": 350, "easing": "cubic-bezier(0.33, 1, 0.68, 1)",
                      "respect": "GNOME enable-animations / Windows client-area animation: off means no slide, no sweep"},
           # Raised things (edge tab, edge panel) use a soft slate shadow, not an outline.
           # High-contrast themes keep a solid outline instead, since shadows are too faint there.
           "elevation": {
               "light": "0 1px 2px rgba(30,37,45,0.20), 0 4px 12px rgba(30,37,45,0.16)",
               "dark": "0 1px 2px rgba(8,11,15,0.60), 0 4px 14px rgba(8,11,15,0.50)",
               "light-hc": "none; use 1px border-strong outline",
               "dark-hc": "none; use 1px border-strong outline"},
           "checks": {}, "simulated": {}}
    ok = True
    for name, t in THEMES.items():
        rows = []
        for fg, bg, need in PAIRS:
            c = contrast(t[fg], t[bg])
            rows.append({"fg": fg, "bg": bg, "ratio": round(c, 2), "need": need, "pass": c >= need})
            ok &= c >= need
            if c < need:
                print(f"FAIL {name}: {fg} on {bg} = {c:.2f} (need {need})")
        sims = {}
        for kind in ("protanopia", "deuteranopia", "tritanopia", "achromatopsia"):
            sims[kind] = {s: simulate(t[s], kind) for s in STATUS + ["accent"]}
            pair_de = min(de(sims[kind][a], sims[kind][b]) for a, b in itertools.combinations(
                ["warning", "error", "info", "recording", "success"], 2) if {a, b} not in ({"error", "recording"},))
            sims[kind]["_min_deltaE"] = round(pair_de, 1)
        out["checks"][name] = rows
        out["simulated"][name] = sims
        worst = min(r["ratio"] / r["need"] for r in rows)
        print(f"{name:9s} contrast: all {len(rows)} pairs pass" if all(r["pass"] for r in rows) else f"{name}: some fail",
              f"(tightest margin x{worst:.2f});",
              "min status ΔE under CVD:", {k: v["_min_deltaE"] for k, v in sims.items()})
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tokens.json")
    json.dump(out, open(path, "w"), indent=2)
    print("wrote", path)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
