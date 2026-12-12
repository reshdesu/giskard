"""Command line: jander doctor | shot | find | click | play | record | forget."""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import time
from pathlib import Path

from . import __version__


def _bot(args):
    from .actions import Bot
    return Bot.connect(args.backend, debug_dir=args.debug_dir)


def cmd_doctor(args) -> int:
    ok = True

    def line(good: bool | None, what: str, detail: str = "") -> None:
        nonlocal ok
        mark = {True: "ok  ", False: "FAIL", None: "--  "}[good]
        if good is False:
            ok = False
        print(f"[{mark}] {what}" + (f": {detail}" if detail else ""))

    print(f"jander {__version__} on {sys.platform}, Python {sys.version.split()[0]}")
    from .protected import user_switched_off
    if user_switched_off():
        print("[WARN] protected-apps check: OFF, jander can act while a game runs (jander protected on)")
    try:
        import cv2
        line(True, "OpenCV", cv2.__version__)
    except ImportError as e:
        line(False, "OpenCV", str(e))
    if sys.platform.startswith("linux"):
        st = os.environ.get("XDG_SESSION_TYPE", "?")
        line(st == "wayland", "session type", st)
        try:
            import gi
            gi.require_version("Gst", "1.0")
            from gi.repository import Gio, GLib, Gst
            Gst.init(None)
            line(Gst.ElementFactory.find("pipewiresrc") is not None, "GStreamer pipewiresrc",
                 "missing: sudo apt install gstreamer1.0-pipewire" if not Gst.ElementFactory.find("pipewiresrc") else Gst.version_string())
            bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            for iface, need in (("RemoteDesktop", 2), ("ScreenCast", 4)):
                try:
                    v = bus.call_sync("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop",
                                      "org.freedesktop.DBus.Properties", "Get",
                                      GLib.Variant("(ss)", (f"org.freedesktop.portal.{iface}", "version")),
                                      None, Gio.DBusCallFlags.NONE, 2000, None).unpack()[0]
                    line(v >= need, f"portal {iface}", f"version {v}")
                except Exception as e:  # noqa: BLE001
                    line(False, f"portal {iface}", str(e))
        except (ImportError, ValueError) as e:
            line(False, "PyGObject / GStreamer", f"{e} (create the venv with --system-site-packages)")
        line(os.access("/dev/uinput", os.W_OK) or None, "uinput (optional fallback)",
             "writable" if os.access("/dev/uinput", os.W_OK) else "not writable; only needed for --backend portal+uinput")
        try:
            import evdev
            n = len(evdev.list_devices())
            line(n > 0 or None, "evdev input devices (for recording)", f"{n} readable")
        except ImportError:
            line(None, "python-evdev (for recording)", "not installed")
    try:                                           # screens left out of the share dialog
        from .service.client import Client
        with Client(timeout=0.5) as c:
            st = c.call("status")
        if st.get("screen_open"):
            gone = st.get("missed_screens") or []
            line(not gone or None, "shared screens",
                 "all" if not gone else f"jander can't see {', '.join(gone)} (to share it: jander forget, then jander service-stop; the next run asks again)")
    except Exception:  # noqa: BLE001
        pass
    has_tess = shutil.which("tesseract") is not None
    line(has_tess or None, "Tesseract OCR (optional)", "found" if has_tess else "not installed; text actions disabled")

    if args.live:
        print("\nOpening a live session. Your desktop will ask you to share screens and input...")
        from .actions import Bot
        t0 = time.monotonic()
        with Bot.connect(args.backend, debug_dir=args.debug_dir) as bot:
            line(True, "session", f"{bot.backend.name}, opened in {time.monotonic() - t0:.1f}s")
            for m in bot.backend.monitors():
                print(f"       {m.name}: {m.rect.w:g}x{m.rect.h:g} at {m.rect.x:g},{m.rect.y:g} scale {m.scale:g}")
            t0 = time.monotonic()
            f = bot.screenshot()
            line(True, "capture", f"{f.image.shape[1]}x{f.image.shape[0]} in {1000 * (time.monotonic() - t0):.0f} ms")
            out = f.save(Path(args.debug_dir or ".") / "doctor.png")
            print(f"       saved {out}")
            mons = bot.backend.monitors()
            c = mons[0].rect.center
            bot.backend.move(c)
            line(True, "pointer move", f"sent to {c.rounded()} (check it is in the middle of {mons[0].name})")
    return 0 if ok else 1


def cmd_shot(args) -> int:
    with _bot(args) as bot:
        f = bot.screenshot(args.region, args.out)
        print(f"saved {args.out} ({f.image.shape[1]}x{f.image.shape[0]}, desktop {f.rect})")
    return 0


