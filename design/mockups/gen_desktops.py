"""Private desktops dashboard boards (approved 2026-12-10; person: use icons wherever possible).

Writes Desktops.dc.html (the grid), DesktopFocus.dc.html (one desktop large, take over) and
DesktopsSetup.dc.html (new desktop, turn on, missing mutter, Windows Sandbox / Home, empty, error).
Each board draws its windows at real size (1 board px = 1 screen px): the upper copy is GNOME 50
(theme tweak, dark by default), the lower copy Windows 11 (themeB, light by default).
Colours are written as $token and become {{a.token}} / {{b.token}} holes.
"""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import T, page
import gen_owlstates as OS

def camel(k): return re.sub(r'-(\w)', lambda m: m.group(1).upper(), k)
TH = {n: {camel(k): v for k, v in t.items()} for n, t in T["themes"].items()}
EL = T["elevation"]
GREEN = "#468C4E"
HERE = os.path.dirname(os.path.abspath(__file__))

_uid = [0]
def owl_state(key, size=16):
    """The approved owl state icon (corner badge family), without its preview slot box."""
    s = OS.decided(key, "tpl", size)
    svg = s[s.index("<svg"):s.rindex("</svg>") + 6]
    _uid[0] += 1
    svg = re.sub(r'(p[cd])-tpl-', lambda m: f'{m.group(1)}{_uid[0]}-', svg)
    svg = svg.replace("<svg ", f'<svg aria-hidden="true" ', 1)
    return svg.replace("{{t.", "$$")   # $$token -> theme hole later

def owl_brand(size, full=False):
    _uid[0] += 1
    s = OS.decided("idle", "tpl", size)
    svg = s[s.index("<svg"):s.rindex("</svg>") + 6]
    svg = re.sub(r'(p[cd])-tpl-', lambda m: f'{m.group(1)}{_uid[0]}-', svg)
    svg = re.sub(r'fill="\{\{t\.text2\}\}" mask', f'fill="{GREEN}" mask', svg)
    return svg.replace("<svg ", '<svg aria-hidden="true" ', 1).replace("{{t.", "$$")

def holes(html, p):
    html = html.replace("}}", "\x00")          # owl icons already carry {{t.x}} as $$x}} → normalise
    html = re.sub(r'\$\$([A-Za-z0-9]+)\x00', r'$\1', html)
    html = html.replace("\x00", "}}")
    return re.sub(r'\$([A-Za-z][A-Za-z0-9]*)', lambda m: "{{%s.%s}}" % (p, m.group(1)), html)

def ico(path, size=16, sw=1.6):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="{sw}" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{path}</svg>')
I_PAUSE = ico('<path d="M5.5 3.5v9M10.5 3.5v9"/>', 16, 2)
I_PLAY = '<svg width="14" height="14" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 1.8v8.4c0 .5.5.8.9.5l6.5-4.2a.6.6 0 0 0 0-1L3.9 1.3c-.4-.3-.9 0-.9.5z" fill="currentColor"/></svg>'
I_STOP = '<span style="width:10px;height:10px;border-radius:2px;background:currentColor;display:block"></span>'
I_OPEN = ico('<path d="M9.5 2.5h4v4"/><path d="M13.5 2.5 9 7"/><path d="M6.5 13.5h-4v-4"/><path d="M2.5 13.5 7 9"/>')
I_CLOSE = ico('<path d="m4 4 8 8M12 4l-8 8"/>', 14, 1.7)
I_PLUS = ico('<path d="M8 3v10M3 8h10"/>', 16, 1.8)
I_BACK = ico('<path d="M10 3.5 5.5 8l4.5 4.5"/>', 16, 1.8)
I_SCRIPTS = ico('<path d="M5 4h8M5 8h8M5 12h8"/><path d="M2.5 4h.1M2.5 8h.1M2.5 12h.1"/>')
I_DESKTOPS = ico('<rect x="1.5" y="2.5" width="5.5" height="4.5" rx="1"/><rect x="9" y="2.5" width="5.5" height="4.5" rx="1"/><rect x="1.5" y="9" width="5.5" height="4.5" rx="1"/><rect x="9" y="9" width="5.5" height="4.5" rx="1"/>')
I_HAND = ico('<path d="M5.5 8V3.8a1 1 0 0 1 2 0V7.5M7.5 7V2.8a1 1 0 0 1 2 0V7.5M9.5 7.2V3.8a1 1 0 0 1 2 0v5.4c0 2.6-1.8 4.6-4.3 4.6-1.6 0-2.6-.7-3.5-2L2.3 9.4a1 1 0 0 1 1.6-1.2L5.5 9.8"/>')
I_COPY = ico('<rect x="5.5" y="5.5" width="8" height="8" rx="1.5"/><path d="M10.5 5.5v-2a1 1 0 0 0-1-1h-6a1 1 0 0 0-1 1v6a1 1 0 0 0 1 1h2"/>', 14)
I_RETRY = ico('<path d="M13 8a5 5 0 1 1-1.5-3.5"/><path d="M13 2.5v3h-3"/>', 14)
I_POWER = ico('<path d="M8 2v5.5"/><path d="M4.6 4.2a5 5 0 1 0 6.8 0"/>')
I_EXT = ico('<path d="M9 3h4v4"/><path d="M13 3 7.5 8.5"/><path d="M11 9.5V13H3V5h3.5"/>')
I_MEM = ico('<rect x="3" y="3" width="10" height="10" rx="1.5"/><path d="M6 1.5v1.5M10 1.5v1.5M6 13v1.5M10 13v1.5M1.5 6h1.5M1.5 10h1.5M13 6h1.5M13 10h1.5"/>', 12)
I_MONITOR = ico('<rect x="1.5" y="2.5" width="13" height="8.5" rx="1"/><path d="M5.5 14h5M8 11v3"/>', 14)

