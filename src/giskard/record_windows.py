"""Record real input on Windows with low-level hooks, only while recording.

The hooks (WH_MOUSE_LL, WH_KEYBOARD_LL) only watch: every event is passed on unchanged with
CallNextHookEx, nothing is blocked or re-sent, and both hooks are removed when recording stops
(also on errors). A small capture thread keeps the last frame, so each click is cut from what
the screen showed *before* the click, not after the app reacted.

Events giskard itself injected are skipped unless ``include_injected`` (used by CI, where the
test plays the user with SendInput).
"""

from __future__ import annotations

import ctypes
import queue
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path

from . import keys as K
from .geometry import Point
from .record import StepBuilder
from .script import Script

if sys.platform != "win32":  # pragma: no cover
    raise ImportError("the Windows recorder only runs on Windows")

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

WH_KEYBOARD_LL, WH_MOUSE_LL = 13, 14
WM_KEYDOWN, WM_KEYUP, WM_SYSKEYDOWN, WM_SYSKEYUP = 0x0100, 0x0101, 0x0104, 0x0105
WM_LBUTTONDOWN, WM_LBUTTONUP, WM_RBUTTONDOWN, WM_RBUTTONUP = 0x0201, 0x0202, 0x0204, 0x0205
WM_MBUTTONDOWN, WM_MBUTTONUP, WM_MOUSEWHEEL, WM_QUIT = 0x0207, 0x0208, 0x020A, 0x0012
LLMHF_INJECTED, LLKHF_INJECTED = 0x01, 0x10
VK_PACKET = 0xE7
LRESULT = ctypes.c_ssize_t


