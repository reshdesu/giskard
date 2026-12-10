#!/usr/bin/python3
"""Inside a private D-Bus session: start one headless GNOME display, drive it, time frames.

Never touches the user's desktop: own D-Bus bus, own Wayland socket, own seat.
Prints one JSON line with results.
"""
import json, os, struct, subprocess, sys, time, zlib
import gi
gi.require_version("Gst", "1.0")
from gi.repository import Gio, GLib, Gst

name = sys.argv[1]
secs = float(sys.argv[2]) if len(sys.argv) > 2 else 20
compositor = os.environ.get("COMPOSITOR", "gnome-shell")
res = {"display": name, "compositor": compositor}
OUT = os.environ.get("OUT", "/tmp/giskard-spike")
W, H = 960, 540

def save_png(path, bgrx, w, h):
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        row = bgrx[y*w*4:(y+1)*w*4]
        rgb = bytearray(w*3)
        rgb[0::3] = row[2::4]; rgb[1::3] = row[1::4]; rgb[2::3] = row[0::4]
        raw += rgb
    def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b""))


t0 = time.perf_counter()
proc = subprocess.Popen([compositor, "--headless", "--no-x11", "--virtual-monitor", "1920x1080",
                         "--wayland-display", name],
                        stdout=open(f"/tmp/giskard-spike-{name}.log", "w"), stderr=subprocess.STDOUT)
bus = Gio.bus_get_sync(Gio.BusType.SESSION)
def call(dest, path, iface, method, args=None, rtype=None):
    return bus.call_sync(dest, path, iface, method, args,
                         GLib.VariantType(rtype) if rtype else None, 0, 10000, None)
for _ in range(400):
    try:
        call("org.gnome.Mutter.RemoteDesktop", "/org/gnome/Mutter/RemoteDesktop",
             "org.freedesktop.DBus.Peer", "Ping"); break
    except GLib.Error:
        time.sleep(0.025)
res["startup_s"] = round(time.perf_counter() - t0, 3)

RD = "org.gnome.Mutter.RemoteDesktop"; SC = "org.gnome.Mutter.ScreenCast"
rd = call(RD, "/org/gnome/Mutter/RemoteDesktop", RD, "CreateSession", None, "(o)")[0]
sid = call(RD, rd, "org.freedesktop.DBus.Properties", "Get",
           GLib.Variant("(ss)", (RD + ".Session", "SessionId")), "(v)")[0]
sc = call(SC, "/org/gnome/Mutter/ScreenCast", SC, "CreateSession",
          GLib.Variant("(a{sv})", ({"remote-desktop-session-id": GLib.Variant("s", sid)},)), "(o)")[0]
st = call(SC, sc, SC + ".Session", "RecordVirtual",
          GLib.Variant("(a{sv})", ({"cursor-mode": GLib.Variant("u", 1)},)), "(o)")[0] \
     if os.environ.get("RECORD") == "virtual" else None
if st is None:
    state = call("org.gnome.Mutter.DisplayConfig", "/org/gnome/Mutter/DisplayConfig",
                 "org.gnome.Mutter.DisplayConfig", "GetCurrentState")
    conn = state[1][0][0][0]
    st = call(SC, sc, SC + ".Session", "RecordMonitor",
              GLib.Variant("(sa{sv})", (conn, {"cursor-mode": GLib.Variant("u", 1)})), "(o)")[0]
node = {}
loop = GLib.MainLoop()
bus.signal_subscribe(SC, SC + ".Stream", "PipeWireStreamAdded", st, None, 0,
                     lambda *a: (node.__setitem__("id", a[5][0]), loop.quit()))
call(RD, rd, RD + ".Session", "Start")
GLib.timeout_add(5000, loop.quit); loop.run()
res["pipewire_node"] = node.get("id")
if node.get("id") is not None:
    open(f"{OUT}/node-{name}", "w").write(f"{node['id']}\n")

# an app inside the private display (private D-Bus = no single-instance leak to the real desktop)
# apps in a hidden desktop get a throwaway home, so they never read or change the user's files and settings
import tempfile
apphome = tempfile.mkdtemp(prefix=f"giskard-home-{name}-")
env = dict(os.environ, WAYLAND_DISPLAY=name, GDK_BACKEND="wayland", HOME=apphome,
           XDG_CONFIG_HOME=f"{apphome}/.config", XDG_DATA_HOME=f"{apphome}/.local/share",
           XDG_STATE_HOME=f"{apphome}/.local/state", XDG_CACHE_HOME=f"{apphome}/.cache")