def kbd(keys):
    return "".join(f'<kbd style="font:500 11px/1 \'JetBrains Mono\',monospace;padding:3px 5px;border-radius:4px;background:$surface2;'
                   f'border:1px solid $border;border-bottom-width:2px;color:$text2">{k}</kbd>' for k in keys)

def icon_btn(icon, label, extra=""):
    return (f'<button type="button" aria-label="{label}" style="width:32px;height:32px;flex:none;border:0;border-radius:6px;background:transparent;'
            f'color:$text2;display:flex;align-items:center;justify-content:center;padding:0;{extra}">{icon}</button>')

def btn(label, icon="", kind="plain", extra="", ui=""):
    st = {"primary": "background:$accent;color:$onAccent;", "plain": "background:$surface2;color:$text;",
          "quiet": "background:transparent;color:$accent;", "danger": "background:$surface2;color:$errorText;"}[kind]
    u = f' data-ui="{ui}"' if ui else ""
    return (f'<button type="button"{u} style="height:36px;padding:0 14px;border:0;border-radius:6px;{st}font:inherit;font-size:14px;font-weight:600;'
            f'display:inline-flex;align-items:center;justify-content:center;gap:8px;flex:none;{extra}">{icon}{label}</button>')

# ---------------------------------------------------------------- what runs inside a desktop
# Each app is drawn on a 320 x 180 grid (one 1920 x 1080 desktop at 1/6) and scaled for bigger views.
# App content is the app's own look, so it is not themed. Bare mutter shows no panel or dock.
def app_frame(title, body, w=268, h=150, x=26, y=15):
    return (f'<div style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;border-radius:3px;background:#FFFFFF;overflow:hidden;'
            f'box-shadow:0 1px 4px rgba(0,0,0,.5);font-family:Inter,system-ui,sans-serif;color:#1E252D">'
            f'<div style="height:12px;background:#EBEBEB;border-bottom:.5px solid #D0D0D0;font-size:4.5px;line-height:12px;text-align:center;font-weight:600">{title}</div>'
            f'<div style="position:relative;height:{h - 12}px">{body}</div></div>')

def pointer(x, y):
    return (f'<svg style="position:absolute;left:{x}px;top:{y}px" width="6" height="9" viewBox="0 0 12 18" aria-hidden="true">'
            '<path d="M1 1v14l3.6-3.4 2.6 5.6 2.4-1.1-2.5-5.4H12z" fill="#111" stroke="#fff" stroke-width="1.2" stroke-linejoin="round"/></svg>')

def field(x, y, w, label, val="", focus=False):
    b = "1px solid #2F6FDB" if focus else ".5px solid #B8BEC5"
    return (f'<div style="position:absolute;left:{x}px;top:{y}px;width:{w}px"><div style="font-size:4px;color:#555;margin-bottom:1.5px">{label}</div>'
            f'<div style="height:9px;border:{b};border-radius:1.5px;font-size:4.2px;line-height:9px;padding:0 2px">{val}</div></div>')

def app_login():
    body = ('<div style="position:absolute;left:84px;top:18px;width:100px;height:104px;border-radius:3px;background:#F5F6F8;border:.5px solid #DADDE1"></div>'
            '<div style="position:absolute;left:92px;top:24px;font-size:7px;font-weight:700">Timesheets</div>'
            + field(92, 40, 84, "Email", "resh@example.org") + field(92, 62, 84, "Password", "••••••••") +
            '<div style="position:absolute;left:92px;top:86px;width:84px;height:11px;border-radius:2px;background:#2E6CD1;color:#fff;font-size:4.6px;font-weight:600;line-height:11px;text-align:center">Sign in</div>')
    return app_frame("Timesheets · Sign in", body) + pointer(150, 111)

def app_sheet():
    grid = ('<div style="position:absolute;inset:8px 0 0 0;background-image:linear-gradient(#E1E3E6 .5px,transparent .5px),linear-gradient(90deg,#E1E3E6 .5px,transparent .5px);'
            'background-size:30px 8px"></div><div style="position:absolute;left:0;right:0;top:0;height:8px;background:#F3F4F6;border-bottom:.5px solid #D5D8DC"></div>'
            '<div style="position:absolute;left:60px;top:40px;width:30px;height:8px;outline:1px solid #1F7A3A"></div>')
    dlg = ('<div style="position:absolute;left:70px;top:36px;width:128px;height:62px;background:#fff;border-radius:3px;box-shadow:0 2px 8px rgba(0,0,0,.35)">'
           '<div style="padding:5px 6px;font-size:5px;font-weight:700">Save a copy</div>'
           + field(6, 16, 116, "File name", "weekly-report-w50", True).replace("position:absolute;left:6px;top:16px", "position:absolute;left:6px;top:16px") +
           '<div style="position:absolute;right:6px;bottom:6px;width:30px;height:9px;border-radius:2px;background:#1F7A3A;color:#fff;font-size:4.2px;line-height:9px;text-align:center">Save</div></div>')
    return app_frame("weekly-report.ods", grid + dlg) + pointer(150, 82)

