"""The simulation shows a notification with Stop while it runs and
withdraws it on stop; no GTK."""
import os
import socket

import gi
import pytest

gi.require_version("Gio", "2.0")
from gi.repository import GLib  # noqa: E402

from mirage import places
from mirage.simulation import NOTIFICATION_ID, STOP_ACTION, Simulation


def spin(until, timeout_ms=3000):
    context = GLib.MainContext.default()
    deadline = GLib.get_monotonic_time() + timeout_ms * 1000
    while not until() and GLib.get_monotonic_time() < deadline:
        context.iteration(False)
    assert until()


class FakeApp:
    def __init__(self):
        self.shown = {}

    def send_notification(self, id, notification):
        self.shown[id] = notification

    def withdraw_notification(self, id):
        self.shown.pop(id, None)


@pytest.fixture
def simulation(tmp_path):
    simulation = Simulation(FakeApp(), path=str(tmp_path / "nmea.sock"),
                            gpsd_port=0)
    yield simulation
    simulation.close()


def test_notification_while_running(simulation):
    changes = []
    simulation.connect("changed", lambda *_: changes.append(1))
    simulation.start(52.5, 13.4)
    assert simulation.running
    assert NOTIFICATION_ID in simulation.app.shown
    simulation.move(48.1, 11.6)
    assert simulation.feeder.fix.latitude == 48.1
    assert simulation.feeder.fix.speed == 0.0
    simulation.stop()
    assert not simulation.running
    assert simulation.app.shown == {}
    assert len(changes) == 3


def test_stop_action_name_matches_the_app_action():
    from mirage.main import Application
    assert STOP_ACTION == "app.stop-simulation"
    assert Application().lookup_action("stop-simulation") is not None


def test_accuracy_change_reaches_the_running_feed(simulation):
    simulation.start(1.0, 2.0)
    simulation.set_accuracy(50)
    assert simulation.feeder.fix.accuracy == 50


def test_places_add_remove_and_undo_in_place():
    store = places.Store()
    store.add(places.place("A", 1.0, 2.0))
    store.add(places.place("B", 3.0, 4.0))
    a = places.place("A", 1.0, 2.0)
    assert store.remove(a, 0) == 0
    assert [p["name"] for p in store.load().items] == ["B"]
    store.add(a, 0)
    assert [p["name"] for p in store.load().items] == ["A", "B"]


def test_places_remove_goes_by_the_place_not_an_outdated_index():
    store = places.Store()
    a, b = places.place("A", 1.0, 2.0), places.place("B", 3.0, 4.0)
    for item in (a, b, a):
        store.add(item)
    assert store.remove(a, 2) == 2          # of equal ones the one there
    assert store.load().items == [a, b]
    assert store.remove(b, 0) == 1
    assert store.remove(b, 0) is None
    assert store.load().items == [a]


def test_track_plays_through_the_feeder_each_tick(simulation):
    from mirage import gpx
    from mirage.playback import Playback
    track = gpx.Track("Drive", [gpx.Point(52.0, 13.0),
                                gpx.Point(52.01, 13.0)])
    ticks = []
    simulation.connect("tick", lambda *_: ticks.append(1))
    simulation.play(Playback(track, speed=100))
    assert simulation.running and NOTIFICATION_ID in simulation.app.shown
    first = simulation.feeder.source()
    second = simulation.feeder.source()
    assert second.latitude > first.latitude
    assert first.speed == 100 and round(first.heading) == 0
    assert len(ticks) == 2
    simulation.move(1.0, 2.0)            # a tap does not move a playing track
    assert simulation.feeder.source is not None
    simulation.stop()
    assert simulation.playback is None and simulation.feeder.source is None


def test_feeder_sends_nothing_while_signal_is_lost(tmp_path):
    import socket
    from gi.repository import GLib
    from mirage import nmea
    from mirage.feeder import Feeder
    feeder = Feeder(str(tmp_path / "s.sock"), interval_ms=20)
    fixes = iter([None, None, nmea.Fix(1.0, 2.0)] + [None] * 1000)
    feeder.source = lambda: next(fixes)
    feeder.start(None)
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.connect(feeder.path)
    client.setblocking(False)
    data = b""
    context = GLib.MainContext.default()
    deadline = GLib.get_monotonic_time() + 2_000_000
    while data.count(b"$GPRMC") < 1 and GLib.get_monotonic_time() < deadline:
        context.iteration(False)
        try:
            data += client.recv(4096)
        except BlockingIOError:
            pass
    feeder.stop()
    assert data.count(b"$GPGGA") == 1


def test_an_app_that_connects_during_a_signal_loss_gets_nothing(simulation):
    """Not the position the track started at."""
    from mirage import gpx
    from mirage.playback import Playback
    track = gpx.Track("Tunnel", [
        gpx.Point(52.0, 13.0, time=0), gpx.Point(52.001, 13.0, time=1),
        gpx.Point(52.1, 13.0, time=600, after_loss=True)])
    simulation.feeder.interval_ms = 20
    playback = Playback(track, multiplier=100)
    simulation.play(playback)
    spin(playback.in_recorded_loss)
    spin(lambda: simulation.last_fix is None)
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.connect(simulation.feeder.path)
    client.setblocking(False)
    spin(lambda: simulation.readers == 1)
    assert simulation.feeder.fed_readers == 0
    with pytest.raises(BlockingIOError):
        client.recv(4096)
    client.close()


