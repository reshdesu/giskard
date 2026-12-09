"""Tray menu board (for review 2026-12-08): the owl's menu, the one way to quit giskard."""
import sys, os, re; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import T, page
TRAY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "assets", "tray")
L = {k.replace("-", "_"): v for k, v in T["themes"]["light"].items()}
n = [0]


def icon(state, panel):
    n[0] += 1
    svg = re.sub(r"<\?xml.*?\?>", "", open(os.path.join(TRAY, f"giskard-{state}-16-{panel}.svg")).read().strip())
    for i in re.findall(r'id="([^"]+)"', svg):
        svg = svg.replace(f'id="{i}"', f'id="m{n[0]}-{i}"').replace(f"url(#{i})", f"url(#m{n[0]}-{i})")
    return svg.replace("<svg ", '<svg aria-hidden="true" ', 1)


# (data-ui, label, shortcut, shown when)
ITEMS = [("tray-menu-open", "Open panel", "", "always"),
         ("tray-menu-stop", "Stop everything", "Ctrl+Alt+End", "only while something runs"),
         ("tray-menu-quit", "Quit giskard", "", "always")]


def menu(os_, dark, running):
    bg, fg, fg2, hi, line, rad = (("#2A2A2A", "#FFFFFF", "#C0C0C0", "#3D3D3D", "#3A3A3A", 14) if os_ == "gnome" else
                                  ("#2B2B2B", "#FFFFFF", "#A0A0A0", "#3A3A3A", "#3F3F3F", 8) if dark else
                                  ("#F9F9F9", "#1B1B1B", "#616161", "#EAEAEA", "#E0E0E0", 8))
    word = "Running timesheet-sign-in" if running else "Ready"
    rows = [f'<span style="padding:8px 12px;font-size:12px;color:{fg2}">{"● " if running else ""}{word}</span>']
    for ui, lab, key, when in ITEMS:
        if ui == "tray-menu-stop" and not running:
            continue
        if ui == "tray-menu-quit":
            rows.append(f'<span style="height:1px;background:{line};margin:4px 8px"></span>')
        k = f'<span class="mono" style="font-size:12px;color:{fg2}">{key}</span>' if key else ""
        rows.append(f'<button data-ui="{ui}" type="button" role="menuitem" style="display:flex;justify-content:space-between;'
                    f'padding:9px 12px;border-radius:{rad - 6}px;border:none;background:{hi if ui == "tray-menu-open" else "transparent"};'
                    f'color:{fg};font-size:14px;text-align:left">{lab}{k}</button>')
    return (f'<div data-ui="tray-menu" role="menu" style="width:260px;padding:6px;border-radius:{rad}px;background:{bg};'
            f'box-shadow:0 10px 30px rgba(0,0,0,.35);display:flex;flex-direction:column;gap:2px">{"".join(rows)}</div>')


def gnome(running):
    st = "running" if running else "idle"
    return (f'<div style="display:flex;flex-direction:column;align-items:flex-end;gap:6px;width:340px">'
            f'<div style="display:flex;align-items:center;gap:10px;height:32px;padding:0 12px;background:#000;border-radius:8px;width:100%;box-sizing:border-box;justify-content:flex-end">'
            f'<span style="display:flex;padding:4px 6px;border-radius:12px;background:#333">{icon(st, "dark")}</span>'
            f'<span style="color:#fff;font-size:13px">⏻</span></div>{menu("gnome", True, running)}</div>')


def windows(dark, running):
    st = "running" if running else "idle"
    tb, ink = ("#1F1F1F", "#FFFFFF") if dark else ("#EEF1F5", "#1B2333")
    return (f'<div style="display:flex;flex-direction:column;align-items:flex-end;gap:6px;width:340px">{menu("win", dark, running)}'
            f'<div style="display:flex;align-items:center;gap:12px;height:40px;padding:0 14px;background:{tb};border-radius:6px;width:100%;box-sizing:border-box;justify-content:flex-end">'
            f'{icon(st, "dark" if dark else "light")}<span style="font-size:12px;color:{ink}">20:31</span></div></div>')


def cap(t):
    return f'<p style="margin:0;font-size:13px;font-weight:600;color:{L["text_2"]}">{t}</p>'


def col(title, a, b):
    return f'<div style="display:flex;flex-direction:column;gap:12px">{cap(title)}{a}{b}</div>'


body = f'''<div class="gk" data-theme="light" style="width:1280px;box-sizing:border-box;padding:24px;background:{L["bg"]};color:{L["text"]};display:flex;flex-direction:column;gap:22px">
<div><h1 style="font-size:22px;font-weight:600">Tray menu: click (or right-click) the owl. The one way to quit giskard (new, for review)</h1>
<p style="margin:6px 0 0;font-size:14px;color:{L["text_2"]};max-width:1060px;line-height:1.45">Three items, nothing else. <b>Open panel</b> slides the edge panel out.
<b>Stop everything</b> shows only while something runs (same as Ctrl+Alt+End). <b>Quit giskard</b> stops the service and closes the owl and the edge tab; giskard starts again at your next login
(turn that off in Settings or with <span class="mono">giskard autostart off</span>). If a script is running, Quit stops it first. The menu itself is drawn by the system (GNOME top bar, Windows notification area),
so it follows the system's light or dark look, not giskard's theme. The first line names the state in words.</p></div>
<div style="display:flex;gap:40px;align-items:flex-start">
{col("Ubuntu (GNOME top bar): ready, and while a script runs", gnome(False), gnome(True))}
{col("Windows: light taskbar", windows(False, False), windows(False, True))}
{col("Windows: dark taskbar", windows(True, False), windows(True, True))}
</div></div>'''
html = page("giskard tray menu", body, props='{"$preview":{"width":1280,"height":620}}')
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "TrayMenu.dc.html"), "w").write(html)
print("ok", len(html))