def app_pay():
    body = ('<div style="position:absolute;left:14px;top:10px;font-size:7px;font-weight:700">Upload invoice</div>'
            '<div style="position:absolute;left:14px;top:26px;width:110px;height:58px;border:.7px dashed #9AA3AD;border-radius:3px;font-size:4.5px;color:#555;display:flex;align-items:center;justify-content:center">INV-2041.pdf</div>'
            + field(136, 26, 116, "Amount", "1,240.00") + field(136, 50, 116, "Pay from", "Business account") +
            '<div style="position:absolute;left:136px;top:96px;width:70px;height:12px;border-radius:2px;background:#B3261E;color:#fff;font-size:4.6px;font-weight:600;line-height:12px;text-align:center">Submit payment</div>')
    return app_frame("Invoices", body) + pointer(196, 113)

def app_files():
    icons = "".join(f'<div style="position:absolute;left:{70 + (i % 6) * 32}px;top:{12 + (i // 6) * 34}px;width:22px;height:18px;border-radius:2px;background:#C9D6E8"></div>'
                    f'<div style="position:absolute;left:{66 + (i % 6) * 32}px;top:{32 + (i // 6) * 34}px;width:30px;font-size:3.6px;text-align:center;color:#333">Screenshot {i + 1}</div>' for i in range(12))
    side = '<div style="position:absolute;left:0;top:0;bottom:0;width:56px;background:#F3F4F6;border-right:.5px solid #DDD"></div>'
    return app_frame("Files · Pictures/Screenshots", side + icons)

def app_editor():
    lines = "".join(f'<div style="position:absolute;left:12px;top:{8 + i * 8}px;width:{[180, 220, 140, 200, 90, 210, 160, 120, 190, 60, 170, 200, 110, 150, 80, 140][i]}px;height:3px;border-radius:1px;background:#C7CCD2"></div>' for i in range(16))
    return app_frame("downloads-cleanup.txt", lines)

def app_notes():
    rows = "".join(f'<div style="position:absolute;left:8px;top:{8 + i * 16}px;width:64px;height:12px;border-radius:2px;background:{"#E4EEE4" if i == 0 else "#F1F2F4"}"></div>' for i in range(7))
    text = "".join(f'<div style="position:absolute;left:90px;top:{14 + i * 9}px;width:{[150, 160, 120, 155, 90, 140][i]}px;height:3px;background:#C7CCD2;border-radius:1px"></div>' for i in range(6))
    toast = '<div style="position:absolute;right:8px;bottom:8px;padding:3px 6px;border-radius:3px;background:#2B2F36;color:#fff;font-size:4.4px">Backup saved</div>'
    return app_frame("Notes", rows + text + toast)

APPS = {"login": app_login, "sheet": app_sheet, "pay": app_pay, "files": app_files, "editor": app_editor, "notes": app_notes}

def screen(app, scale, label=None, progress=None, dim=False):
    """A desktop's picture: black bare-mutter background with the app, at 320x180 * scale."""
    w, h = round(320 * scale), round(180 * scale)
    inner = (f'<div style="position:absolute;left:0;top:0;width:320px;height:180px;transform:scale({scale});transform-origin:0 0;'
             f'background:#101317;{"filter:grayscale(1) brightness(.55);" if dim else ""}">{APPS[app]() if app else ""}</div>')
    chip = (f'<span style="position:absolute;left:8px;top:8px;padding:2px 7px;border-radius:6px;background:rgba(16,19,23,.82);color:#F2F2F2;'
            f'font-size:11px;font-weight:600;line-height:16px">{label}</span>') if label else ""
    bar = (f'<div role="progressbar" aria-label="Progress" aria-valuenow="{progress}" aria-valuemin="0" aria-valuemax="100" '
           f'style="position:absolute;left:0;right:0;bottom:0;height:3px;background:rgba(16,19,23,.6)"><div style="width:{progress}%;height:3px;background:$indicator"></div></div>') if progress is not None else ""
    return f'<div style="position:relative;width:{w}px;height:{h}px;overflow:hidden">{inner}{chip}{bar}</div>'

# ---------------------------------------------------------------- tiles
# (desktop, script, state key, word, detail, app, progress, actions)
TILES = [
    ("Desktop 1", "timesheet-sign-in", "running", "Running", "Step 3 of 7 · Click “Sign in”", "login", 43, "run"),
    ("Desktop 2", "export-weekly-report", "running", "Running", "Step 9 of 12 · Type the file name", "sheet", 75, "run"),
    ("Desktop 3", "invoice-upload", "permission", "Needs your OK", "Before “Submit payment”", "pay", 86, "run"),
    ("Desktop 4", "rename-screenshots", "error", "Needs a look", "“Rename” not found", "files", 50, "error"),
    ("Desktop 5", "clean-downloads", "paused", "Paused", "Paused by you at step 2 of 5", "editor", 40, "paused"),
    ("Desktop 6", "backup-notes", "done", "Done", "8 steps in 41 s", "notes", 100, "done"),
]
WORD_C = {"running": "$successText", "error": "$warningText"}

