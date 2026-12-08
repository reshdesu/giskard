"""pw_cursor helper: builds against libpipewire where it's installed; line parsing everywhere."""
import shutil
import subprocess
import sys

import pytest

from giskard import native


def test_parse_line():
    assert native.parse_line("12 34\n") == (12, 34)
    assert native.parse_line("-3 7") == (-3, 7)
    assert native.parse_line("hidden") is None
    assert native.parse_line("pw_cursor: streaming") == "ignore"


@pytest.mark.skipif(sys.platform != "linux" or not shutil.which("pkg-config")
                    or subprocess.run(["pkg-config", "--exists", "libpipewire-0.3"]).returncode != 0,
                    reason="needs libpipewire-0.3-dev")
def test_pw_cursor_builds_and_runs(tmp_path):
    exe = native.build_pw_cursor(tmp_path)
    out = subprocess.run([str(exe), "--selftest"], capture_output=True, text=True, timeout=10)
    assert out.returncode == 0 and out.stdout.startswith("pw_cursor ok")
    assert native.build_pw_cursor(tmp_path) == exe          # cached by source hash
    bad = subprocess.run([str(exe)], capture_output=True, text=True, timeout=10)
    assert bad.returncode == 2
