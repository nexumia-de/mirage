"""The feeder serves a Unix socket the way GeoClue's NMEA source reads
it: GeoClue connects as a client and reads lines ending in CR LF."""
import os
import socket
import stat

import gi
import pytest

gi.require_version("Gio", "2.0")
from gi.repository import GLib  # noqa: E402

from mirage import nmea  # noqa: E402
from mirage.feeder import Feeder  # noqa: E402


def spin(until, timeout_ms=3000):
    context = GLib.MainContext.default()
    deadline = GLib.get_monotonic_time() + timeout_ms * 1000
    while not until() and GLib.get_monotonic_time() < deadline:
        context.iteration(False)
    assert until()


@pytest.fixture
def feeder(tmp_path):
    feeder = Feeder(str(tmp_path / "nmea.sock"), interval_ms=50)
    yield feeder
    feeder.stop()


def connect(path):
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.connect(path)
    client.setblocking(False)
    return client


def receive(client, buffer, until):
    def step():
        try:
            buffer.extend(client.recv(4096))
        except BlockingIOError:
            pass
        return until(bytes(buffer))
    spin(step)


def test_socket_open_to_geoclue_and_removed_on_stop(feeder):
    feeder.start(nmea.Fix(1.0, 2.0))
    mode = os.stat(feeder.path).st_mode
    assert stat.S_ISSOCK(mode) and mode & 0o777 == 0o666
    feeder.stop()
    assert not os.path.exists(feeder.path)


def test_stale_socket_from_a_crash_is_replaced(feeder):
    stale = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    stale.bind(feeder.path)
    stale.close()
    feeder.start(nmea.Fix(1.0, 2.0))
    assert feeder.running


def test_missing_directory_raises(tmp_path):
    feeder = Feeder(str(tmp_path / "missing" / "nmea.sock"))
    with pytest.raises(GLib.Error):
        feeder.start(nmea.Fix(1.0, 2.0))
    assert not feeder.running


def test_reader_gets_gga_and_rmc_every_interval_and_new_fix(feeder):
    counts = []
    feeder.connect("readers-changed", lambda _f, n: counts.append(n))
    feeder.start(nmea.Fix(1.0, 2.0))
    client = connect(feeder.path)
    buffer = bytearray()
    receive(client, buffer, lambda data: data.count(b"$GPRMC") >= 3)
    lines = bytes(buffer).split(b"\r\n")
    assert lines[0].startswith(b"$GPGGA") and lines[1].startswith(b"$GPRMC")
    assert counts == [1]

    feeder.fix = nmea.Fix(-1.5, 2.0)
    receive(client, buffer, lambda data: b",0130.00000,S," in data)
    client.close()
    spin(lambda: feeder.readers == 0)
    assert counts == [1, 0]


def test_stop_disconnects_readers(feeder):
    feeder.start(nmea.Fix(1.0, 2.0))
    client = connect(feeder.path)
    spin(lambda: feeder.readers == 1)
    feeder.stop()
    buffer = bytearray()

    def closed():
        try:
            data = client.recv(4096)
        except BlockingIOError:
            return False
        buffer.extend(data)
        return data == b""
    spin(closed)