def tile(t, focused=False):
    desk, name, key, word, detail, app, prog, acts = t
    a = {"run": [(I_PAUSE, f"Pause {name}"), (I_STOP, f"Stop {name}")],
         "paused": [(I_PLAY, f"Resume {name}"), (I_STOP, f"Stop {name}")],
         "error": [(I_STOP, f"Stop {name}")],
         "done": [(I_CLOSE, f"Close {desk}")]}[acts]
    buttons = "".join(icon_btn(i, l, "color:$errorText;" if i == I_STOP else "") for i, l in a) + icon_btn(I_OPEN, f"Open {desk}")
    ring = "outline:2px solid $focus;outline-offset:2px;" if focused else ""
    see = (f' · <a href="Failure.dc.html" style="color:$warningText;font-weight:600;text-decoration:none">See why ›</a>') if key == "error" else ""
    wc = WORD_C.get(key, "$text")
    return (f'<li data-ui="desktop-tile" style="list-style:none;display:flex;flex-direction:column;gap:8px;min-width:0">'
            f'<button type="button" aria-label="Open {desk}: {name}, {word}" style="padding:0;border:0;background:#101317;border-radius:10px;overflow:hidden;display:block;{ring}">'
            f'{screen(app, 1.0, desk, prog)}</button>'
            f'<div style="display:flex;flex-direction:column;gap:2px;padding:0 2px">'
            f'<div style="display:flex;align-items:center;gap:8px">'
            f'<span style="flex:none;display:flex">{owl_state(key)}</span>'
            f'<span style="flex:1;min-width:0;font-size:14px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{name}</span>'
            f'<div style="display:flex;gap:2px;margin-right:-6px">{buttons}</div></div>'
            f'<span style="font-size:12px;line-height:1.3;color:$text2;padding-left:24px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis"><b style="font-weight:600;color:{wc}">{word}</b> · {detail}{see}</span></div></li>')

# ---------------------------------------------------------------- window chrome
def nav(sel="desktops", count="6"):
    def item(icon, label, key, n=""):
        on = key == sel
        cur = ' aria-current="page"' if on else ""
        bg = "background:$surface2;font-weight:600;" if on else ""
        num = f'<span class="num" style="font-size:12px;color:$text2">{n}</span>' if n else ""
        return (f'<a href="#"{cur} style="display:flex;align-items:center;gap:10px;height:36px;padding:0 10px;border-radius:6px;color:$text;text-decoration:none;font-size:14px;{bg}">'
                f'<span style="color:$text2;display:flex">{icon}</span><span style="flex:1">{label}</span>{num}</a>')
    return (f'<nav data-ui="window-nav" aria-label="giskard" style="display:flex;flex-direction:column;gap:2px">'
            + item(I_SCRIPTS, "Scripts", "scripts", "") + item(I_DESKTOPS, "Desktops", "desktops", count) + '</nav>')

def stop_footer():
    """Stop everything: stop icon + words on one line, the keys under them joined by "+" (fixed 2026-12-11:
    one cramped row in a 220 px sidebar looked jank)."""
    keys = '<span style="color:$textDisabled;font-size:11px">+</span>'.join(
        f'<kbd style="font:500 11px/1 \'JetBrains Mono\',monospace;height:20px;box-sizing:border-box;padding:0 6px;display:inline-flex;align-items:center;'
        f'border-radius:4px;background:$surface2;border:1px solid $border;color:$text2">{k}</kbd>' for k in ["Ctrl", "Alt", "End"])
    return (f'<div data-ui="window-stop-key" style="display:flex;flex-direction:column;gap:8px;padding:12px 6px 2px;border-top:1px solid $border;'
            f'font-size:12px;color:$text2"><span style="display:flex;align-items:center;gap:8px;white-space:nowrap">'
            f'<span style="color:$text2;display:flex;width:16px;justify-content:center">{I_STOP}</span>Stop everything</span>'
            f'<span style="display:flex;align-items:center;gap:4px;padding-left:24px">{keys}</span></div>')

