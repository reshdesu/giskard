"""Text typing beyond the US layout: line endings, surrogate pairs, tab as a key."""
import sys

import pytest

from jander import keys as K


def test_line_endings_become_one_enter_each():
    assert K.normalize_text("a\r\nb\rc\nd") == "a\nb\nc\nd"


def test_utf16_units():
    assert K.utf16_units("é") == [0xE9]
    assert K.utf16_units("😀") == [0xD83D, 0xDE00]


def test_keysyms_for_any_character():
    assert K.char_to_keysym("é") == 0xE9
    assert K.char_to_keysym("€") == 0x01000000 + 0x20AC
    assert K.char_to_keysym("😀") == 0x01000000 + 0x1F600


def test_fake_backend_records_windows_line_endings_as_enters():
    from jander.backends.base import Backend
    pressed = []

    class B(Backend):
        name = "t"
        def grab(self, *a, **k): raise NotImplementedError
        def monitors(self): return []
        def move(self, x, y): pass
        def button(self, b, down): pass
        def scroll(self, dx, dy): pass
        def key(self, name, down): pressed.append((name, down))
    b = B()
    b.type_text("a\r\nb")
    assert [n for n, d in pressed if d] == ["a", "enter", "b"]


@pytest.mark.skipif(sys.platform != "win32", reason="SendInput")
def test_windows_sends_a_surrogate_pair_down_together_then_up(monkeypatch):
    from jander.backends import windows as W
    sent = []
    monkeypatch.setattr(W, "_send", lambda *inputs: sent.append([(i.u.ki.wScan, i.u.ki.dwFlags) for i in inputs]))
    keys = []
    b = W.WindowsBackend.__new__(W.WindowsBackend)
    monkeypatch.setattr(W.WindowsBackend, "key", lambda self, n, d: keys.append((n, d)))
    b.type_text("😀\t")
    U, UP = W.KEYEVENTF_UNICODE, W.KEYEVENTF_UNICODE | W.KEYEVENTF_KEYUP
    assert sent == [[(0xD83D, U), (0xDE00, U), (0xD83D, UP), (0xDE00, UP)]]
    assert keys == [("tab", True), ("tab", False)]