def cmd_find(args) -> int:
    from .frame import Frame
    from .geometry import Rect
    from .vision import best_score, find_all

    t0 = time.monotonic()
    if args.screenshot:
        frame = Frame.load(args.screenshot)
    else:
        with _bot(args) as bot:
            frame = bot.screenshot()
    hits = find_all(frame, args.template, args.threshold, Rect.parse(args.region))
    ms = 1000 * (time.monotonic() - t0)
    if not hits:
        score, where = best_score(frame, args.template, Rect.parse(args.region))
        print(f"not found (best {score:.3f} at {where}) in {ms:.0f} ms")
        return 1
    for h in hits:
        print(f"{h.score:.3f}  click {h.click.rounded()}  box {h.rect}")
    print(f"{len(hits)} match(es) in {ms:.0f} ms")
    return 0


def cmd_click(args) -> int:
    from .geometry import Point
    target = args.target
    if "," in target and not Path(target).exists():
        x, y = (float(v) for v in target.split(","))
        target = Point(x, y)
    with _bot(args) as bot:
        p = bot.click(target, button=args.button, timeout=args.timeout)
        print(f"clicked {p.rounded()}")
    return 0


def cmd_play(args) -> int:
    from .script import Script
    s = Script.load(args.script)
    with _bot(args) as bot:
        s.run(bot, log=print)
    return 0


def _tell_service_recording(on: bool, name: str | None = None) -> None:
    """Show Recording in the tray, edge tab and panel; fine if the service isn't running."""
    try:
        from .service.client import Client
        with Client(timeout=0.5) as c:
            c.call("recording", on=on, pid=os.getpid(), name=name)
    except Exception:  # noqa: BLE001
        pass


def cmd_record(args) -> int:
    out = Path(args.out)
    out_dir = out.parent if out.suffix in (".yaml", ".yml") else out
    path = out if out.suffix in (".yaml", ".yml") else out / "flow.yaml"
    crops = f"crops/{path.stem}" if out.suffix in (".yaml", ".yml") else "crops"   # own folder per recording
    from .actions import Bot
    from .protected import Guard, ProtectedAppRunning
    try:
        Guard().check()          # no recording (screenshots) while a game runs
    except ProtectedAppRunning as e:
        print(e, file=sys.stderr)
        return 2
    opts = {"track_cursor": True} if sys.platform.startswith("linux") and args.backend in ("auto", "portal", "portal+uinput") else {}
    with Bot.connect(args.backend, backend_options=opts, debug_dir=args.debug_dir) as bot:
        if sys.platform == "win32":
            from .record_windows import WindowsRecorder
            rec = WindowsRecorder(bot.backend, out_dir, stop_combo=args.stop, crop_dir=crops)
        else:
            from .record import LinuxRecorder
            rec = LinuxRecorder(bot.backend, out_dir, stop_combo=args.stop, crop_dir=crops)
        _tell_service_recording(True, path.stem)
        try:
            script = rec.run()
        finally:
            _tell_service_recording(False)
    script.name = path.stem
    script.save(path)
    print(f"saved {len(script.steps)} steps to {path}")
    return 0


def cmd_bench(args) -> int:
    """Measure the hot path on the live desktop: open, capture, match, move (and click)."""
    import statistics

    from .actions import Bot
    from .geometry import Rect
    from .vision import Template, find

    def ms(t0: float) -> float:
        return 1000 * (time.monotonic() - t0)

    def stats(xs: list[float]) -> str:
        xs = sorted(xs)
        return f"median {statistics.median(xs):6.1f} ms   p90 {xs[int(0.9 * (len(xs) - 1))]:6.1f} ms"

    t0 = time.monotonic()
    with Bot.connect(args.backend, debug_dir=args.debug_dir) as bot:
        print(f"session open ({bot.backend.name}): {ms(t0):.0f} ms")
        mons = bot.backend.monitors()
        for m in mons:
            print(f"  {m.name}: {m.rect.w:g}x{m.rect.h:g} at {m.rect.x:g},{m.rect.y:g} scale {m.scale:g}")
        n = args.rounds
        grab = []
        for _ in range(n):
            t0 = time.monotonic(); f = bot.backend.grab(); grab.append(ms(t0))
        print(f"grab whole desktop {f.image.shape[1]}x{f.image.shape[0]}: {stats(grab)}")

        # A target cut from the live frame: 64x64 at the centre of the first monitor.
        c = mons[0].rect.center
        tpl = Template(f.crop(Rect.around(c, 64, 64)).image, scale=f.scale)
        full, reg, e2e = [], [], []
        for _ in range(n):
            t0 = time.monotonic(); m = find(f, tpl); full.append(ms(t0))
        print(f"find 64px target, whole desktop: {stats(full)}   (score {m.score:.3f} at {m.click.rounded()})")
        region = Rect.around(c, 400, 300)
        for _ in range(n):
            t0 = time.monotonic(); find(f, tpl, region=region); reg.append(ms(t0))
        print(f"find 64px target, 400x300 region: {stats(reg)}")
        for _ in range(n):
            t0 = time.monotonic()
            fr = bot.backend.grab()
            hit = find(fr, tpl, region=region)
            if hit is None:
                print("  target moved; skipping a round")
                continue
            bot.backend.move(hit.click)
            if args.click:
                bot.backend.button("left", True)
                bot.backend.button("left", False)
            e2e.append(ms(t0))
        what = "move + click" if args.click else "move"
        print(f"capture -> find (region) -> {what} sent: {stats(e2e)}")
        moves = []
        for i in range(n):
            t0 = time.monotonic(); bot.backend.move(c + (i % 2, 0)); moves.append(ms(t0))
        print(f"single portal pointer call: {stats(moves)}")
    return 0


