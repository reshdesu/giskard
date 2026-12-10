#!/usr/bin/python3
"""Type text into the giskard-win11 VM through libvirt (virsh send-key). Only touches the VM."""
import subprocess, sys, time, os
os.environ.setdefault("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
V = ["virsh", "-c", "qemu:///session", "send-key", "giskard-win11", "--codeset", "linux"]
plain = {**{c: f"KEY_{c.upper()}" for c in "abcdefghijklmnopqrstuvwxyz"}, **{d: f"KEY_{d}" for d in "0123456789"},
         " ": "KEY_SPACE", "-": "KEY_MINUS", "=": "KEY_EQUAL", "[": "KEY_LEFTBRACE", "]": "KEY_RIGHTBRACE",
         ";": "KEY_SEMICOLON", "'": "KEY_APOSTROPHE", ",": "KEY_COMMA", ".": "KEY_DOT", "/": "KEY_SLASH",
         "\\": "KEY_BACKSLASH", "`": "KEY_GRAVE", "\n": "KEY_ENTER"}
shifted = {"!": "1", "@": "2", "#": "3", "$": "4", "%": "5", "^": "6", "&": "7", "*": "8", "(": "9", ")": "0",
           "_": "-", "+": "=", "{": "[", "}": "]", ":": ";", '"': "'", "<": ",", ">": ".", "?": "/", "|": "\\", "~": "`"}
def key(*k): subprocess.run(V + list(k), check=True, stdout=subprocess.DEVNULL); time.sleep(0.03)
def type_text(s):
    for ch in s:
        if ch in plain: key(plain[ch])
        elif ch.isupper(): key("KEY_LEFTSHIFT", plain[ch.lower()])
        elif ch in shifted: key("KEY_LEFTSHIFT", plain[shifted[ch]])
        else: raise SystemExit(f"cannot type {ch!r}")
if __name__ == "__main__":
    if sys.argv[1] == "--run":       # Win+R, then the command, then Enter
        key("KEY_LEFTMETA", "KEY_R"); time.sleep(1.2); type_text(sys.argv[2] + "\n")
    elif sys.argv[1] == "--admin":   # Win+R, command, Ctrl+Shift+Enter (elevated), accept UAC with Alt+Y
        key("KEY_LEFTMETA", "KEY_R"); time.sleep(1.2); type_text(sys.argv[2])
        key("KEY_LEFTCTRL", "KEY_LEFTSHIFT", "KEY_ENTER"); time.sleep(3); key("KEY_LEFTALT", "KEY_Y")
    else:
        type_text(sys.argv[1])