def window(os_, title, body, sel="desktops", count="6", h=800):
    """Main giskard window, 1280 x h, real size. os_ = gnome | windows."""
    border = "1px solid $windowBorder"
    if os_ == "gnome":
        side = (f'<aside style="width:240px;flex:none;box-sizing:border-box;background:$surface;border-right:1px solid $border;display:flex;flex-direction:column;padding:0 10px 12px">'
                f'<div style="height:48px;display:flex;align-items:center;gap:10px;padding:0 6px">{owl_brand(20)}<span style="font-size:15px;font-weight:600">giskard</span></div>'
                f'{nav(sel, count)}<span style="flex:1"></span>{stop_footer()}</aside>')
        head = (f'<header data-ui="headerbar" style="height:48px;flex:none;display:flex;align-items:center;padding:0 10px;position:relative">'
                f'<span style="position:absolute;left:0;right:0;text-align:center;font-size:15px;font-weight:600;pointer-events:none">{title}</span><span style="flex:1"></span>'
                f'<button type="button" aria-label="Close window" style="position:relative;width:24px;height:24px;border:0;border-radius:50%;background:$surface2;color:$text;display:flex;align-items:center;justify-content:center;padding:0">{ico("<path d=\'m5 5 6 6M11 5l-6 6\'/>", 12, 1.8)}</button></header>')
        main = f'<main style="flex:1;min-width:0;display:flex;flex-direction:column;background:$bg">{head}<div style="flex:1;min-height:0;display:flex;flex-direction:column">{body}</div></main>'
        inner = side + main
        return (f'<div data-ui="giskard-window" class="gk" style="width:1280px;height:{h}px;box-sizing:border-box;border-radius:12px;overflow:hidden;border:{border};'
                f'box-shadow:$shadow;background:$bg;color:$text;display:flex">{inner}</div>')
    # Windows 11: title bar across the top, caption buttons right, navigation pane left, page title in the content
    cap = "".join(f'<button type="button" aria-label="{l}" style="width:46px;height:32px;border:0;background:transparent;color:$text;display:flex;align-items:center;justify-content:center;padding:0">{g}</button>'
                  for l, g in [("Minimize", ico('<path d="M4 8h8"/>', 12, 1)), ("Maximize", ico('<rect x="4" y="4" width="8" height="8" rx="1"/>', 12, 1)), ("Close", ico('<path d="m4 4 8 8M12 4l-8 8"/>', 12, 1))])
    bar = (f'<div data-ui="titlebar" style="height:32px;flex:none;display:flex;align-items:center;gap:10px;padding-left:12px;background:$surface">'
           f'{owl_brand(16)}<span style="font-size:12px;flex:1">giskard</span>{cap}</div>')
    side = (f'<aside style="width:240px;flex:none;box-sizing:border-box;background:$surface;display:flex;flex-direction:column;padding:8px 10px 12px">'
            f'{nav(sel, count)}<span style="flex:1"></span>{stop_footer()}</aside>')
    main = (f'<main style="flex:1;min-width:0;display:flex;flex-direction:column;background:$bg;border-top-left-radius:8px;border-top:1px solid $border;border-left:1px solid $border">'
            f'<h1 style="font-size:20px;font-weight:600;padding:20px 32px 0">{title}</h1><div style="flex:1;min-height:0;display:flex;flex-direction:column">{body}</div></main>')
    return (f'<div data-ui="giskard-window" class="gk" style="width:1280px;height:{h}px;box-sizing:border-box;border-radius:8px;overflow:hidden;border:{border};'
            f'box-shadow:$shadow;background:$surface;color:$text;display:flex;flex-direction:column">{bar}<div style="flex:1;display:flex;min-height:0">{side}{main}</div></div>')

# ---------------------------------------------------------------- page bodies
def grid_body(os_):
    top = "16px" if os_ == "gnome" else "8px"
    head = (f'<div style="display:flex;align-items:center;gap:12px;padding:{top} 32px 20px">'
            f'<div style="flex:1;display:flex;flex-direction:column;line-height:1.35"><span data-ui="desktops-summary" style="font-size:14px;font-weight:600;display:flex;align-items:center;gap:6px">'
            f'{owl_state("running")}3 running<span style="width:8px"></span>{owl_state("permission")}1 needs your OK<span style="width:8px"></span>{owl_state("error")}1 needs a look</span>'
            f'<span class="num" style="font-size:12px;color:$text2;display:flex;align-items:center;gap:6px;margin-top:2px">{I_DESKTOPS.replace('width="16" height="16"','width="12" height="12"')}6 private desktops<span style="width:6px"></span>{I_MEM}about 1.6 GB</span></div>'
            + btn("New desktop", I_PLUS, "primary", ui="new-desktop") + '</div>')
    tiles = "".join(tile(t, focused=(i == 0)) for i, t in enumerate(TILES))
    grid = f'<ul data-ui="desktop-grid" aria-label="Private desktops" style="margin:0;padding:0 32px;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));column-gap:24px;row-gap:24px">{tiles}</ul>'
    return head + grid

def focus_body(os_, takeover=False):
    top = "10px" if os_ == "gnome" else "6px"
    if takeover:
        state = (f'<span style="flex:none">{owl_state("paused")}</span><div style="flex:1;display:flex;flex-direction:column;line-height:1.3">'
                 f'<span style="font-size:14px;font-weight:600">timesheet-sign-in</span><span style="font-size:12px;color:$text2"><b style="font-weight:600;color:$text">Paused</b> · you\'re in control of this desktop</span></div>')
        acts = btn("Give back to giskard", I_PLAY, "primary", ui="give-back")
    else:
        state = (f'<span style="flex:none">{owl_state("running")}</span><div style="flex:1;display:flex;flex-direction:column;line-height:1.3">'
                 f'<span style="font-size:14px;font-weight:600">timesheet-sign-in</span><span class="num" style="font-size:12px;color:$text2"><b style="font-weight:600;color:$successText">Running</b> · Step 3 of 7 · Click “Sign in”</span></div>')
        acts = btn("Pause", I_PAUSE) + btn("Stop", I_STOP, "danger", ui="stop") + btn("Take over", I_HAND, "plain", ui="take-over")
    bar = (f'<div data-ui="focus-bar" style="display:flex;align-items:center;gap:10px;padding:{top} 24px 12px 16px">'
           + icon_btn(I_BACK, "Back to all desktops") + state + f'<div style="display:flex;gap:8px">{acts}</div></div>')
    frame = "outline:3px solid $focus;outline-offset:0;" if takeover else ""
    view = (f'<div style="flex:none;display:flex;flex-direction:column;align-items:center;padding:0 24px">'
            f'<div data-ui="live-view" role="img" aria-label="Desktop 1, live" style="width:960px;height:540px;border-radius:10px;overflow:hidden;background:#101317;{frame}">{screen("login", 3.0)}</div></div>')
    if takeover:
        note = (f'<div data-ui="takeover-hint" style="display:flex;align-items:center;gap:8px;justify-content:center;padding:12px 24px 0;font-size:12px;color:$text2">'
                f'<span>Your mouse and keys go to Desktop 1 while the pointer is over it. Press</span>{kbd(["Ctrl", "Alt"])}<span>to let go of them.</span></div>')
    else:
        note = (f'<div style="display:flex;align-items:center;gap:8px;justify-content:center;padding:12px 24px 0;font-size:12px;color:$text2">'
                f'<span class="num">Desktop 1 · 1920 × 1080 · live at full rate while open; the other desktops stay as small previews</span></div>')
    prog = ('<div role="progressbar" aria-label="Progress" aria-valuenow="3" aria-valuemin="0" aria-valuemax="7" style="margin:0 24px 12px 64px;height:4px;border-radius:2px;background:$surface2">'
            '<div style="width:43%;height:4px;border-radius:2px;background:$accent"></div></div>') if not takeover else ""
    return bar + prog + view + note