def test_stop_keeps_the_socket_for_apps_that_stay_open(simulation):
    simulation.start(52.5, 13.4)
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.connect(simulation.feeder.path)
    spin(lambda: simulation.readers == 1)
    assert simulation.idle_readers == 0
    simulation.stop()
    assert not simulation.running and simulation.readers == 1
    assert simulation.idle_readers == 1
    simulation.start(48.1, 11.6)
    assert simulation.readers == 1 and simulation.idle_readers == 0
    simulation.close()
    assert simulation.readers == 0
    client.close()


def test_reader_that_connects_after_stop_keeps_no_position(simulation):
    simulation.start(52.5, 13.4)
    simulation.stop()
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.connect(simulation.feeder.path)
    spin(lambda: simulation.readers == 1)
    # GeoClue connected for an app opened after Stop: it got nothing.
    assert simulation.idle_readers == 0
    client.close()


def test_geoclue_is_claimed_on_start_not_at_construction(simulation, tmp_path):
    """A D-Bus activation for a notification action builds the app but
    must not switch GeoClue; Start (or a window, see main.py) does."""
    mode = tmp_path / "mode"
    assert not mode.exists()
    simulation.start(52.0, 13.0)
    assert mode.read_text() == "mirage\n"
    simulation.close()
    assert mode.read_text() == "gps\n"


def test_claim_opens_the_socket_before_geoclue_is_switched(tmp_path,
                                                            monkeypatch):
    """Issue #40: GeoClue restarts with the NMEA source when the mode
    file says `mirage`; the socket must already exist then."""
    from mirage import geoclue_mode
    simulation = Simulation(FakeApp(), path=str(tmp_path / "nmea.sock"),
                            gpsd_port=0)
    seen = []
    request = geoclue_mode.request

    def spy(mode, socket_dir):
        seen.append((mode, simulation.feeder.serving,
                     os.path.exists(simulation.feeder.path)))
        return request(mode, socket_dir)
    monkeypatch.setattr(geoclue_mode, "request", spy)
    simulation.claim()
    assert seen == [("mirage", True, True)]
    assert not simulation.running
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.connect(simulation.feeder.path)
    spin(lambda: simulation.readers == 1)
    simulation.start(52.5, 13.4)
    assert simulation.readers == 1 and simulation.feeder.fed_readers == 1
    client.close()
    simulation.close()


def test_claim_without_a_socket_leaves_geoclue_alone(tmp_path):
    """The socket cannot be created (here a directory is in its place):
    the window opens, GeoClue keeps the GPS, and Start reports the
    error."""
    path = tmp_path / "nmea.sock"
    path.mkdir()
    simulation = Simulation(FakeApp(), path=str(path), gpsd_port=0)
    simulation.claim()
    assert not simulation.claimed and not simulation.feeder.serving
    assert not (tmp_path / "mode").exists()
    with pytest.raises(GLib.Error):
        simulation.start(52.5, 13.4)
    assert not simulation.claimed
    simulation.close()


def test_claim_survives_an_os_error_from_the_socket(tmp_path, monkeypatch):
    """A stale socket that cannot be removed (another user's, in a
    directory this user cannot write) raises OSError, not GLib.Error:
    claim() runs before the window is shown, so it must not raise."""
    simulation = Simulation(FakeApp(), path=str(tmp_path / "nmea.sock"),
                            gpsd_port=0)

    def refuse():
        raise PermissionError(13, "Permission denied")
    monkeypatch.setattr(simulation.feeder, "_remove_stale_socket", refuse)
    simulation.claim()
    assert not simulation.claimed and not simulation.feeder.serving
    assert not (tmp_path / "mode").exists()
    simulation.close()


def test_close_without_claim_leaves_the_mode_alone(tmp_path):
    """An activation that only delivered a notification action never
    claimed GeoClue, so quitting does not wake the host helper."""
    simulation = Simulation(FakeApp(), path=str(tmp_path / "nmea.sock"),
                            gpsd_port=0)
    simulation.close()
    assert not (tmp_path / "mode").exists()


def test_gpsd_clients_get_the_simulated_position(simulation):
    """Issue #22: the gpsd port opens with the claim and serves the
    position Start sends GeoClue."""
    simulation.claim()
    assert simulation.gpsd.serving and simulation.gpsd_error is None
    client = socket.create_connection(("127.0.0.1", simulation.gpsd.port))
    client.setblocking(False)
    client.send(b'?WATCH={"enable":true,"json":true};')
    simulation.start(52.5, 13.4)
    data = bytearray()

    def got_fix():
        try:
            data.extend(client.recv(65536))
        except BlockingIOError:
            pass
        return b'"lat":52.5,"lon":13.4' in data
    spin(got_fix)
    client.close()


def test_gpsd_switch_and_a_taken_port(tmp_path, simulation):
    simulation.set_gpsd(False)
    simulation.claim()
    assert not simulation.gpsd.serving
    simulation.set_gpsd(True)
    assert simulation.gpsd.serving
    # A second app (or a real gpsd) on the same port: no gpsd, no crash.
    other = Simulation(FakeApp(), path=str(tmp_path / "other.sock"),
                       gpsd_port=simulation.gpsd.port)
    other.claim()
    assert other.gpsd_error and not other.gpsd.serving
    assert other.feeder.serving
    other.set_gpsd(False)
    assert other.gpsd_error is None
    other.close()
