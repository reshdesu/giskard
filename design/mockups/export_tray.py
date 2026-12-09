"""Export the tray state icons (Owl states board, corner badge) to assets/tray/ as plain SVGs.
One file per state, size and theme: giskard-<state>-<size>-<dark|light>.svg. "dark" means for a
dark panel (light owl), as GNOME's top bar."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_owlstates as G  # noqa: E402  (also rebuilds the board)

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "tray")
os.makedirs(OUT, exist_ok=True)
n = 0
for theme in ("dark", "light"):
    for size in (16, 24):
        for key, _label, _word in G.STATES:
            html = G.decided(key, theme, size)
            svg = html[html.index("<svg"):html.rindex("</svg>") + 6]
            svg = svg.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
            with open(os.path.join(OUT, f"giskard-{key}-{size}-{theme}.svg"), "w") as f:
                f.write(svg + "\n")
            n += 1
print("wrote", n, "icons to", os.path.normpath(OUT))

# the edge tab's status icon (EdgeTab board, approved 2026-12-09): 12 px, one per giskard theme
TAB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "tab")
os.makedirs(TAB, exist_ok=True)
for theme in ("dark", "light", "dark-hc", "light-hc"):
    for key, _label, _word in G.STATES:
        html = G.decided(key, theme, 12)
        svg = html[html.index("<svg"):html.rindex("</svg>") + 6].replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
        with open(os.path.join(TAB, f"giskard-{key}-{theme}.svg"), "w") as f:
            f.write(svg + "\n")
print("wrote", 4 * len(G.STATES), "tab icons to", os.path.normpath(TAB))
