"""Demo mode for the store screenshots (phosh-toolkit docs/releases.md):
MIRAGE_DEMO_DATA names a directory of recorded data (`settings.json`,
`places.json`, `tracks/*.gpx`; tests/data/demo). Mirage then runs on a
private copy of it in a temporary directory, with its socket there as
well, so the pictures depend neither on the host setup nor on the
user's data or a live position. No GTK."""
import atexit
import os
import shutil
import tempfile
from pathlib import Path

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
    os.environ["XDG_CONFIG_HOME"] = str(root / "config")
    os.environ["XDG_DATA_HOME"] = str(root / "data")
    socket_dir = root / "socket"
    socket_dir.mkdir()
    host_setup.SOCKET_DIR = str(socket_dir)
    host_setup.SOCKET_PATH = str(socket_dir / "nmea.sock")
    return root
