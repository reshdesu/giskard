#!/usr/bin/python3
"""Show several PipeWire streams (giskard's hidden desktops) side by side in one window.
GPU path: frames are uploaded once and scaled + mixed on the GPU (glvideomixer); prints the viewer frame rate.
Usage: view.py SECONDS NODE [NODE ...]     env SNAP=dir saves a PNG every 3 s; HEADLESS=1 uses no window."""
import os, sys, time
import gi
gi.require_version("Gst", "1.0")
from gi.repository import Gst, GLib
Gst.init(None)
secs = float(sys.argv[1]); nodes = sys.argv[2:]
W, H, COLS = 640, 360, 2
KEEP = int(os.environ.get("KEEPALIVE_MS", "50"))  # re-send the last frame when a desktop is idle, so the grid never waits
mode = os.environ.get("VIEW_MODE", "cpu")
if mode == "gl":
    mix = "glvideomixer name=m background=black " + " ".join(
        f"sink_{i}::xpos={(i % COLS) * W} sink_{i}::ypos={(i // COLS) * H} sink_{i}::width={W} sink_{i}::height={H}" for i in range(len(nodes)))
    out = "glimagesink sync=false" if not os.environ.get("HEADLESS") else "gldownload ! videoconvert ! fakesink name=sink sync=false"
    srcs = " ".join(f"pipewiresrc path={n} always-copy=true do-timestamp=true keepalive-time={KEEP} ! queue max-size-buffers=1 leaky=downstream ! glupload ! glcolorconvert ! m.sink_{i}" for i, n in enumerate(nodes))
    desc = f"{mix} ! identity name=probe ! {out} {srcs}"
else:
    mix = "compositor name=m latency=50000000 ignore-inactive-pads=true " + " ".join(f"sink_{i}::xpos={(i % COLS) * W} sink_{i}::ypos={(i // COLS) * H}" for i in range(len(nodes)))
    out = "autovideosink sync=false" if not os.environ.get("HEADLESS") else "fakesink sync=false"
    srcs = " ".join(f"pipewiresrc path={n} always-copy=true do-timestamp=true keepalive-time={KEEP} ! queue max-size-buffers=1 leaky=downstream ! videoconvert ! videoscale ! video/x-raw,width={W},height={H} ! m.sink_{i}" for i, n in enumerate(nodes))
    desc = f"{mix} ! identity name=probe ! videoconvert ! {out} {srcs}"
if os.environ.get("SNAP"):
    desc = desc.replace("! identity name=probe !", f"! identity name=probe ! tee name=t ! queue !") + \
        f" t. ! queue leaky=downstream ! {'gldownload ! ' if mode == 'gl' else ''}videoconvert ! videorate ! video/x-raw,framerate=1/3 ! pngenc ! multifilesink async=false sync=false location={os.environ["SNAP"]}/view-%02d.png"
pipe = Gst.parse_launch(desc)
count = [0]
pipe.get_by_name("probe").get_static_pad("src").add_probe(Gst.PadProbeType.BUFFER, lambda p, i: (count.__setitem__(0, count[0] + 1), Gst.PadProbeReturn.OK)[1])
loop = GLib.MainLoop()
bus = pipe.get_bus(); bus.add_signal_watch()
bus.connect("message::error", lambda b, m: (print("viewer error:", m.parse_error()[0].message, flush=True), loop.quit()))
bus.connect("message::eos", lambda *a: loop.quit())
t0 = time.perf_counter(); last = [t0, 0]; samples = []
def report():
    now = time.perf_counter(); fps = (count[0] - last[1]) / (now - last[0]); last[:] = [now, count[0]]
    if now - t0 > 2: samples.append(fps)
    return True
GLib.timeout_add(1000, report)
GLib.timeout_add(int(secs * 1000), loop.quit)
pipe.set_state(Gst.State.PLAYING)
loop.run()
pipe.set_state(Gst.State.NULL)
if samples: print(f"viewer ({mode}): {sum(samples)/len(samples):.1f} fps average, min {min(samples):.1f}", flush=True)
