"""Protected apps: no click, key or move while a listed game runs; dev override only by env var."""
import pytest

from giskard.actions import Bot
from giskard.backends.fake import FakeBackend
from giskard.geometry import Point
import subprocess
from pathlib import Path

import giskard.protected as P
from giskard.protected import DEFAULTS, OVERRIDE, Guard, ProtectedAppRunning, dev_override, names


def guard(tmp_path, procs):
    return Guard(tmp_path / "protected.txt", list_processes=lambda: procs)


def test_defaults_written_once(tmp_path):
    p = tmp_path / "protected.txt"
    assert names(p) == list(DEFAULTS)
    p.write_text("# mine\nSteam\n")
    assert names(p) == ["steam"]


def test_blocks_input_while_game_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "dev_override", lambda: False)
    bot = Bot(FakeBackend(), guard=guard(tmp_path, ["bash", "java -jar /opt/Wakfu/wakfu.jar"]), debug_dir=None)
    for act in (lambda: bot.click(Point(5, 5)), lambda: bot.type("x"), lambda: bot.press("enter"),
                lambda: bot.move(Point(1, 1)), lambda: bot.scroll(1)):
        with pytest.raises(ProtectedAppRunning, match="wakfu"):
            act()
    assert bot.backend.events == [] if hasattr(bot.backend, "events") else True


def test_allows_input_otherwise_and_with_dev_override(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "dev_override", lambda: False)
    Bot(FakeBackend(), guard=guard(tmp_path, ["bash", "firefox"]), debug_dir=None).click(Point(5, 5))
    monkeypatch.setenv(OVERRIDE, "1")            # an env var alone does nothing
    with pytest.raises(ProtectedAppRunning):
        Bot(FakeBackend(), guard=guard(tmp_path, ["wakfu"]), debug_dir=None).click(Point(5, 5))
    monkeypatch.setattr(P, "dev_override", lambda: True)
    Bot(FakeBackend(), guard=guard(tmp_path, ["wakfu"]), debug_dir=None).click(Point(5, 5))


def test_override_only_in_a_source_checkout(tmp_path):
    (tmp_path / ".env.local").write_text(f"{OVERRIDE}=1\n")
    assert not dev_override(tmp_path)            # not a checkout: an installed build
    (tmp_path / ".git").mkdir(); (tmp_path / "pyproject.toml").write_text("")
    assert dev_override(tmp_path)
    (tmp_path / ".env.local").write_text(f"{OVERRIDE}=0\n")
    assert not dev_override(tmp_path)


def test_env_local_is_ignored_and_never_tracked():
    root = Path(__file__).resolve().parents[1]
    if not (root / ".git").exists():
        pytest.skip("not a git checkout")
    tracked = subprocess.run(["git", "ls-files", ".env.local"], cwd=root, capture_output=True, text=True).stdout
    assert not tracked.strip()
    assert subprocess.run(["git", "check-ignore", "-q", ".env.local"], cwd=root).returncode == 0


def test_on_by_default_for_real_backends():
    class RealLike(FakeBackend):
        pass
    RealLike.__name__ = "PortalBackend"
    assert Bot(RealLike(), debug_dir=None).guard is not None
    assert Bot(FakeBackend(), debug_dir=None).guard is None


def test_override_is_never_set_in_ci_or_repo():
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[1]
    hits = [str(p) for p in list(root.glob(".github/**/*")) + list(root.glob("packaging/**/*")) + list(root.glob("src/**/*"))
            if p.is_file() and p.suffix in (".yml", ".yaml", ".iss", ".nsi", ".service", ".desktop", ".toml")
            and OVERRIDE in p.read_text(errors="ignore")]
    assert not hits


STEAM_CLIENT = [  # the Steam client and its helpers, Linux and Windows: allowed
    "steam /home/me/.local/share/steam/ubuntu12_32/steam -srt-logger-opened",
    "steamwebhelper /home/me/.local/share/steam/ubuntu12_64/steamwebhelper -lang=en",
    "c:\\program files (x86)\\steam\\steam.exe",
    "c:\\program files (x86)\\steam\\bin\\cef\\cef.win7x64\\steamwebhelper.exe",
]


@pytest.mark.parametrize("game", [
    "reaper /home/me/.local/share/steam/ubuntu12_32/reaper steamlaunch appid=730 -- /home/me/.local/share/steam/steamapps/common/game/game.sh",
    "c:\\program files (x86)\\steam\\steamapps\\common\\some game\\game.exe",
    "c:\\program files (x86)\\easyanticheat\\easyanticheat.exe",
])
def test_steam_client_allowed_until_a_game_starts(tmp_path, game):
    assert guard(tmp_path, STEAM_CLIENT).running() is None
    assert guard(tmp_path, STEAM_CLIENT + [game]).running() is not None


def test_process_list_works_here():
    import sys
    from giskard.protected import processes
    procs = processes()
    assert any("python" in p for p in procs), procs[:5]
    if sys.platform == "win32":
        assert all("\\" not in p or "steam" in p for p in procs)   # names only: nothing is opened