def cmd_protected(args) -> int:
    from .protected import CAUTION, list_path, set_user_switch, user_switched_off
    if args.action == "window":
        from .ui.protected_window import run
        return run(theme=args.theme)
    if args.action == "off":
        if not args.yes:
            print(CAUTION + "\n")
            if not sys.stdin.isatty() or input("Turn the protected-apps check off? [y/N] ").strip().lower() not in ("y", "yes"):
                print("left on")
                return 1
        set_user_switch(False)
        print("protected-apps check is OFF. jander can act while a game runs. Turn it back on with: jander protected on")
    elif args.action == "on":
        set_user_switch(True)
        print("protected-apps check is on: jander pauses while a protected app runs")
    else:
        state = "OFF (jander can act while a game runs)" if user_switched_off() else "on"
        print(f"protected-apps check: {state}\nlist: {list_path()}")
    return 0


def cmd_forget(args) -> int:
    from .backends.portal import forget_grant
    print("forgot the saved screen-sharing grant" if forget_grant() else "no saved grant")
    return 0


def cmd_service(args) -> int:
    """Run the per-user service in the foreground (front doors connect to it)."""
    from .service import Service
    combo = None if args.stop_key == "none" else args.stop_key
    svc = Service(args.backend, debug_dir=args.debug_dir, stop_shortcut=combo, hotkeys=not args.no_hotkeys)
    print(f"jander service {__version__} listening (Ctrl+C to stop)"
          + (f"; {combo} stops every job" if combo else ""))
    try:
        svc.serve()
    except KeyboardInterrupt:
        svc.shutdown()
    return 0


def cmd_autostart(args) -> int:
    """Start the jander service at login (asks nothing: running this is the person's yes)."""
    from .service.autostart import autostart
    a = autostart()
    if args.action == "on":
        for p in a.enable(start=not args.no_start):
            print(f"added {p}")
        print("jander now starts when you log in" + ("" if args.no_start else ", and is running now"))
    elif args.action == "off":
        removed = a.disable()
        for p in removed:
            print(f"removed {p}")
        print("jander no longer starts at login" if removed else "autostart was not set up")
    else:
        st = a.status()
        print(", ".join(f"{k}: {v}" for k, v in st.items()))
    return 0


def _client():
    from .service import Client
    return Client()


def _job_line(j: dict) -> str:
    took = ""
    if j.get("started") and j.get("finished"):
        took = f" {j['finished'] - j['started']:.1f}s"
    what = j["params"].get("path") or ""
    err = f"  {j['error']}" if j.get("error") else ""
    return f"{j['id']:>4}  {j['state']:<9} {j['kind']:<12} {what}{took}{err}"


def cmd_submit(args) -> int:
    import json as _json
    params = _json.loads(args.params) if args.params else {}
    if args.kind == "play" and args.target:
        params["path"] = str(Path(args.target).resolve())
    with _client() as c:
        j = c.call("submit", kind=args.kind, params=params, desktop=args.desktop)
        if args.wait:
            j = c.call("wait", id=j["id"])
            for line in j["log"]:
                print(line)
        print(_job_line(j))
        return 0 if j["state"] in ("queued", "running", "done") else 1


def cmd_jobs(args) -> int:
    with _client() as c:
        if args.cancel is not None:
            print(_job_line(c.call("cancel", id=args.cancel)))
            return 0
        if args.stop_all:
            print(f"stopped {c.call('stop_all')} job(s)")
            return 0
        jobs = c.call("jobs")
        if not jobs:
            print("no jobs")
        for j in jobs:
            print(_job_line(j))
    return 0