class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("pt", wintypes.POINT), ("mouseData", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
user32.SetWindowsHookExW.restype = wintypes.HHOOK
user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
user32.CallNextHookEx.restype = LRESULT
user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE

_BUTTONS = {WM_LBUTTONDOWN: ("left", True), WM_LBUTTONUP: ("left", False),
            WM_RBUTTONDOWN: ("right", True), WM_RBUTTONUP: ("right", False),
            WM_MBUTTONDOWN: ("middle", True), WM_MBUTTONUP: ("middle", False)}
_VK_NAMES = {v: k for k, v in K.VK.items()} | {0x10: "shift", 0x11: "ctrl", 0x12: "alt"}


class WindowsRecorder:
    """Record until ``stop_combo`` is pressed or :meth:`stop` is called."""

    def __init__(self, backend, out_dir: str | Path, stop_combo: str = "ctrl+alt+end",
                 crop_size: int = 64, include_injected: bool = False, frame_every: float = 0.1,
                 log=print, link=None, crop_dir: str = "crops"):
        from .record_link import RecordLink

        self.backend = backend
        self.builder = StepBuilder(Path(out_dir), crop_size=crop_size, crop_dir=crop_dir)
        self.link = link if link is not None else RecordLink(self.builder)
        self.stop_keys = set(K.parse_combo(stop_combo))
        self.include_injected = include_injected
        self.frame_every = frame_every
        self.log = log
        self.events: queue.Queue = queue.Queue()
        self._frames: list = []                     # [(monotonic time, Frame)], last few
        self._done = threading.Event()
        self._hook_thread_id = 0
        self.hooked = threading.Event()

    # -- hook thread --------------------------------------------------------------------------
    def _hook_loop(self) -> None:
        self._hook_thread_id = kernel32.GetCurrentThreadId()
        hooks = []

        def on_mouse(n, wparam, lparam):
            if n == 0:
                info = ctypes.cast(lparam, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
                if self.include_injected or not info.flags & LLMHF_INJECTED:
                    if wparam in _BUTTONS:
                        b, down = _BUTTONS[wparam]
                        self.events.put(("button", time.monotonic(), Point(info.pt.x, info.pt.y), b, down))
                    elif wparam == WM_MOUSEWHEEL:
                        delta = ctypes.c_short(info.mouseData >> 16).value
                        self.events.put(("scroll", time.monotonic(), Point(info.pt.x, info.pt.y), -delta // 120))
            return user32.CallNextHookEx(None, n, wparam, lparam)

        def on_key(n, wparam, lparam):
            if n == 0:
                info = ctypes.cast(lparam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                if self.include_injected or not info.flags & LLKHF_INJECTED:
                    if info.vkCode == VK_PACKET:
                        if wparam in (WM_KEYDOWN, WM_SYSKEYDOWN):
                            self.events.put(("char", time.monotonic(), chr(info.scanCode)))
                        return user32.CallNextHookEx(None, n, wparam, lparam)
                    name = _VK_NAMES.get(info.vkCode)
                    if name is not None and wparam in (WM_KEYDOWN, WM_SYSKEYDOWN, WM_KEYUP, WM_SYSKEYUP):
                        self.events.put(("key", time.monotonic(), name, wparam in (WM_KEYDOWN, WM_SYSKEYDOWN)))
            return user32.CallNextHookEx(None, n, wparam, lparam)

        self._procs = (HOOKPROC(on_mouse), HOOKPROC(on_key))     # keep alive
        mod = kernel32.GetModuleHandleW(None)
        for kind, proc in ((WH_MOUSE_LL, self._procs[0]), (WH_KEYBOARD_LL, self._procs[1])):
            h = user32.SetWindowsHookExW(kind, proc, mod, 0)
            if not h:
                self.events.put(("error", ctypes.get_last_error()))
                break
            hooks.append(h)
        self.hooked.set()
        try:
            msg = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                pass
        finally:
            for h in hooks:
                user32.UnhookWindowsHookEx(h)

    def _capture_loop(self) -> None:
        while not self._done.is_set():
            try:
                f = self.backend.grab()
                self._frames = (self._frames + [(time.monotonic(), f)])[-5:]
            except Exception:  # noqa: BLE001
                pass
            self._done.wait(self.frame_every)

    def _frame_before(self, t: float):
        before = [f for ft, f in self._frames if ft <= t]
        return before[-1] if before else self.backend.grab()

    # -- main loop ----------------------------------------------------------------------------
    def stop(self) -> None:
        self.events.put(("stop",))

    def run(self) -> Script:
        cap = threading.Thread(target=self._capture_loop, daemon=True)
        cap.start()
        while not self._frames and cap.is_alive():
            time.sleep(0.01)
        hook = threading.Thread(target=self._hook_loop, daemon=True)
        hook.start()
        self.hooked.wait(5)
        self.log(f"recording. Stop with {'+'.join(sorted(self.stop_keys))}")
        held: set[str] = set()
        last_click = (0.0, None)
        try:
            while True:
                try:
                    ev = self.events.get(timeout=0.5)
                except queue.Empty:
                    ev = ("tick",)
                if self.link.poll(force=ev[0] == "tick"):
                    break
                if ev[0] == "tick":
                    continue
                if ev[0] == "stop":
                    break
                if ev[0] == "error":
                    raise OSError(ev[1], "couldn't install the input hooks")
                if ev[0] == "button":
                    _, t, p, button, down = ev
                    if not down:
                        continue
                    t0, prev = last_click
                    if (button == "left" and prev is not None and t - t0 < 0.4 and abs(prev.x - p.x) < 4
                            and abs(prev.y - p.y) < 4 and self.builder.steps
                            and self.builder.steps[-1].action == "click"):
                        self.builder.steps[-1].action = "double_click"
                    elif not self.builder.paused and not self.link.ignored(p):
                        step = self.builder.click(self._frame_before(t), p, button)
                        self.log(f"  {step.action} {step.value} at {p.rounded()}")
                    last_click = (t, p)
                elif ev[0] == "scroll":
                    _, t, p, dy = ev
                    self.builder.scroll(dy)
                elif ev[0] == "char":
                    self.builder.text(ev[2])
                elif ev[0] == "key":
                    _, t, name, down = ev
                    name = K.normalize(name)
                    (held.add if down else held.discard)(name)
                    if self.stop_keys <= held:
                        break
                    self.builder.key(name, down)
        finally:
            self._done.set()
            if self._hook_thread_id:
                user32.PostThreadMessageW(self._hook_thread_id, WM_QUIT, 0, 0)
            hook.join(2)
        s = self.builder.finish()
        while s.steps and s.steps[-1].action == "press" and set(K.parse_combo(s.steps[-1].value)) <= self.stop_keys:
            s.steps.pop()
        return s
