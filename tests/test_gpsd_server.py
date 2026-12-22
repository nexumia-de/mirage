"""The gpsd stand-in over real TCP on the loopback, with a plain socket
and, where installed, gpsd's own clients (the `gps` Python package from
python3-gps, `gpspipe` from gpsd-clients)."""
import json
import shutil
import socket
import subprocess
import sys

import gi
import pytest

gi.require_version("Gio", "2.0")
from gi.repository import GLib  # noqa: E402

from mirage import nmea  # noqa: E402
from mirage.feeder import Feeder  # noqa: E402
from mirage.gpsd_server import GpsdServer  # noqa: E402

FIX = nmea.Fix(52.516275, 13.377704, accuracy=3, speed=10.0, heading=90.0)


def spin(until, timeout_ms=5000):
    context = GLib.MainContext.default()
    deadline = GLib.get_monotonic_time() + timeout_ms * 1000
    while not until() and GLib.get_monotonic_time() < deadline:
        context.iteration(False)
    assert until()


@pytest.fixture
def server():
    server = GpsdServer(port=0)
    server.open()
    yield server
    server.close()


def connect(port):
    client = socket.create_connection(("127.0.0.1", port))
    client.setblocking(False)
    return client


def receive(client, buffer, until):
    def step():
        try:
            buffer.extend(client.recv(65536))
        except BlockingIOError:
            pass
        return until(bytes(buffer))
    spin(step)


def reports(data):
    return [json.loads(line) for line in data.decode().split("\r\n") if line]


def test_loopback_only(server):
    assert server.port > 0
    connect(server.port).close()
    try:
        found = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
    except OSError:
        found = []
    outside = [address for *_, (address, *_) in found
               if not address.startswith("127.")]
    for address in outside[:1]:
        with pytest.raises(OSError):
            socket.create_connection((address, server.port), timeout=1)


def test_watch_then_reports_and_no_fix_on_stop(server, tmp_path):
    feeder = Feeder(str(tmp_path / "nmea.sock"), interval_ms=50)
    feeder.connect("position", lambda _feeder, fix: server.report(fix))
    changes = []
    server.connect("clients-changed", lambda _s, n: changes.append(n))
    client = connect(server.port)
    buffer = bytearray()
    receive(client, buffer, lambda b: b"VERSION" in b)
    assert changes == [1]
    client.send(b'?WATCH={"enable":true,"json":true};\n')
    receive(client, buffer, lambda b: b'"class":"WATCH"' in b)
    feeder.start(FIX)
    receive(client, buffer, lambda b: b.count(b'"class":"TPV"') >= 2)
    tpv = [r for r in reports(buffer) if r["class"] == "TPV"][0]
    assert (tpv["mode"], tpv["lat"], tpv["lon"]) == (2, FIX.latitude,
                                                    FIX.longitude)
    del buffer[:]
    feeder.stop()
    receive(client, buffer, lambda b: b'"mode":1' in b)
    client.close()
    spin(lambda: changes[-1] == 0)
    feeder.close()


def test_closing_ends_clients(server):
    client = connect(server.port)
    spin(lambda: server.clients == 1)
    server.close()
    client.setblocking(True)
    client.settimeout(3)
    data = b""
    while chunk := client.recv(4096):
        data += chunk
    assert b"VERSION" in data
    assert server.clients == 0


def test_port_in_use_raises(server):
    other = GpsdServer(port=server.port)
    with pytest.raises(GLib.Error):
        other.open()
    assert not other.serving


def run_client(argv, server, fixes=6):
    """Runs a gpsd client in a child process while this loop serves."""
    process = subprocess.Popen(argv, stdout=subprocess.PIPE, text=True)
    sent = []

    def tick():
        server.report(FIX)
        sent.append(1)
        return len(sent) < 100 and process.poll() is None
    GLib.timeout_add(100, tick)
    spin(lambda: process.poll() is not None, timeout_ms=15000)
    return process.stdout.read()


GPS_CLIENT = """
import sys
from gps import gps, WATCH_ENABLE, WATCH_JSON
session = gps(host="localhost", port=sys.argv[1],
              mode=WATCH_ENABLE | WATCH_JSON)
for report in session:
    # SKY follows TPV: print once both arrived.
    if report["class"] == "SKY" and session.fix.mode >= 2:
        print(session.fix.latitude, session.fix.longitude, session.fix.speed,
              session.fix.track, session.fix.mode, session.satellites_used)
        break
"""


def test_gpsd_python_client(server):
    pytest.importorskip("gps")
    out = run_client([sys.executable, "-c", GPS_CLIENT, str(server.port)],
                     server)
    assert out.split() == ["52.516275", "13.377704", "10.0", "90.0", "2",
                           "8"]


GPS_RAW_CLIENT = """
import sys
from gps import gps, WATCH_ENABLE, WATCH_RAW
session = gps(host="localhost", port=sys.argv[1],
              mode=WATCH_ENABLE | WATCH_RAW)
while session.read() == 0:
    if session.response.startswith("$GPGGA"):
        print(session.response.strip())
        break
"""


def test_gpsd_python_client_raw(server):
    """WATCH_RAW (`"raw":2`) gets the NMEA sentences, as from gpsd."""
    pytest.importorskip("gps")
    out = run_client([sys.executable, "-c", GPS_RAW_CLIENT, str(server.port)],
                     server)
    assert out.startswith("$GPGGA,") and ",5230.97650,N," in out


@pytest.mark.skipif(shutil.which("gpspipe") is None,
                    reason="gpspipe (gpsd-clients) not installed")
def test_gpspipe(server):
    out = run_client(["gpspipe", "-w", "-n", "6", f"localhost:{server.port}"],
                     server)
    classes = [json.loads(line)["class"] for line in out.splitlines()]
    assert classes[:3] == ["VERSION", "DEVICES", "WATCH"]
    assert "TPV" in classes and "SKY" in classes
