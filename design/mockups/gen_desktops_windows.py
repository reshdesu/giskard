"""Private desktops on Windows: one Windows Sandbox at a time (for review, 2026-12-11).

Decided 2026-12-10/11 (person, cards): Windows private desktops are Windows Sandbox, one at a time,
and the Sandbox's own window stays open, minimized in the taskbar (the spike showed capture and input
stop once it closes). This board shows only what differs from the approved Desktops boards on
Windows: starting (about 50 s), running with the Sandbox minimized, one at a time, the New desktop
dialog's Windows copy, and a Sandbox window that was closed. Writes DesktopsWindows.dc.html.
Upper copy dark, lower copy light. Real size: 1 board px = 1 screen px.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_desktops as GD
from common import page

HERE = os.path.dirname(os.path.abspath(__file__))
ico, btn, icon_btn, owl_state = GD.ico, GD.btn, GD.icon_btn, GD.owl_state
I_INFO = ico('<circle cx="8" cy="8" r="6"/><path d="M8 7.2v3.6"/><path d="M8 5.1v.1"/>', 14)
I_SANDBOX = ('<svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true"><rect x="1.5" y="2.5" width="13" height="11" rx="2" '
             'fill="#2E6CD1"/><path d="M4 6h8M4 9h5" stroke="#fff" stroke-width="1.4" stroke-linecap="round"/></svg>')


def summary(words_html, sub, new_enabled=True):
    new = (btn("New desktop", GD.I_PLUS, "primary", ui="new-desktop") if new_enabled else
           btn("New desktop", GD.I_PLUS, "plain", "color:$textDisabled;", ui="new-desktop").replace("<button ", "<button disabled ", 1))
    return (f'<div style="display:flex;align-items:center;gap:12px;padding:8px 32px 20px">'
            f'<div style="flex:1;display:flex;flex-direction:column;line-height:1.35"><span data-ui="desktops-summary" style="font-size:14px;font-weight:600;display:flex;align-items:center;gap:6px">{words_html}</span>'
            f'<span class="num" style="font-size:12px;color:$text2;display:flex;align-items:center;gap:6px;margin-top:2px">{sub}</span></div>{new}</div>')


def sandbox_note(text):
    return (f'<div data-ui="sandbox-note" style="margin:0 32px 20px;display:flex;align-items:center;gap:10px;padding:10px 14px;border-radius:8px;'
            f'background:$infoSoft;font-size:13px"><span style="color:$info;display:flex">{I_INFO}</span><span style="flex:1">{text}</span></div>')


def one_tile(t):
    return (f'<ul data-ui="desktop-grid" aria-label="Private desktops" style="margin:0;padding:0 32px;display:grid;'
            f'grid-template-columns:repeat(3,minmax(0,1fr));column-gap:24px;row-gap:24px">{GD.tile(t)}</ul>')


def mem_line(gb):
    small = GD.I_DESKTOPS.replace('width="16" height="16"', 'width="12" height="12"')
    return f'{small}1 private desktop<span style="width:6px"></span>{GD.I_MEM}{gb}'


def body_starting():
    t = ("Desktop 1", "timesheet-sign-in", "running", "Starting", "Windows Sandbox, about 50 s", None, 30, "run")
    return (summary(f'{owl_state("running")}1 starting', mem_line("about 2.1 GB"), False)
            + sandbox_note("Windows runs one Sandbox at a time. A <b>Windows Sandbox</b> window opens in your taskbar, minimized: leave it open while the script runs.")
            + one_tile(t))


def body_running():
    t = ("Desktop 1", "timesheet-sign-in", "running", "Running", "Step 3 of 7 · Click “Sign in”", "login", 43, "run")
    return (summary(f'{owl_state("running")}1 running', mem_line("about 2.1 GB"), False)
            + sandbox_note("One Sandbox at a time: close Desktop 1 to start another. Its <b>Windows Sandbox</b> window stays minimized in your taskbar; closing it stops the desktop.")
            + one_tile(t))


def body_closed():
    t = ("Desktop 1", "timesheet-sign-in", "error", "Needs a look", "Its Windows Sandbox window was closed", "login", 43, "error")
    return (summary(f'{owl_state("error")}1 needs a look', mem_line("about 2.1 GB"), False)
            + f'<div data-ui="desktop-error" style="margin:0 32px 20px;display:flex;flex-direction:column;gap:10px;padding:16px;border-radius:10px;background:$warningSoft;font-size:13px">'
            f'<span style="font-size:15px;font-weight:600">Desktop 1 stopped at step 3: its Windows Sandbox window was closed</span>'
            f'<span style="color:$text2">giskard can only see and type in a Sandbox while its window is open. Minimized is fine. '
            f'Steps 1 and 2 ran; your own screen wasn’t touched.</span>'
            f'<div style="display:flex;gap:8px">{btn("Start again from step 3", GD.I_PLAY, "primary", ui="run-again")}{btn("Close Desktop 1", GD.I_CLOSE, "plain")}</div></div>'
            + one_tile(t).replace(' · <a href="Failure.dc.html" style="color:$warningText;font-weight:600;text-decoration:none">See why ›</a>', ''))   # the banner says why


def taskbar(sandbox=True, label=""):
    """The Windows 11 taskbar under the window: giskard, and the minimized Windows Sandbox window."""
    def app(icon, name, open_=True, hi=False):
        dot = f'<span style="position:absolute;bottom:3px;left:50%;transform:translateX(-50%);width:6px;height:3px;border-radius:2px;background:{"#5A9BE6" if hi else "#9AA3AD"}"></span>' if open_ else ""
        ring = "box-shadow:0 0 0 2px #E0A93B;" if hi else ""
        return (f'<span title="{name}" style="position:relative;width:40px;height:40px;border-radius:6px;display:flex;align-items:center;justify-content:center;{ring}">{icon}{dot}</span>')
    start = ('<svg width="18" height="18" viewBox="0 0 16 16" aria-hidden="true"><rect x="1" y="1" width="6.5" height="6.5" fill="#3A8FE8"/>'
             '<rect x="8.5" y="1" width="6.5" height="6.5" fill="#3A8FE8"/><rect x="1" y="8.5" width="6.5" height="6.5" fill="#3A8FE8"/>'
             '<rect x="8.5" y="8.5" width="6.5" height="6.5" fill="#3A8FE8"/></svg>')
    icons = app(start, "Start", False) + app(GD.owl_brand(20), "giskard") + (app(I_SANDBOX, "Windows Sandbox", True, True) if sandbox else "")
    call = (f'<span style="position:absolute;left:calc(50% + 56px);bottom:52px;padding:4px 10px;border-radius:6px;background:#E0A93B;color:#1E252D;'
            f'font-size:12px;font-weight:600;white-space:nowrap">{label}</span>') if label else ""
    return (f'<div style="position:relative;width:1280px;height:48px;background:#1F2329;border-radius:0 0 8px 8px;display:flex;align-items:center;justify-content:center;gap:4px">'
            f'{icons}{call}</div>')


def p_new():
    sel = ('<select style="width:100%;height:36px;border-radius:6px;border:1px solid $borderStrong;background:$surface;color:$text;font:inherit;font-size:14px;font-weight:400;padding:0 10px">'
           '<option>{o}</option></select>')
    return (f'<div role="dialog" aria-label="New desktop" data-ui="new-desktop-dialog" style="width:400px;box-sizing:border-box;border-radius:12px;background:$surface;box-shadow:$shadow;border:1px solid $windowBorder;color:$text;padding:20px;display:flex;flex-direction:column;gap:16px;margin:auto">'
            f'<span style="font-size:16px;font-weight:600">New desktop</span>'
            f'<label style="display:flex;flex-direction:column;gap:6px;font-size:13px;font-weight:600">Script{sel.format(o="timesheet-sign-in")}</label>'
            f'<span class="num" style="font-size:12px;color:$text2">A Windows Sandbox: about 2.1 GB and about 50 s to start. Its window waits minimized in your taskbar; '
            f'leave it open. The desktop stays after the script ends, so you can see how it went.</span>'
            f'<div style="display:flex;justify-content:flex-end;gap:8px">{btn("Cancel")}{btn("Start", GD.I_PLAY, "primary")}</div></div>')


RULES = [
    ("One Sandbox at a time", "Windows runs a single Sandbox, so New desktop waits until the open desktop is closed, and says why."),
    ("Its window stays open", "The Sandbox's own window sits minimized in the taskbar. giskard can only see and type in it while that window is open."),
    ("Honest start", "Starting a Sandbox takes about 50 s and 2.1 GB (measured in the spike); the dialog says so up front and the tile says Starting."),
    ("Closing it stops it", "If the Sandbox window is closed, the desktop says what happened and where it stopped, and can start again from that step."),
    ("No screen size on Windows", "The Sandbox screen is the size of its window, so the dialog asks only for the script (the size question is still open)."),
    ("Same page otherwise", "Tiles, focus view, Take over, Failure page and the panel row are the approved boards, unchanged."),
]
KICK = "Approved 2026-12-11 · Windows only · real size: 1 board px = 1 screen px"


def build():
    def win(body, h=520, count="1"):
        return GD.window("windows", "Desktops", body, "desktops", count, h)

    def stack(body, label, sandbox=True, h=520):
        return f'<div style="display:flex;flex-direction:column">{win(body, h)}{taskbar(sandbox, label)}</div>'
    s = [("Windows 11 · starting", "theme", "a", stack(body_starting(), "Windows Sandbox, minimized: leave it open")),
         ("Windows 11 · running, Sandbox minimized", "themeB", "b", stack(body_running(), "")),
         ("Windows 11 · its Sandbox window was closed", "themeB", "b", stack(body_closed(), "", sandbox=False, h=600)),
         ("Windows 11 · New desktop", "themeB", "b",
          f'<div class="gk" style="width:1280px;height:360px;display:flex;background:$bg;border-radius:8px;border:1px solid $border">{p_new()}</div>')]
    return page("Private desktops on Windows", GD.board("Private desktops on Windows (approved)", KICK,
                "What changes on Windows: one Windows Sandbox at a time, about 50 s to start, and its window kept open, minimized in the taskbar.",
                RULES, s), GD.CSS, GD.props(1360, 2760), GD.LOGIC)


if __name__ == "__main__":
    out = os.path.join(HERE, "DesktopsWindows.dc.html")
    open(out, "w").write(build())
    print("wrote", out, os.path.getsize(out))
