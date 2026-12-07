import sys; sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
from common import T, page
L, D = T["themes"]["light"], T["themes"]["dark"]
S = T["type"]["scale"]
SAMPLE = {"caption": "Last run 2 min ago · 14 steps", "body-sm": "Waits until the Sign in button is visible, then clicks it.",
          "body": "giskard finds the button on screen, clicks it, and moves on to the next step.",
          "label": "Record new script", "title": "timesheet-sign-in", "heading": "Your stop shortcut", "display": "giskard clicks through apps for you"}

def rows(t):
    out = []
    for name, sp in S.items():
        if name == "mono": continue
        out.append(f'<div style="display:grid;grid-template-columns:120px 1fr;gap:16px;align-items:baseline;padding:8px 0;border-top:1px solid {t["border"]}">'
                   f'<span class="num" style="font-size:12px;color:{t["text-2"]}">{name}<br>{sp["size"]}px · {sp["weight"]} · {sp["tracking"]:+.2f}em</span>'
                   f'<span style="font-size:{sp["size"]}px;font-weight:{sp["weight"]};line-height:{sp["line"]};letter-spacing:{sp["tracking"]}em;color:{t["text"]}">{SAMPLE[name]}</span></div>')
    m = S["mono"]
    out.append(f'<div style="display:grid;grid-template-columns:120px 1fr;gap:16px;align-items:start;padding:8px 0;border-top:1px solid {t["border"]}">'
               f'<span class="num" style="font-size:12px;color:{t["text-2"]}">mono<br>{m["size"]}px · {m["weight"]}</span>'
               f'<pre class="mono" style="margin:0;font-size:{m["size"]}px;line-height:{m["line"]};color:{t["text"]};background:{t["surface-2"]};border-radius:8px;padding:10px 12px">- click: assets/sign-in.png\n  timeout: 10\n- type: "hello"\n- wait_gone: assets/spinner.png  # 0O 1lI</pre></div>')
    return "".join(out)

def col(t, title):
    return (f'<section data-ui="type-{title.lower()}" style="background:{t["surface"]};border:1px solid {t["border"]};border-radius:8px;padding:20px;display:flex;flex-direction:column">'
            f'<h2 style="font-size:17px;font-weight:600;color:{t["text"]};margin-bottom:6px">{title}, actual size</h2>{rows(t)}</section>')

pairs = "in  on  oe  rn  m  cl  d  il1  Il|  0O  ri  fi  fl  tt"
body = f'''<div class="gk" data-ui="type" style="width:100%;box-sizing:border-box;padding:36px;background:{L["bg"]};color:{L["text"]};display:flex;flex-direction:column;gap:20px">
<div style="display:flex;flex-direction:column;gap:6px"><h1 style="font-size:28px;font-weight:600">Type</h1>
<p style="margin:0;font-size:14px;color:{L["text-2"]};max-width:900px"><strong style="color:{L["text"]}">Inter</strong> for the interface, <span class="mono" style="font-size:13px"><strong>JetBrains Mono</strong></span> for scripts and logs. Both are open-source and bundled with the app, so Linux and Windows look the same (Inter is also what GNOME's own font is based on). Letters never touch: Inter's text cut, slightly open spacing (+0.01em at UI sizes, never negative), no ligatures, and tabular numbers for timings.</p></div>
<div data-ui="type-pairs" style="display:grid;grid-template-columns:1fr 1fr;gap:14px">
<div style="background:{L["surface"]};border:1px solid {L["border"]};border-radius:8px;padding:18px"><span style="font-size:12px;font-weight:600;color:{L["accent"]}">✓ What we use</span>
<p style="margin:8px 0 0;font-size:22px;letter-spacing:0.01em">{pairs}</p><p style="margin:6px 0 0;font-size:14px;letter-spacing:0.01em">Sign in · Close popup · Recording · minimum · illicit</p></div>
<div style="background:{L["surface"]};border:1px solid {L["border"]};border-radius:8px;padding:18px"><span style="font-size:12px;font-weight:600;color:{L["error"]}">✕ What we avoid (tight tracking, ligatures)</span>
<p style="margin:8px 0 0;font-size:22px;letter-spacing:-0.04em;font-variant-ligatures:normal;font-feature-settings:'calt' 1,'liga' 1">{pairs}</p><p style="margin:6px 0 0;font-size:14px;letter-spacing:-0.04em">Sign in · Close popup · Recording · minimum · illicit</p></div>
</div>
<div style="display:grid;grid-template-columns:1fr 1fr;gap:14px">{col(L, "Light")}{col(D, "Dark")}</div>
<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:14px;font-size:13px;color:{L["text-2"]}">
<p style="margin:0"><strong style="color:{L["text"]}">Numbers line up:</strong> <span class="num">3.8 ms · 12.4 ms · 256 ms</span> use tabular figures, so timings in lists don't jiggle.</p>
<p style="margin:0"><strong style="color:{L["text"]}">Weights:</strong> 400 for text, 500 for labels and buttons, 600 for titles. No condensed or ultra-light weights.</p>
<p style="margin:0"><strong style="color:{L["text"]}">Line height:</strong> 1.45 for text, 1.25 for headings. Minimum size 12 px.</p>
</div>
</div>'''
open('' + __import__('os').path.dirname(__import__('os').path.abspath(__file__)) + '/Type.dc.html', 'w').write(page("giskard type", body, props='{"$preview":{"width":1280,"height":1100}}'))
print("ok")
