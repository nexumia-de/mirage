"""Demo mode for the store screenshots: recorded data in a private copy."""
from pathlib import Path

import pytest

from mirage import demo, host_setup, places, settings, tracks

DEMO = Path(__file__).resolve().parent / "data" / "demo"


@pytest.fixture
def restore(monkeypatch):
    monkeypatch.setattr(host_setup, "SOCKET_DIR", host_setup.SOCKET_DIR)
    monkeypatch.setattr(host_setup, "SOCKET_PATH", host_setup.SOCKET_PATH)
    for name in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME",
                 "XDG_STATE_HOME"):
        monkeypatch.setenv(name, "/nonexistent")
    return monkeypatch


def test_off_without_the_variable(restore):
    restore.delenv(demo.ENV, raising=False)
    assert not demo.active()
    assert demo.setup() is None
    assert host_setup.SOCKET_DIR == "/var/lib/mirage"


def test_runs_on_a_private_copy(restore):
    restore.setenv(demo.ENV, str(DEMO))
    root = demo.setup()
    assert root is not None and demo.active()
    assert host_setup.SOCKET_DIR.startswith(str(root))
    assert host_setup.state() is host_setup.State.READY
    saved = settings.Store().load()
    assert (saved.latitude, saved.longitude) == (52.51628, 13.37771)
    names = [item["name"] for item in places.Store().load().items]
    assert "Brandenburg Gate, Berlin" in names
    found = {track.name: track for _, track in tracks.Store().list()}
    assert set(found) == {"Unter den Linden by car",
                          "Walk to the Englischer Garten"}
    # Recorded times, so playback is the same on every run.
    assert all(track.timed for track in found.values())
    # A change goes to the copy, never to the repository's files.
    places.Store().add(places.place("x", 1.0, 2.0))
    assert "\"x\"" not in (DEMO / "places.json").read_text()


def test_screenshot_actions_name_demo_data():
    import tomllib
    config = tomllib.loads((DEMO.parents[2] / "release.toml").read_text())
    shots = config["screenshots"]["shot"]
    assert shots[0]["name"] == "position"
    track = next(s for s in shots if s["name"] == "track")
    assert "Unter den Linden by car" in track["actions"][0]
    assert config["screenshots"]["env"][demo.ENV].endswith("tests/data/demo")


def test_reader_connects_like_geoclue(tmp_path):
    """The stand-in connects once the socket exists, so the status line
    says apps receive the position instead of waiting."""
    from gi.repository import GLib
    from mirage.feeder import Feeder
    from mirage import nmea
    path = str(tmp_path / "nmea.sock")
    reader = demo.Reader(path)
    feeder = Feeder(path)
    feeder.start(nmea.Fix(52.5, 13.4, accuracy=3, speed=0.0))
    ctx = GLib.MainContext.default()
    deadline = GLib.get_monotonic_time() + 3_000_000
    while feeder.readers == 0 and GLib.get_monotonic_time() < deadline:
        ctx.iteration(False)
    assert feeder.readers == 1 and reader.connection is not None
    feeder.close()