# ---------------------------------------------------------------- setup and state panes (content area only, real size)
def pane(label, note, inner, w=596, h=None):
    hh = f"height:{h}px;" if h else ""
    return (f'<figure style="margin:0;display:flex;flex-direction:column;gap:8px;width:{w}px">'
            f'<figcaption style="display:flex;flex-direction:column;gap:2px;color:$text2"><span style="font-size:14px;font-weight:600;color:$text">{label}</span>'
            f'<span style="font-size:12px;line-height:1.4">{note}</span></figcaption>'
            f'<div class="gk" style="box-sizing:border-box;width:{w}px;{hh}background:$bg;color:$text;border-radius:10px;border:1px solid $border;padding:28px;display:flex;flex-direction:column">{inner}</div></figure>')

def centred(owl_svg, title, text, actions, extra=""):
    return (f'<div data-ui="empty-state" style="display:flex;flex-direction:column;align-items:center;text-align:center;gap:8px;margin:auto 0">'
            f'{owl_svg}<span style="font-size:16px;font-weight:600;margin-top:6px">{title}</span>'
            f'<span style="font-size:13px;color:$text2;max-width:380px">{text}</span>{extra}'
            f'<div style="display:flex;gap:8px;margin-top:10px">{actions}</div></div>')

def code_line(cmd):
    return (f'<div data-ui="install-command" style="display:flex;align-items:center;gap:8px;margin-top:8px;padding:4px 4px 4px 12px;border-radius:6px;background:$surface2;width:320px;box-sizing:border-box">'
            f'<code class="mono" style="flex:1;text-align:left;font-size:13px">{cmd}</code>'
            + icon_btn(I_COPY, "Copy command") + '</div>')

def p_off():
    return centred(owl_brand(48, True), "Let giskard work out of sight",
                   "A private desktop is an invisible screen with its own mouse and keyboard. giskard runs a script there while you keep working on yours.",
                   btn("Turn on private desktops", I_POWER, "primary", ui="turn-on"),
                   '<span class="num" style="font-size:12px;color:$text2">Each open desktop uses about 265 MB of memory. Works offline.</span>')

def p_mutter():
    return centred(owl_state("idle", 48), "Private desktops need mutter",
                   "giskard starts each desktop with GNOME's mutter, which isn't installed. Install it in a terminal, then check again. giskard never installs it for you.",
                   btn("Check again", I_RETRY, "plain", ui="check-again"), code_line("sudo apt install mutter"))

def p_empty():
    return centred(owl_brand(48, True), "No desktops open",
                   "Run a script on a new desktop and watch it here. Close a desktop to free its memory.",
                   btn("New desktop", I_PLUS, "primary"))

def p_sandbox():
    return centred(owl_state("idle", 48), "Turn on Windows Sandbox",
                   "On Windows, each private desktop is a Windows Sandbox. Tick Windows Sandbox in Windows Features, restart, then check again.",
                   btn("Open Windows Features", I_EXT, "primary") + btn("Check again", I_RETRY, "plain"))

def p_home():
    return centred(owl_state("idle", 48), "Private desktops need Windows Pro",
                   "Windows Home has no Sandbox. Give giskard a monitor of its own instead: it works there while you use the others.",
                   btn("Choose giskard's monitor", I_MONITOR, "plain", ui="choose-monitor"))

def p_error():
    t = ("Desktop 7", "timesheet-sign-in")
    return (f'<div style="display:flex;gap:20px;align-items:flex-start">'
            f'<div style="width:240px;flex:none;display:flex;flex-direction:column;gap:8px">'
            f'<div style="width:240px;height:135px;border-radius:10px;background:$surface2;display:flex;align-items:center;justify-content:center;color:$text2;font-size:12px">No picture</div>'
            f'<div style="display:flex;gap:8px;align-items:flex-start"><span style="margin-top:3px">{owl_state("error")}</span><div style="flex:1;display:flex;flex-direction:column;line-height:1.3">'
            f'<span style="font-size:14px;font-weight:600">{t[1]}</span><span style="font-size:12px;color:$text2"><b style="color:$warningText;font-weight:600">Needs a look</b> · {t[0]} didn\'t start</span></div></div></div>'
            f'<div data-ui="desktop-error" style="flex:1;display:flex;flex-direction:column;gap:10px;font-size:13px">'
            f'<span style="font-size:15px;font-weight:600">{t[0]} didn\'t start</span>'
            f'<span style="color:$text2">mutter quit after 0.4 s (exit code 1). Nothing ran, and your own screen wasn\'t touched.</span>'
            f'<div style="display:flex;gap:8px;flex-wrap:wrap">{btn("Try again", I_RETRY, "plain")}{btn("Copy details", I_COPY, "quiet")}</div></div></div>')