app = subprocess.Popen(os.environ.get("APP", "gnome-calculator").split(), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

Gst.init(None)
pipe = Gst.parse_launch(
    f"pipewiresrc path={node.get('id')} always-copy=true ! videoconvert ! videoscale ! "
    "video/x-raw,format=BGRx,width=%d,height=%d" % (W, H) + " ! appsink name=s emit-signals=true sync=false max-buffers=1 drop=true")
times = []
last = {}
def on_sample(sink):
    smp = sink.emit("pull-sample"); times.append(time.perf_counter())
    buf = smp.get_buffer(); ok, info = buf.map(Gst.MapFlags.READ)
    if ok:
        last["data"] = bytes(info.data); buf.unmap(info)
    return Gst.FlowReturn.OK
NO_CAPTURE = bool(os.environ.get("NO_CAPTURE"))  # watch mode: the viewer is the only stream consumer
if not NO_CAPTURE:
    pipe.get_by_name("s").connect("new-sample", on_sample)
t_play = time.perf_counter()
if not NO_CAPTURE:
    pipe.set_state(Gst.State.PLAYING)

def pump(sec):
    t_end = time.perf_counter() + sec
    while time.perf_counter() < t_end:
        GLib.MainContext.default().iteration(False); time.sleep(0.005)
pump(4)  # let the calculator open
digits = sys.argv[3] if len(sys.argv) > 3 else "12+30"
KEY_DELAY = float(os.environ.get("KEY_DELAY", "0.08"))
# a new virtual keyboard drops its first event: send a harmless Shift tap first
for down in (True, False):
    call(RD, rd, RD + ".Session", "NotifyKeyboardKeysym", GLib.Variant("(ub)", (0xffe1, down)))
pump(0.2)
for ch in digits + "\r":
    ks = 0xff0d if ch == "\r" else ord(ch)
    for down in (True, False):
        call(RD, rd, RD + ".Session", "NotifyKeyboardKeysym", GLib.Variant("(ub)", (ks, down)))
    pump(KEY_DELAY)
pump(1.5)
res["typed"] = digits + "="
if "data" in last:
    save_png(f"{OUT}/shot-{name}.png", last["data"], W, H); res["screenshot"] = f"{OUT}/shot-{name}.png"

# input on giskard's own seat: sweep the pointer and click, measure D-Bus call time
lat = []
ctx = GLib.MainContext.default()
end = time.perf_counter() + secs
HZ = float(os.environ.get("MOVE_HZ", "60"))      # pointer updates per second (smooth glide)
GLIDE = float(os.environ.get("GLIDE_S", "0.6"))  # seconds per glide between two targets
import random
rnd = random.Random(name)
cpu0 = open(f"/proc/{proc.pid}/stat").read().split()
x0, y0 = 400.0, 300.0
LOOP_TEXT = os.environ.get("LOOP_TEXT", "")
CHAR_EVERY = max(1, int(HZ * float(os.environ.get("CHAR_S", "0.12"))))
tick = 0; ci = 0
def send_char(ch):
    ks = 0xff0d if ch == "\n" else (0xff08 if ch == "\b" else ord(ch))
    for down in (True, False):
        call(RD, rd, RD + ".Session", "NotifyKeyboardKeysym", GLib.Variant("(ub)", (ks, down)))
while time.perf_counter() < end:
    x1, y1 = rnd.uniform(100, 1800), rnd.uniform(100, 1000)
    steps = max(1, int(GLIDE * HZ))
    for k in range(1, steps + 1):
        if time.perf_counter() >= end: break
        f = k / steps; f = f * f * (3 - 2 * f)          # ease in-out
        x, y = x0 + (x1 - x0) * f, y0 + (y1 - y0) * f
        t = time.perf_counter()
        call(RD, rd, RD + ".Session", "NotifyPointerMotionAbsolute", GLib.Variant("(sdd)", (st, x, y)))
        lat.append((time.perf_counter() - t) * 1000)
        tick += 1
        if LOOP_TEXT and tick % CHAR_EVERY == 0:
            send_char(LOOP_TEXT[ci % len(LOOP_TEXT)]); ci += 1
        t_next = t + 1.0 / HZ
        while time.perf_counter() < t_next:
            ctx.iteration(False); time.sleep(0.001)
    x0, y0 = x1, y1
cpu1 = open(f"/proc/{proc.pid}/stat").read().split()
ticks = os.sysconf("SC_CLK_TCK")
res["compositor_cpu_pct"] = round((int(cpu1[13]) + int(cpu1[14]) - int(cpu0[13]) - int(cpu0[14])) / ticks / secs * 100, 1)
res["compositor_rss_mb"] = round(int(open(f"/proc/{proc.pid}/status").read().split("VmRSS:")[1].split()[0]) / 1024)
res["first_frame_ms"] = round((times[0] - t_play) * 1000) if times else None
res["frames"] = len(times)
if len(times) > 2:
    span = times[-1] - times[0]
    res["fps"] = round((len(times) - 1) / span, 1)
res["pointer_move_ms_median"] = round(sorted(lat)[len(lat) // 2], 2) if lat else None
if not NO_CAPTURE:
    pipe.set_state(Gst.State.NULL)
app.kill(); proc.terminate()
import shutil; shutil.rmtree(apphome, ignore_errors=True)
try: proc.wait(5)
except subprocess.TimeoutExpired: proc.kill()
print(json.dumps(res), flush=True)