def cmd_hotkeys(args) -> int:
    """List your hotkeys (from the service, or the files if it's off)."""
    from .service import ServiceNotRunning
    from .service.hotkeys import DEFAULT_STOP, hotkeys_dir, load_hotkeys
    try:
        with _client() as c:
            info = c.call("hotkeys")
        print(f"hotkeys folder: {info['folder']}")
        for sc in info["shortcuts"]:
            state = "ready" if sc["ready"] else (sc["error"] or "waiting for GNOME's dialog")
            print(f"  {sc['keys']:<16} {sc['what']:<34} {state}")
        errors = info["errors"]
    except ServiceNotRunning:
        hks, errors = load_hotkeys(None, {DEFAULT_STOP: "the stop shortcut"})
        print(f"hotkeys folder: {hotkeys_dir()} (service not running)")
        print(f"  {DEFAULT_STOP:<16} Stop jander (cancel all jobs)")
        for h in hks:
            print(f"  {h.keys:<16} {h.name}: {h.job} {h.params.get('path', '')}")
    for f, e in errors.items():
        print(f"  {f}: {e}")
    return 0


def cmd_schedules(args) -> int:
    """List scheduled jobs and when they run next (from the service, or the files if it's off)."""
    from .service import ServiceNotRunning
    try:
        with _client() as c:
            info = c.call("schedules")
    except ServiceNotRunning:
        from datetime import datetime

        from .service.schedule import load_all, schedules_dir
        good, bad = load_all()
        now = datetime.now()
        info = {"folder": str(schedules_dir()), "errors": bad,
                "schedules": [{"name": s.name, "job": s.job, "enabled": s.enabled, "last": None,
                               "next": s.next_run(now).isoformat(timespec="seconds") if s.enabled else None}
                              for s in good]}
        print("(the service is not running; nothing will start until it is)")
    print(f"folder: {info['folder']}")
    for s in info["schedules"]:
        when = s["next"] or ("off" if not s["enabled"] else "planning")
        print(f"  {s['name']:<24} {s['job']:<10} next {when}")
    for f, e in info["errors"].items():
        print(f"  {f}: {e}")
    if not info["schedules"] and not info["errors"]:
        print("  no schedules")
    return 0


def cmd_mcp(args) -> int:
    from .mcp import McpServer
    McpServer().serve()
    return 0


def cmd_agents(args) -> int:
    """Which agents may use the screen through ``jander mcp``, and resuming after a stop."""
    from .mcp import Consent
    consent = Consent()
    if args.action in ("allow", "forget") and not args.name:
        print(f"usage: jander agents {args.action} NAME")
        return 2
    if args.action == "allow":
        consent.set(args.name, True)
        print(f"{args.name} may now see and use the screen through jander (Ctrl+Alt+End stops it)")
    elif args.action == "forget":
        consent.set(args.name, False)
        print(f"{args.name} will be asked again before it uses the screen")
    elif args.action == "resume":
        from .service import ServiceNotRunning
        try:
            with _client() as c:
                was = c.call("agents_resume")
        except ServiceNotRunning:
            print("the jander service is not running")
            return 1
        print("agents may drive again" if was else "agent input was not on hold")
    else:
        allowed = consent.allowed()
        for name, since in sorted(allowed.items()):
            print(f"  {name:<32} allowed {since}")
        if not allowed:
            print("  no agents allowed yet (each is asked on first use)")
        print(f"  ({consent.path})")
    return 0


def cmd_ui(args) -> int:
    from .ui.app import run
    return run(theme=args.theme, edge=args.edge)


