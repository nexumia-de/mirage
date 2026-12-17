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
    feeder.close()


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


def test_socket_open_to_geoclue_and_removed_on_close(feeder):
    feeder.start(nmea.Fix(1.0, 2.0))
    mode = os.stat(feeder.path).st_mode
    assert stat.S_ISSOCK(mode) and mode & 0o777 == 0o666
    feeder.close()
    assert not feeder.serving
    assert not os.path.exists(feeder.path)


def test_stale_socket_from_a_crash_is_replaced(feeder):
    stale = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    stale.bind(feeder.path)
    stale.close()
    feeder.start(nmea.Fix(1.0, 2.0))
    assert feeder.running


def test_socket_that_cannot_be_opened_to_geoclue_is_removed(feeder, monkeypatch):
    """#42: os.chmod fails: OSError, and no half-made socket stays."""
    def refuse(path, mode):
        raise PermissionError(1, "Operation not permitted", path)
    monkeypatch.setattr(os, "chmod", refuse)
    with pytest.raises(OSError):
        feeder.start(nmea.Fix(1.0, 2.0))
    assert not feeder.running and not feeder.serving
    assert not os.path.exists(feeder.path)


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


def test_stop_keeps_the_connection_and_start_reaches_it_again(feeder):
    feeder.start(nmea.Fix(1.0, 2.0))
    client = connect(feeder.path)
    buffer = bytearray()
    receive(client, buffer, lambda data: data.count(b"$GPRMC") >= 1)
    feeder.stop()
    assert not feeder.running and feeder.serving and feeder.readers == 1
    assert os.path.exists(feeder.path)
    # Nothing goes out while stopped.
    context = GLib.MainContext.default()
    deadline = GLib.get_monotonic_time() + 300_000
    while GLib.get_monotonic_time() < deadline:
        context.iteration(False)
    with pytest.raises(BlockingIOError):
        client.recv(4096)
    # A new point reaches the same open connection at once.
    feeder.start(nmea.Fix(-1.5, 2.0))
    receive(client, buffer, lambda data: b",0130.00000,S," in data)
    assert feeder.readers == 1


def test_open_serves_without_sending_until_start(feeder):
    """Issue #40: the socket exists before GeoClue is switched to it; a
    reader that connects then gets the position from the first Start."""
    feeder.open()
    assert feeder.serving and not feeder.running
    assert stat.S_ISSOCK(os.stat(feeder.path).st_mode)
    client = connect(feeder.path)
    spin(lambda: feeder.readers == 1)
    buffer = bytearray()
    context = GLib.MainContext.default()
    for _ in range(20):
        context.iteration(False)
    try:
        buffer.extend(client.recv(4096))
    except BlockingIOError:
        pass
    assert not buffer and feeder.fed_readers == 0
    feeder.open()                       # no-op while serving
    assert feeder.readers == 1
    feeder.start(nmea.Fix(1.0, 2.0))
    receive(client, buffer, lambda data: b"$GPGGA" in data)
    client.close()


def test_reader_that_connects_while_stopped_gets_the_next_start(feeder):
    feeder.start(nmea.Fix(1.0, 2.0))
    feeder.stop()
    client = connect(feeder.path)
    spin(lambda: feeder.readers == 1)
    assert feeder.fed_readers == 0
    buffer = bytearray()
    feeder.start(nmea.Fix(3.0, 2.0))
    receive(client, buffer, lambda data: b",0300.00000,N," in data)
    assert feeder.fed_readers == 1


def test_close_disconnects_readers(feeder):
    feeder.start(nmea.Fix(1.0, 2.0))
    client = connect(feeder.path)
    spin(lambda: feeder.readers == 1)
    feeder.close()
    buffer = bytearray()

    def closed():
        try:
            data = client.recv(4096)
        except BlockingIOError:
            return False
        buffer.extend(data)
        return data == b""
    spin(closed)