def p_new():
    sel = (f'<select style="width:100%;height:36px;border-radius:6px;border:1px solid $borderStrong;background:$surface;color:$text;font:inherit;font-size:14px;padding:0 10px">'
           '<option>{o}</option></select>')
    def fld(lab, opt, hint=""):
        h = f'<span style="font-size:12px;font-weight:400;color:$text2">{hint}</span>' if hint else ""
        return f'<label style="display:flex;flex-direction:column;gap:6px;font-size:13px;font-weight:600">{lab}{sel.format(o=opt)}{h}</label>'
    dlg = (f'<div role="dialog" aria-label="New desktop" data-ui="new-desktop-dialog" style="width:400px;box-sizing:border-box;border-radius:12px;background:$surface;box-shadow:$shadow;border:1px solid $windowBorder;padding:20px;display:flex;flex-direction:column;gap:16px;margin:auto">'
           f'<span style="font-size:16px;font-weight:600">New desktop</span>'
           + fld("Script", "timesheet-sign-in") + fld("Screen size", "1920 × 1080", "The size the script was recorded at.")
           + f'<span class="num" style="font-size:12px;color:$text2">Uses about 265 MB while open. The desktop stays after the script ends, so you can see how it went.</span>'
           f'<div style="display:flex;justify-content:flex-end;gap:8px">{btn("Cancel")}{btn("Start", I_PLAY, "primary")}</div></div>')
    return dlg

def p_panel():
    """Chosen 2026-12-10: one row in the edge panel, under the run card, only while desktops are open."""
    row = (f'<a href="Desktops.dc.html" data-ui="panel-desktops-row" style="display:flex;align-items:center;gap:10px;height:48px;padding:0 10px;border-radius:8px;background:$surface2;color:$text;text-decoration:none">'
           f'<span style="color:$text2;display:flex">{I_DESKTOPS}</span><div style="flex:1;display:flex;flex-direction:column;line-height:1.3">'
           f'<span style="font-size:14px;font-weight:500">Desktops</span><span style="font-size:12px;color:$text2">3 running · 1 needs your OK</span></div>'
           f'<span style="display:flex">{owl_state("permission")}</span></a>')
    return (f'<div style="width:296px;margin:auto;display:flex;flex-direction:column;gap:10px">{row}'
            f'<span style="font-size:12px;color:$text2">The edge tab already shows the most urgent owl state (Needs your OK here). Opening the row opens this page.</span></div>')

# ---------------------------------------------------------------- boards
def theme_js():
    out = {}
    for n, t in TH.items():
        t = dict(t)
        hc = n.endswith("-hc")
        t["shadow"] = "none" if hc else EL[n]
        t["windowBorder"] = t["borderStrong"] if hc else t["border"]
        out[n] = t
    return json.dumps(out)

LOGIC = f"""renderVals() {{
const TH = {theme_js()};
const A = this.props.theme ?? 'dark', B = this.props.themeB ?? 'light';
return {{ a: TH[A], b: TH[B], theme: A, themeB: B }};
}}"""
OPTS = list(TH.keys())

def props(w, h):
    return json.dumps({"theme": {"editor": "enum", "options": OPTS, "default": "dark"},
                       "themeB": {"editor": "enum", "options": OPTS, "default": "light"},
                       "$preview": {"width": w, "height": h}}, ensure_ascii=False)

CSS = """.gk button{cursor:default}.gk h1{margin:0}"""
BOARD_BG, INK, INK2 = "#F7F5F0", "#1E252D", "#4A535E"

def rules(items):
    li = "".join(f'<li style="display:flex;flex-direction:column;gap:2px"><span style="font-size:14px;font-weight:600">{h}</span><span style="font-size:13px;color:{INK2}">{b}</span></li>' for h, b in items)
    return f'<ul style="list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px 32px">{li}</ul>'

def board(title, kicker, lede, rule_items, sections, w=1360):
    secs = "".join(f'<section data-theme="{{{{{th}}}}}" style="display:flex;flex-direction:column;gap:10px">'
                   f'<h2 style="font-size:13px;font-weight:600;color:{INK2}">{lab} · theme: {{{{{th}}}}}</h2>{holes(html, p)}</section>'
                   for lab, th, p, html in sections)
    return (f'<div class="gk" style="width:{w}px;box-sizing:border-box;padding:40px;background:{BOARD_BG};color:{INK};display:flex;flex-direction:column;gap:28px">'
            f'<header style="display:flex;flex-direction:column;gap:6px;max-width:1000px"><span style="font-size:12px;font-weight:600;color:#286329">{kicker}</span>'
            f'<h1 style="font-size:30px;font-weight:600;margin:0">{title}</h1><p style="margin:0;font-size:15px;color:{INK2}">{lede}</p></header>'
            f'{rules(rule_items)}{secs}</div>')

KICK = "Approved 2026-12-10 · use icons wherever possible · real size: 1 board px = 1 screen px"