def cmd_service_stop(args) -> int:
    from .service import ServiceNotRunning
    try:
        with _client() as c:
            c.call("shutdown")
        print("stopped the jander service")
    except ServiceNotRunning:
        print("the jander service is not running")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="jander", description=__doc__)
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--backend", default="auto", help="auto | portal | portal+uinput | windows")
    p.add_argument("--debug-dir", default="debug", help="where to save 'not found' images")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("doctor", help="check the setup")
    s.add_argument("--live", action="store_true", help="also open a session (asks permission)")
    s.set_defaults(fn=cmd_doctor)

    s = sub.add_parser("shot", help="save a screenshot")
    s.add_argument("out", nargs="?", default="screenshot.png")
    s.add_argument("--region", help="x,y,w,h in desktop pixels")
    s.set_defaults(fn=cmd_shot)

    s = sub.add_parser("find", help="find a template on screen (or in a saved screenshot)")
    s.add_argument("template")
    s.add_argument("--screenshot", help="search this image instead of the live screen")
    s.add_argument("--threshold", type=float)
    s.add_argument("--region")
    s.set_defaults(fn=cmd_find)

    s = sub.add_parser("click", help="click a template or x,y")
    s.add_argument("target")
    s.add_argument("--button", default="left")
    s.add_argument("--timeout", type=float, default=5.0)
    s.set_defaults(fn=cmd_click)

    s = sub.add_parser("play", help="run a YAML script")
    s.add_argument("script")
    s.set_defaults(fn=cmd_play)

    s = sub.add_parser("record", help="record clicks and keys into a YAML script")
    s.add_argument("out", help="script path (.yaml) or folder")
    s.add_argument("--stop", default="ctrl+alt+end", help="key combo that stops recording")
    s.set_defaults(fn=cmd_record)

    s = sub.add_parser("bench", help="measure capture, match and input speed on the live desktop")
    s.add_argument("--rounds", type=int, default=30)
    s.add_argument("--click", action="store_true", help="also click (at the centre of the first screen)")
    s.set_defaults(fn=cmd_bench)

    s = sub.add_parser("service", help="run the jander service in the foreground")
    s.add_argument("--stop-key", default="ctrl+alt+end",
                   help="system-wide shortcut that cancels every job ('none' to turn off)")
    s.add_argument("--no-hotkeys", action="store_true", help="don't register your hotkey files")
    s.set_defaults(fn=cmd_service)

    s = sub.add_parser("autostart", help="start the jander service at login (on | off | status)")
    s.add_argument("action", choices=["on", "off", "status"], nargs="?", default="status")
    s.add_argument("--no-start", action="store_true", help="don't start it now, only at next login")
    s.set_defaults(fn=cmd_autostart)

    s = sub.add_parser("ui", help="tray owl and edge tab that show what jander is doing")
    s.add_argument("--theme", default="system", choices=["system", "dark", "light", "dark-hc", "light-hc"],
                   help="default: follow the desktop's light/dark and high-contrast setting")
    s.add_argument("--edge", default=None, choices=["left", "right"], help="default: where the tab was last dragged")
    s.set_defaults(fn=cmd_ui)

    s = sub.add_parser("service-stop", help="stop the running jander service")
    s.set_defaults(fn=cmd_service_stop)

    s = sub.add_parser("submit", help="queue a job on the jander service")
    s.add_argument("kind", help="play | sleep | ...")
    s.add_argument("target", nargs="?", help="script path for 'play'")
    s.add_argument("--params", help="extra job parameters as JSON")
    s.add_argument("--desktop", default="local", help="which desktop runs screen jobs")
    s.add_argument("--wait", action="store_true", help="wait for the job and print its log")
    s.set_defaults(fn=cmd_submit)

    s = sub.add_parser("mcp", help="MCP server on stdio for agents (talks to the jander service)")
    s.set_defaults(fn=cmd_mcp)

    s = sub.add_parser("agents", help="agents allowed to use the screen (list | allow NAME | forget NAME | resume)")
    s.add_argument("action", nargs="?", default="list", choices=["list", "allow", "forget", "resume"])
    s.add_argument("name", nargs="?", help="the agent's name, as jander reported it")
    s.set_defaults(fn=cmd_agents)

    s = sub.add_parser("hotkeys", help="list your hotkeys (YAML files in the hotkeys folder)")
    s.set_defaults(fn=cmd_hotkeys)

    s = sub.add_parser("schedules", help="list scheduled jobs and their next run")
    s.set_defaults(fn=cmd_schedules)

    s = sub.add_parser("jobs", help="list jobs on the jander service")
    s.add_argument("--cancel", type=int, metavar="ID")
    s.add_argument("--stop-all", action="store_true", help="cancel everything (the stop shortcut)")
    s.set_defaults(fn=cmd_jobs)

    s = sub.add_parser("protected", help="the protected-apps check that pauses jander while a game runs (on | off | status | window)")
    s.add_argument("action", choices=["on", "off", "status", "window"], nargs="?", default="status")
    s.add_argument("--yes", action="store_true", help="with off: skip the caution question")
    s.add_argument("--theme", default="system", choices=["system", "dark", "light", "dark-hc", "light-hc"], help="with window; default follows the desktop")
    s.set_defaults(fn=cmd_protected)

    s = sub.add_parser("forget", help="forget the saved screen-sharing grant")
    s.set_defaults(fn=cmd_forget)

    args = p.parse_args(argv)
    try:
        return args.fn(args)
    except KeyboardInterrupt:
        return 130
    except Exception as e:  # noqa: BLE001
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
