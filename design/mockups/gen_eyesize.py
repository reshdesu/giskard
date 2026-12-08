"""EyeSize board (exploration, 2026-12-08): the real icons with the eye radius x1 (now), x1.5, x2.
Built from the files in assets/ with only the eye radius changed; nothing else moves."""
import sys, os, re; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import T, page

A = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets")
L, D = T["themes"]["light"], T["themes"]["dark"]
VARIANTS = [(9.6, "Now: eye radius 9.6"), (14.4, "1.5x: 14.4"), (19.2, "2x: 19.2 (eyes touch and merge)")]
n = 0

def icon(name, r, size):
    global n
    n += 1
    s = open(os.path.join(A, name)).read()
    s = re.sub(r'<\?xml[^>]*>', '', s)
    s = s.replace('r="9.6"', f'r="{r}"')
    for i in set(re.findall(r'id="([^"]+)"', s)):
        s = s.replace(f'id="{i}"', f'id="{i}-e{n}"').replace(f'url(#{i})', f'url(#{i}-e{n})')
    s = re.sub(r'<svg([^>]*?) width="[\d.]+" height="[\d.]+"', rf'<svg\1', s, count=1)
    s = s.replace('<svg', f'<svg width="{size}" height="{size}" aria-hidden="true" style="display:block"', 1)
    return s

def cell(inner, bg, label, fg):
    return (f'<div style="display:flex;flex-direction:column;align-items:center;gap:6px">'
            f'<div style="background:{bg};border-radius:6px;padding:10px;display:flex;align-items:center;justify-content:center;min-width:44px;min-height:44px">{inner}</div>'
            f'<div style="font-size:11px;color:{fg}">{label}</div></div>')

def row(r, title):
    logos = cell(icon("logo-dark.svg", r, 128), D["bg"], "logo 128, dark", L["text-2"]) + \
            cell(icon("logo-light.svg", r, 128), L["surface"], "logo 128, light", L["text-2"])
    apps = "".join(cell(icon(f, r, s), L["surface"], f"app {s}", L["text-2"]) for f, s in
                   (("app-icon.svg", 128), ("app-icon-48.svg", 48), ("app-icon-32.svg", 32), ("app-icon-16.svg", 16)))
    tray = "".join(icon(f"tray/giskard-{st}-24-dark.svg", r, 24) for st in ("idle", "running", "recording", "done", "error", "offline"))
    tray16 = "".join(icon(f"tray/giskard-{st}-16-dark.svg", r, 16) for st in ("idle", "running", "recording", "done", "error", "offline"))
    bar = (f'<div style="display:flex;flex-direction:column;gap:6px"><div style="background:#000;border-radius:4px;padding:6px 10px;display:flex;gap:10px;align-items:center">{tray}</div>'
           f'<div style="background:#000;border-radius:4px;padding:6px 10px;display:flex;gap:10px;align-items:center">{tray16}</div>'
           f'<div style="font-size:11px;color:{L["text-2"]}">tray on the top bar, 24 and 16 px: idle, running, recording, done, needs a look, offline</div></div>')
    return (f'<section data-ui="eyes-{str(r).replace(".", "-")}" style="background:{L["surface"]};border:1px solid {L["border"]};border-radius:8px;padding:16px 20px;display:flex;flex-direction:column;gap:10px">'
            f'<h2 style="font-size:16px;font-weight:600;margin:0;color:{L["text"]}">{title}</h2>'
            f'<div style="display:flex;gap:16px;align-items:flex-end;flex-wrap:wrap">{logos}{apps}{bar}</div></section>')

body = (f'<div class="gk" style="width:1280px;box-sizing:border-box;padding:24px;background:{L["bg"]};display:flex;flex-direction:column;gap:16px">'
        f'<div><h1 style="font-size:22px;font-weight:600;margin:0;color:{L["text"]}">Owl eyes: radius now, 1.5x and 2x (exploration)</h1>'
        f'<p style="margin:6px 0 0;font-size:14px;color:{L["text-2"]};max-width:960px">Same icons, same eye centres (30 units apart); only the eye radius changes. '
        f'At 2x each eye (38.4 wide) is wider than the gap between centres, so the two eyes run into one shape and cut into the face line and the head. The master is unchanged until you pick.</p></div>'
        + "".join(row(r, t) for r, t in VARIANTS) + '</div>')
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rejected", "EyeSize.dc.html"), "w").write(
    page("giskard owl eye size", body, props='{"$preview":{"width":1280,"height":880}}'))
print("ok")
