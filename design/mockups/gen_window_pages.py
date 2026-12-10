"""Scripts page and Failure page in the giskard window (for review, 2026-12-10).

The window shell (sidebar with Scripts and Desktops, header bar on GNOME, title bar on Windows)
is the approved one from the Desktops boards (gen_desktops.py); these boards fill its other two
pages. Writes ScriptsPage.dc.html and FailurePage.dc.html. Upper copy GNOME 50 (theme tweak,
dark), lower copy Windows 11 (themeB, light). Real size: 1 board px = 1 screen px.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_desktops as GD
from common import page

HERE = os.path.dirname(os.path.abspath(__file__))
ico, btn, icon_btn, owl_state, kbd = GD.ico, GD.btn, GD.icon_btn, GD.owl_state, GD.kbd

I_REC = ('<svg width="16" height="16" viewBox="0 0 11 11" aria-hidden="true"><path d="M1 3.2 V1 H3.2 M7.8 1 H10 V3.2 M10 7.8 V10 '
         'H7.8 M3.2 10 H1 V7.8" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/>'
         '<circle cx="5.5" cy="5.5" r="2.4" fill="$recording"/></svg>')
I_TEXT = ico('<path d="M4 2.5h5.5L12 5v8.5H4z"/><path d="M9.5 2.5V5H12"/><path d="M6 8h4M6 10.5h4"/>')
I_NEXT = ico('<path d="m6 3.5 4.5 4.5L6 12.5"/>', 16, 1.8)
I_CLOCK = ico('<circle cx="8" cy="8" r="5.5"/><path d="M8 5v3l2 1.5"/>', 12)
I_PICK = ico('<path d="M3 3h4M3 3v4M13 3H9M13 3v4M3 13h4M3 13V9M13 13H9M13 13V9"/>', 14)
I_TEXTFIND = ico('<path d="M3 4V3h7v1M6.5 3v8"/><circle cx="11" cy="11" r="2.2"/><path d="m12.6 12.6 1.6 1.6"/>', 14)
I_LOOSE = ico('<path d="M2.5 8h11"/><circle cx="6" cy="8" r="1.8" fill="currentColor"/><path d="M2.5 12h11"/><circle cx="10" cy="12" r="1.8" fill="currentColor"/><path d="M2.5 4h11"/><circle cx="8" cy="4" r="1.8" fill="currentColor"/>', 14)
I_SKIP = ico('<path d="M3 8h7"/><path d="m8 5 3 3-3 3"/><path d="M13 3.5v9"/>', 14)
I_WARN = ico('<path d="M8 2.2 14.2 13H1.8z"/><path d="M8 6.5v3"/><path d="M8 11.2v.1"/>', 14)


def crop(label, kind="button", w=64, h=40):
    """A recorded picture as the step list shows it (the app's own look, not themed)."""
    if kind == "button":
        inner = (f'<span style="padding:3px 8px;border-radius:3px;background:#2E6CD1;color:#fff;font-size:9px;font-weight:600;'
                 f'white-space:nowrap">{label}</span>')
    elif kind == "field":
        inner = (f'<span style="width:46px;height:14px;border:1px solid #9AA3AD;border-radius:2px;background:#fff;font-size:7px;'
                 f'color:#555;line-height:14px;padding-left:3px;box-sizing:border-box;text-align:left">{label}</span>')
    else:
        inner = f'<span style="font-size:8px;color:#333;font-weight:600">{label}</span>'
    return (f'<span style="width:{w}px;height:{h}px;flex:none;border-radius:6px;background:#F3F4F6;border:1px solid $border;'
            f'display:flex;align-items:center;justify-content:center;overflow:hidden">{inner}</span>')


# ---------------------------------------------------------------- Scripts list
SCRIPTS = [
    ("export-weekly-report", "running", "Running", "Step 4 of 12 · Type the file name", None),
    ("timesheet-sign-in", "error", "Needs a look", "Step 4 didn’t find “Connect”", "see"),
    ("rename-screenshots", "done", "Done", "8 steps in 41 s · today 09:12", None),
    ("backup-notes", "idle", "", "6 steps · ran yesterday", None),
    ("invoice-upload", "idle", "", "9 steps · never run", None),
]


def script_row(name, key, word, detail, see, selected=False):
    wc = {"running": "$successText", "error": "$warningText"}.get(key, "$text")
    w = f'<b style="font-weight:600;color:{wc}">{word}</b> · ' if word else ""
    link = (' · <a href="FailurePage.dc.html" style="color:$warningText;font-weight:600;text-decoration:none">See why ›</a>'
            if see else "")
    run = (icon_btn(GD.I_STOP, f"Stop {name}", "color:$errorText;") if key == "running"
           else icon_btn(GD.I_PLAY, f"Run {name}", "color:$accent;"))
    bg = "background:$surface2;" if selected else ""
    return (f'<li data-ui="script-row" style="list-style:none;display:flex;align-items:center;gap:12px;height:56px;padding:0 8px 0 12px;'
            f'border-radius:8px;{bg}">'
            f'<span style="flex:none;display:flex">{owl_state(key)}</span>'
            f'<div style="flex:1;min-width:0;display:flex;flex-direction:column;line-height:1.3">'
            f'<span style="font-size:14px;font-weight:600">{name}</span>'
            f'<span class="num" style="font-size:12px;color:$text2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{w}{detail}{link}</span></div>'
            f'<div style="display:flex;gap:2px">{run}'
            + icon_btn(GD.I_DESKTOPS, f"Run {name} on a new private desktop")
            + icon_btn(I_NEXT, f"Open {name}") + '</div></li>')


def scripts_body(os_):
    top = "16px" if os_ == "gnome" else "8px"
    head = (f'<div style="display:flex;align-items:center;gap:12px;padding:{top} 32px 16px">'
            f'<span class="num" style="flex:1;font-size:13px;color:$text2">5 scripts in ~/giskard/scripts</span>'
            + btn("New script", GD.I_PLUS, "plain", ui="new-script") + btn("Record", I_REC, "primary", ui="record") + '</div>')
    rows = "".join(script_row(*s, selected=(i == 1)) for i, s in enumerate(SCRIPTS))
    return head + f'<ul data-ui="scripts-list" aria-label="Scripts" style="margin:0;padding:0 24px;display:flex;flex-direction:column;gap:2px">{rows}</ul>'


# ---------------------------------------------------------------- one script
STEPS = [
    ("Open", "firefox timesheets.example.org", None, "", ""),
    ("Click", "“Email”", ("Email", "field"), "after 1.4 s", ""),
    ("Type", "text", None, "", "••••••••••"),
    ("Click", "“Connect”", ("Connect", "button"), "after 0.8 s", "error"),
    ("Wait for", "“Timesheets”", ("Timesheets", "text"), "up to 30 s", ""),
    ("Click", "“This week”", ("This week", "button"), "after 2.1 s", ""),
    ("Press", "Ctrl+S", None, "", ""),
]


def step_row(i, verb, what, pic, when, extra):
    err = extra == "error"
    thumb = crop(*pic) if pic else '<span style="width:64px;height:40px;flex:none"></span>'
    mark = (f'<span style="display:flex;align-items:center;gap:4px;font-size:12px;font-weight:600;color:$warningText">'
            f'{I_WARN}Failed last run</span>') if err else ""
    sub = extra if extra and not err else ""
    bg = "background:$warningSoft;" if err else ""
    return (f'<li data-ui="step-row" style="list-style:none;display:flex;align-items:center;gap:12px;min-height:52px;padding:6px 12px;border-radius:8px;{bg}">'
            f'<span class="num" style="width:20px;flex:none;text-align:right;font-size:12px;color:$text2">{i}</span>{thumb}'
            f'<div style="flex:1;min-width:0;display:flex;flex-direction:column;line-height:1.3">'
            f'<span style="font-size:14px"><b style="font-weight:600">{verb}</b> {what}</span>'
            + (f'<span class="mono" style="font-size:12px;color:$text2">{sub}</span>' if sub else "")
            + '</div>' + mark
            + (f'<span class="num" style="font-size:12px;color:$text2;display:flex;align-items:center;gap:4px">{I_CLOCK}{when}</span>' if when else "")
            + '</li>')


def script_body(os_):
    top = "10px" if os_ == "gnome" else "6px"
    bar = (f'<div data-ui="script-bar" style="display:flex;align-items:center;gap:10px;padding:{top} 24px 12px 16px">'
           + icon_btn(GD.I_BACK, "Back to all scripts")
           + f'<span style="flex:none">{owl_state("error")}</span>'
           f'<div style="flex:1;display:flex;flex-direction:column;line-height:1.3"><span style="font-size:14px;font-weight:600">timesheet-sign-in</span>'
           f'<span class="num" style="font-size:12px;color:$text2"><b style="font-weight:600;color:$warningText">Needs a look</b> · 7 steps · recorded at 1920 × 1080 · '
           f'<a href="FailurePage.dc.html" style="color:$warningText;font-weight:600;text-decoration:none">See why ›</a></span></div>'
           + btn("Edit as text", I_TEXT, "quiet", ui="edit-as-text") + btn("Run on a desktop", GD.I_DESKTOPS, "plain", ui="run-on-desktop")
           + btn("Run", GD.I_PLAY, "primary", ui="run") + '</div>')
    rows = "".join(step_row(i + 1, *s) for i, s in enumerate(STEPS))
    lst = f'<ol data-ui="script-steps" aria-label="Steps" style="margin:0;padding:0 24px 0 32px;display:flex;flex-direction:column;gap:2px">{rows}</ol>'
    note = ('<div style="display:flex;align-items:center;gap:8px;padding:14px 48px 0;font-size:12px;color:$text2">'
            '<span>Typed text shows as dots. To change steps, edit the script as text; giskard reloads it when you save.</span></div>')
    return bar + lst + note


# ---------------------------------------------------------------- failure
def failure_body(os_, desktop=False):
    top = "10px" if os_ == "gnome" else "6px"
    where = "Desktop 4 · " if desktop else ""
    again = "Run again from step 4" + (" here" if desktop else "")
    bar = (f'<div style="display:flex;align-items:center;gap:10px;padding:{top} 24px 0 16px">'
           + icon_btn(GD.I_BACK, "Back") + '<span style="flex:1"></span></div>') if os_ == "gnome" else ""
    banner = (f'<div data-ui="failure-banner" style="margin:4px 32px 0;display:flex;align-items:center;gap:14px;padding:14px 16px;border-radius:10px;background:$warningSoft">'
              f'<span style="flex:none;display:flex">{owl_state("error", 32) if False else owl_state("error")}</span>'
              f'<div style="flex:1;display:flex;flex-direction:column;line-height:1.35"><span style="font-size:16px;font-weight:600">Step 4 of 7 didn’t find “Connect”</span>'
              f'<span class="num" style="font-size:12px;color:$text2">{where}timesheet-sign-in · today 08:59 · waited 10 s · steps 1 to 3 worked, nothing after step 4 ran</span></div>'
              + btn(again, GD.I_PLAY, "primary", ui="run-again") + '</div>')
    look = (f'<div data-ui="expected" style="width:220px;flex:none;display:flex;flex-direction:column;gap:8px">'
            f'<span style="font-size:13px;font-weight:600">Looking for</span>'
            f'<div style="height:120px;border-radius:10px;background:#F3F4F6;border:1px solid $border;display:flex;align-items:center;justify-content:center">'
            f'<span style="padding:6px 16px;border-radius:4px;background:#2E6CD1;color:#fff;font-size:13px;font-weight:600">Connect</span></div>'
            f'<dl class="num" style="margin:0;display:grid;grid-template-columns:auto 1fr;gap:2px 10px;font-size:12px">'
            f'<dt style="color:$text2">Needs</dt><dd style="margin:0">88% alike</dd>'
            f'<dt style="color:$text2">Best seen</dt><dd style="margin:0;color:$warningText;font-weight:600">71%</dd>'
            f'<dt style="color:$text2">Recorded</dt><dd style="margin:0">Dec 9 at 1920 × 1080</dd></dl></div>')
    shot = (f'<div data-ui="seen" style="flex:1;min-width:0;display:flex;flex-direction:column;gap:8px">'
            f'<span style="font-size:13px;font-weight:600">What giskard saw at 08:59</span>'
            f'<div style="position:relative;width:560px;height:315px;border-radius:10px;overflow:hidden;background:#101317">{GD.screen("login", 1.75)}'
            f'<div style="position:absolute;left:200px;top:193px;width:156px;height:28px;border:2px dashed #E0A93B;border-radius:4px"></div>'
            f'<span class="num" style="position:absolute;left:200px;top:226px;padding:2px 7px;border-radius:6px;background:#E0A93B;color:#1E252D;font-size:11px;font-weight:600">best 71%, needs 88%</span>'
            f'</div></div>')
    why = (f'<div data-ui="causes" style="flex:1;display:flex;flex-direction:column;gap:8px">'
           f'<span style="font-size:13px;font-weight:600">Likely why</span>'
           f'<ol style="margin:0;padding-left:20px;font-size:13px;line-height:1.5;display:flex;flex-direction:column;gap:4px">'
           f'<li><b style="font-weight:600">The button now says “Sign in”.</b> It is where “Connect” was, same size and colour; only the word changed.</li>'
           f'<li style="color:$text2">The page may still be loading (it looked the same for the whole 10 s, so less likely).</li></ol></div>')

    def fix(icon, title, sub, rec=False, ui=None):
        border = "2px solid $accent" if rec else "1px solid $border"
        u = f' data-ui="{ui}"' if ui else ""
        return (f'<button type="button"{u} style="display:flex;align-items:center;gap:10px;text-align:left;padding:10px 12px;border-radius:8px;'
                f'border:{border};background:$surface;color:$text;font:inherit">'
                f'<span style="color:{"$accent" if rec else "$text2"};display:flex">{icon}</span>'
                f'<span style="display:flex;flex-direction:column;line-height:1.3"><span style="font-size:13px;font-weight:600">{title}</span>'
                f'<span style="font-size:12px;color:$text2">{sub}</span></span></button>')
    fixes = (f'<div data-ui="fixes" style="flex:1;display:flex;flex-direction:column;gap:8px">'
             f'<span style="font-size:13px;font-weight:600">Fix it</span>'
             f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px">'
             + fix(I_PICK, "Use “Sign in” instead", "Recommended: retakes the picture at the marked spot", True, "fix-primary")
             + fix(I_TEXTFIND, "Find it by its text", "Looks for the word, so a new look doesn’t matter")
             + fix(I_LOOSE, "Be less exact", "88% → 70%, may click the wrong thing")
             + fix(I_SKIP, "Make this step optional", "Skip it when it isn’t there")
             + f'</div><span style="font-size:12px;color:$text2;display:flex;align-items:center;gap:6px">Each fix changes the script; '
             f'{kbd(["Ctrl", "Z"])} undoes it.</span></div>')
    return (bar + banner + f'<div style="display:flex;gap:24px;padding:16px 32px 0">{look}{shot}</div>'
            + f'<div style="display:flex;gap:32px;padding:16px 32px 0">{why}{fixes}</div>')


# ---------------------------------------------------------------- boards
SCRIPTS_RULES = [
    ("The other page of the window", "Scripts sits beside Desktops in the approved window. The panel's open-window button lands here when no desktop is open."),
    ("Run here or out of sight", "Each script has Run (your screen) and Run on a new private desktop (only while private desktops are on). Open shows its steps."),
    ("One filled button", "Record is the only filled button on the list, as in the panel; New script writes an empty script and opens it as text."),
    ("Steps you can read", "Each step: number, the recorded picture, a verb and its target, and the recorded pause. Typed text shows as dots."),
    ("Edit as text", "Changes go through the YAML file in your editor; giskard reloads it on save. No step editor yet (KISS); it can come later."),
    ("Failures teach", "A script that failed says so in words and links to its Failure page with See why."),
]
FAIL_RULES = [
    ("One page per failure", "Opened from See why on a script, a desktop tile or the panel. Back returns to where you came from."),
    ("What, why, fix", "The step and what happened in one line, the picture it wanted beside what it saw, likely reasons, then the fixes."),
    ("One recommended fix", "giskard picks the likely fix and outlines it. Every fix changes the script and Ctrl+Z undoes it."),
    ("Run again from the step", "Steps before the failure don't run again. On a private desktop the run continues on that same desktop."),
    ("Nothing hidden", "The best match and the threshold are shown as numbers, and where giskard looked is marked on the picture."),
    ("Same page on Windows", "Only the window frame changes; the lower copy shows a private desktop failure."),
]
KICK = "For review 2026-12-10 · window shell as approved on the Desktops boards · real size: 1 board px = 1 screen px"


def build_scripts():
    s = [("GNOME 50 · all scripts", "theme", "a", GD.window("gnome", "Scripts", scripts_body("gnome"), "scripts", "")),
         ("GNOME 50 · one script", "theme", "a", GD.window("gnome", "timesheet-sign-in", script_body("gnome"), "scripts", "")),
         ("Windows 11 · all scripts", "themeB", "b", GD.window("windows", "Scripts", scripts_body("windows"), "scripts", "")),
         ("Windows 11 · one script", "themeB", "b", GD.window("windows", "timesheet-sign-in", script_body("windows"), "scripts", ""))]
    return page("Scripts page", GD.board("Scripts page (for review)", KICK,
                "Your scripts in the giskard window: run one here or on a private desktop, and read what each one does.",
                SCRIPTS_RULES, s), GD.CSS, GD.props(1360, 3900), GD.LOGIC)


def build_failure():
    s = [("GNOME 50 · a script on your screen", "theme", "a", GD.window("gnome", "timesheet-sign-in", failure_body("gnome"), "scripts", "")),
         ("Windows 11 · a script on a private desktop", "themeB", "b",
          GD.window("windows", "Desktop 4", failure_body("windows", True), "desktops", "6"))]
    return page("Failure page", GD.board("Failure page (for review)", KICK,
                "What See why opens: the step that failed, what giskard looked for and what it saw, why, and a fix.",
                FAIL_RULES, s), GD.CSS, GD.props(1360, 2100), GD.LOGIC)


if __name__ == "__main__":
    for name, fn in [("ScriptsPage", build_scripts), ("FailurePage", build_failure)]:
        out = os.path.join(HERE, f"{name}.dc.html")
        open(out, "w").write(fn())
        print("wrote", out, os.path.getsize(out))
