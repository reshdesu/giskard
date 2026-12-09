"""Put the selected owl state family (assets/tray, built from the Owl states board) into the hand-made
Main and Recorder boards: Ubuntu top bar, Windows notification area, and the recording top bar.
Idempotent: re-run after the tray icons are re-exported (export_tray.py)."""
import os, re
HERE = os.path.dirname(os.path.abspath(__file__))
TRAY = os.path.join(HERE, "..", "..", "assets", "tray")
STATES = [("idle", "Idle"), ("running", "Running"), ("paused", "Paused"), ("permission", "Needs your OK"),
          ("recording", "Recording"), ("done", "Done"), ("error", "Needs a look"), ("offline", "Offline")]


def icon(state, size, panel, tag):
    svg = open(os.path.join(TRAY, f"giskard-{state}-{size}-{panel}.svg"), encoding="utf-8").read().strip()
    svg = re.sub(r"<\?xml.*?\?>", "", svg)
    old = re.findall(r'id="([^"]+)"', svg)
    for i in old:
        svg = svg.replace(f'id="{i}"', f'id="{tag}-{i}"').replace(f"url(#{i})", f"url(#{tag}-{i})")
    return svg.replace("<svg ", '<svg aria-hidden="true" ', 1)


def between(s, start, end, new):
    i = s.index(start); j = s.index(end, i)
    return s[:i] + new + s[j:]


p = os.path.join(HERE, "Main.dc.html"); s = open(p, encoding="utf-8").read()
items = "".join(f'<span style="display: flex; align-items: center; gap: 6px; font-size: 12px; color: #FFFFFF">'
                f'{icon(k, 16, "dark", "tb")}{w}</span>' for k, w in STATES)
s = between(s, '<div data-ui="topbar-demo"', '<div data-ui="windows-tray"',
    '<div data-ui="topbar-demo" style="display: flex; flex-direction: column; gap: 10px">\n'
    '<p style="margin: 0; font-size: 13px; color: #ABB2BA; font-weight: 600">On Ubuntu\'s top bar (dark in both themes), all states</p>\n'
    f'<div style="display: flex; align-items: center; flex-wrap: wrap; gap: 8px 18px; padding: 10px 16px; border-radius: 8px; background: #000000">{items}</div>\n'
    '<p style="margin: 0; font-size: 12px; color: #ABB2BA; line-height: 1.5">The selected owl state family (Owl states board): the owl at full size, '
    'its colour or one corner badge on the top-right ear shows the state. Each state is also named in words, so colour is never the only signal.</p></div>\n')
def taskbar(panel, bg, ink):
    return (f'<div style="display: flex; align-items: center; gap: 10px; height: 40px; padding: 0 14px; border-radius: 6px; background: {bg}">'
            f'{"".join(icon(k, 16, panel, "wt" + panel[0] + k[:2]) for k in ("idle", "running", "recording", "error"))}'
            f'<span style="font-size: 12px; color: {ink}">16 and 24 px</span></div>')
s = between(s, '<div data-ui="windows-tray"', '\n</section>',
    '<div data-ui="windows-tray" style="display: flex; flex-direction: column; gap: 10px">\n'
    '<p style="margin: 0; font-size: 13px; color: #ABB2BA; font-weight: 600">Windows notification area: light and dark taskbar</p>\n'
    f'<div style="display: flex; gap: 12px">\n{taskbar("light", "#EEF1F5", "#1B2333")}\n{taskbar("dark", "#1F1F1F", "#FFFFFF")}</div></div>')
open(p, "w", encoding="utf-8").write(s)

p = os.path.join(HERE, "Recorder.dc.html"); s = open(p, encoding="utf-8").read()
s = re.sub(r'(<span style="position: relative; display: flex; align-items: center; padding: 4px 6px; border-radius: 12px; background: #333">).*?(</span>\n<span>⏻</span>)',
           lambda m: m.group(1) + icon("recording", 16, "dark", "rt") + m.group(2), s, count=1, flags=re.S)
open(p, "w", encoding="utf-8").write(s)
print("ok")
