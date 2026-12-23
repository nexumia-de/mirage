"""Shared fixtures: private XDG directories for every test, the
application and its window for the tests that need a display."""
import sys
from pathlib import Path

import pytest

# The shared package from the sibling checkout, for a plain pytest run.
# Last in the path: scripts/check.sh sets PYTHONPATH to the commit the
# Flatpak manifest pins, and that one has to win.
sys.path.append(str(Path(__file__).resolve().parents[2] / "phosh-toolkit" / "lib"))


@pytest.fixture(autouse=True)
def xdg(tmp_path, monkeypatch):
    for name in ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME"):
        monkeypatch.setenv(name, str(tmp_path / name.lower()))


@pytest.fixture(scope="session")
def app(tmp_path_factory):
    """One application for all tests: a second one with the same id can't
    register on the session bus. Its socket directory is private, so a
    developer's real host setup is not asked to switch GeoClue."""
    from gi.repository import Adw

    from mirage import host_setup
    from mirage.main import Application
    saved = host_setup.SOCKET_PATH
    host_setup.SOCKET_PATH = str(tmp_path_factory.mktemp("sock") / "nmea.sock")
    application = Application()
    application.register(None)
    # Not the developer's own file: an activation writes it.
    application.whats_new.store.path = \
        tmp_path_factory.mktemp("data") / "whats-new.json"
    # Any free port: a gpsd on the machine keeps 2947.
    application.simulation.gpsd.port = 0
    Adw.init()
    yield application
    host_setup.SOCKET_PATH = saved


@pytest.fixture
def window(app, tmp_path, monkeypatch):
    """A window whose simulation serves a socket in tmp_path and whose
    host setup counts as done."""
    from ui import iterate, new_window

    from mirage import host_setup, settings
    monkeypatch.setattr(host_setup, "SOCKET_DIR", str(tmp_path))
    # The store of this test's private XDG directories.
    app.settings_store = settings.Store()
    app.simulation.feeder.path = str(tmp_path / "nmea.sock")
    window = new_window(app)
    # No location portal in CI; _on_reported stands in for it.
    window.map_page.watch_reported = lambda: None
    window.present()
    iterate()
    yield window
    app.simulation.close()
    window.destroy()
