"""Demo mode for the store screenshots (phosh-toolkit docs/releases.md):
MIRAGE_DEMO_DATA names a directory of recorded data (`settings.json`,
`places.json`, `tracks/*.gpx`; tests/data/demo). Mirage then runs on a
private copy of it in a temporary directory, with its socket there as
well, so the pictures depend neither on the host setup nor on the
user's data or a live position. A stand-in for GeoClue reads the
socket, so the status line looks as it does on a phone. No GTK."""
import atexit
import os
import shutil
import tempfile
from pathlib import Path

from gi.repository import Gio, GLib

from mirage import host_setup

ENV = "MIRAGE_DEMO_DATA"


def active():
    return bool(os.environ.get(ENV))


def setup():
    """Call before anything reads a store. Returns the temporary root,
    or None outside demo mode."""
    source = os.environ.get(ENV)
    if not source:
        return None
    source = Path(source)
    root = Path(tempfile.mkdtemp(prefix="mirage-demo-"))
    atexit.register(shutil.rmtree, root, True)
    config, data = root / "config" / "mirage", root / "data" / "mirage"
    config.mkdir(parents=True)
    data.mkdir(parents=True)
    for name, target in (("settings.json", config), ("places.json", data)):
        if (source / name).is_file():
            shutil.copy(source / name, target / name)
    if (source / "tracks").is_dir():
        shutil.copytree(source / "tracks", data / "tracks")
    for name in ("config", "data", "cache", "state"):
        os.environ[f"XDG_{name.upper()}_HOME"] = str(root / name)
    socket_dir = root / "socket"
    socket_dir.mkdir()
    host_setup.SOCKET_DIR = str(socket_dir)
    host_setup.SOCKET_PATH = str(socket_dir / "nmea.sock")
    return root


class Reader:
    """Connects to the socket like GeoClue's NMEA source (retrying until
    it exists) and drops what it reads."""

    RETRY_MS = 500

    def __init__(self, path):
        self.path = path
        self.connection = None
        GLib.timeout_add(self.RETRY_MS, self._try)

    def _try(self):
        if self.connection is not None:
            return GLib.SOURCE_REMOVE
        if not os.path.exists(self.path):
            return GLib.SOURCE_CONTINUE
        try:
            self.connection = Gio.SocketClient().connect(
                Gio.UnixSocketAddress.new(self.path), None)
        except GLib.Error:
            return GLib.SOURCE_CONTINUE
        self._read()
        return GLib.SOURCE_REMOVE

    def _read(self):
        self.connection.get_input_stream().read_bytes_async(
            4096, GLib.PRIORITY_DEFAULT, None, self._on_read)

    def _on_read(self, stream, result):
        try:
            data = stream.read_bytes_finish(result)
        except GLib.Error:
            data = None
        if not data or data.get_size() == 0:
            self.connection = None          # closed: connect again
            GLib.timeout_add(self.RETRY_MS, self._try)
            return
        self._read()


def start_reader():
    """In demo mode, a Reader on the socket; None otherwise."""
    return Reader(host_setup.SOCKET_PATH) if active() else None