GRID_RULES = [
    ("Lives in the giskard window", "A Desktops page beside Scripts. The panel's open-window button and a Desktops row in the panel lead here."),
    ("One run, one desktop", "New desktop starts a script on its own invisible screen. The desktop stays after the run until you close it."),
    ("Cheap previews", "Thumbnails at 2 frames a second, about 480 × 270, and none while the window is hidden. Only an open desktop runs at full rate."),
    ("State is never colour alone", "Each tile has the approved owl badge, a bold word and the step it's on."),
    ("Quick controls on every tile", "Pause or Resume, Stop, Open. Always visible, not on hover, so touch and keyboard reach them."),
    ("Keyboard complete", "Tab to the grid, arrows move between tiles, Enter opens, Space pauses or resumes, Delete stops. Ctrl+Alt+End stops everything."),
]
FOCUS_RULES = [
    ("Watch it live", "Click a tile to see that desktop large, at full rate. Back, or Esc, returns to the grid."),
    ("Take over", "Pauses the script and sends your mouse and keys to that desktop while the pointer is over it. A blue frame shows that you're in control."),
    ("Let go the familiar way", "Ctrl+Alt releases your mouse and keys, as in virtual machine viewers. Give back to giskard resumes from the same step."),
    ("Windows", "The same page. Each desktop is a Windows Sandbox; a small giskard helper inside sends frames and takes input over a local channel, all offline."),
    ("Never silent", "Only apps giskard starts open in a private desktop, so no screen-share prompt is involved. Your own screen still needs your yes."),
    ("Nothing extra", "No zoom, no recording of the view, no chat. Pause, Stop and Take over are the only actions."),
]
SETUP_RULES = [
    ("Opt-in", "Off until you turn it on. Every other giskard feature works without it."),
    ("You install, giskard checks", "If mutter is missing, giskard shows the one command and a Check again button. It never runs apt. The Flathub build leaves the feature out."),
    ("Windows Pro and Home", "Pro: turn on Windows Sandbox once. Home: no Sandbox, so giskard offers its own monitor instead."),
    ("Failures teach", "A desktop that doesn't start says why, says nothing ran, and offers Try again and Copy details."),
    ("Small dialog", "New desktop asks only for the script and the screen size, with the memory cost up front."),
    ("Panel row", "One Desktops row in the edge panel, only while desktops are open, with the most urgent owl state."),
]

def build_grid():
    s = [("GNOME 50", "theme", "a", window("gnome", "Desktops", grid_body("gnome"))),
         ("Windows 11", "themeB", "b", window("windows", "Desktops", grid_body("windows")))]
    return page("Private desktops: dashboard", board("Private desktops: dashboard", KICK,
                "Watch and control every private desktop at a glance. Each tile is a live preview with the script, its step, its owl state and quick controls.",
                GRID_RULES, s), CSS, props(1360, 2080), LOGIC)

def build_focus():
    s = [("GNOME 50 · watching", "theme", "a", window("gnome", "Desktop 1", focus_body("gnome"))),
         ("Windows 11 · taking over", "themeB", "b", window("windows", "Desktop 1", focus_body("windows", True)))]
    return page("Private desktops: one desktop open", board("Private desktops: one desktop open", KICK,
                "A desktop opened from the grid: the live view at full rate with Pause, Stop and Take over.",
                FOCUS_RULES, s), CSS, props(1360, 2080), LOGIC)

def setup_section(os_):
    if os_ == "gnome":
        panes = [pane("Turned off", "First visit to Desktops, mutter installed.", p_off(), h=400),
                 pane("mutter missing", "Shown instead of Turn on. Copy, install, Check again.", p_mutter(), h=400),
                 pane("No desktops open", "On, nothing running.", p_empty(), h=400),
                 pane("New desktop", "Opened by New desktop; Enter starts, Esc cancels.", p_new(), h=400),
                 pane("A desktop didn't start", "The tile and the reason, shown when the tile is opened.", p_error(), h=400),
                 pane("Panel row", "Edge panel, under the run card, only while desktops are open.", p_panel(), h=400)]
    else:
        panes = [pane("Windows Sandbox off", "Windows Pro, Enterprise or Education.", p_sandbox(), h=400),
                 pane("Windows Home", "No Sandbox. Shown once; the page then lists giskard's monitor.", p_home(), h=400),
                 pane("New desktop", "Same dialog; the desktop is a Windows Sandbox.", p_new(), h=400)]
    return f'<div style="display:grid;grid-template-columns:repeat(2,596px);gap:28px 40px;padding:24px;border-radius:12px;background:$surface">{"".join(panes)}</div>'

def build_setup():
    s = [("GNOME 50", "theme", "a", setup_section("gnome")), ("Windows 11", "themeB", "b", setup_section("windows"))]
    return page("Private desktops: setup and states", board("Private desktops: setup and states", KICK,
                "Turning the feature on, what happens when something is missing, the empty page, a failed start, the New desktop dialog, and how the panel leads here.",
                SETUP_RULES, s, w=1360), CSS, props(1360, 2900), LOGIC)

if __name__ == "__main__":
    for name, fn in [("Desktops", build_grid), ("DesktopFocus", build_focus), ("DesktopsSetup", build_setup)]:
        out = os.path.join(HERE, f"{name}.dc.html")
        open(out, "w").write(fn())
        print("wrote", out, os.path.getsize(out))
