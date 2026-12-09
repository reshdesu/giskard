"""Protected apps: no click, key or move while a listed game runs; dev override only by env var."""
import pytest

from giskard.actions import Bot
from giskard.backends.fake import FakeBackend
from giskard.geometry import Point
from giskard.protected import DEFAULTS, OVERRIDE, Guard, ProtectedAppRunning, names


def guard(tmp_path, procs):
    return Guard(tmp_path / "protected.txt", list_processes=lambda: procs)


def test_defaults_written_once(tmp_path):
    p = tmp_path / "protected.txt"
    assert names(p) == list(DEFAULTS)
    p.write_text("# mine\nSteam\n")
    assert names(p) == ["steam"]


def test_blocks_input_while_game_runs(tmp_path, monkeypatch):
    monkeypatch.delenv(OVERRIDE, raising=False)
    bot = Bot(FakeBackend(), guard=guard(tmp_path, ["bash", "java -jar /opt/Wakfu/wakfu.jar"]), debug_dir=None)
    for act in (lambda: bot.click(Point(5, 5)), lambda: bot.type("x"), lambda: bot.press("enter"),
                lambda: bot.move(Point(1, 1)), lambda: bot.scroll(1)):
        with pytest.raises(ProtectedAppRunning, match="wakfu"):
            act()
    assert bot.backend.events == [] if hasattr(bot.backend, "events") else True


def test_allows_input_otherwise_and_with_dev_override(tmp_path, monkeypatch):
    monkeypatch.delenv(OVERRIDE, raising=False)
    Bot(FakeBackend(), guard=guard(tmp_path, ["bash", "firefox"]), debug_dir=None).click(Point(5, 5))
    monkeypatch.setenv(OVERRIDE, "1")
    Bot(FakeBackend(), guard=guard(tmp_path, ["wakfu"]), debug_dir=None).click(Point(5, 5))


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
