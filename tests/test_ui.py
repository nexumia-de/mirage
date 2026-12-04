"""The window, preferences and About dialog through the real widgets.
Needs a display (CI runs pytest under xvfb-run)."""
import os

import pytest

if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
    pytest.skip("needs a display", allow_module_level=True)

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib  # noqa: E402

from mirage import NAME, REPO, SUPPORT_URL  # noqa: E402


@pytest.fixture(scope="module")
def app():
    """One application for all tests: a second one with the same id can't
    register on the session bus."""
    from mirage.main import Application
    application = Application()
    application.register(None)
    Adw.init()
    yield application


def iterate(times=20):
    ctx = GLib.MainContext.default()
    for _ in range(times):
        while ctx.pending():
            ctx.iteration(False)


def new_window(app):
    from mirage.window import Window
    return Window(app, app.settings_store)


@pytest.fixture
def window(app, tmp_path, monkeypatch):
    """A window whose simulation serves a socket in tmp_path and whose
    host setup counts as done."""
    from mirage import host_setup, settings
    monkeypatch.setattr(host_setup, "SOCKET_DIR", str(tmp_path))
    # The store of this test's private XDG directories.
    app.settings_store = settings.Store()
    app.simulation.feeder.path = str(tmp_path / "nmea.sock")
    window = new_window(app)
    # No location portal in CI; _on_reported stands in for it.
    window.map_page._watch_reported = lambda: None
    window.present()
    iterate()
    yield window
    app.simulation.stop()
    window.destroy()


def test_map_page_is_the_root(window):
    page = window.nav.get_visible_page()
    assert page.get_tag() == "map"
    assert window.nav.get_navigation_stack().get_n_items() == 1
    assert not window.map_page.start.get_sensitive()
    assert not window.lookup_action("save-place").get_enabled()


def test_banner_when_host_setup_missing(app, tmp_path, monkeypatch):
    from mirage import host_setup
    monkeypatch.setattr(host_setup, "SOCKET_DIR", str(tmp_path / "missing"))
    window = new_window(app)
    assert window.map_page.banner.get_revealed()
    window.destroy()


def test_pick_start_move_stop(app, window):
    page = window.map_page
    page.map.emit("picked", 52.5, 13.4)
    assert app.settings_store.load().latitude == 52.5
    assert page.start.get_sensitive() and page.start.get_label() == "Start"
    page.start.emit("clicked")
    assert app.simulation.running
    assert page.start.get_label() == "Stop"
    assert page.status.get_label().startswith("Simulating 52.500000, 13.400000")
    page.map.emit("picked", 48.1, 11.6)
    assert app.simulation.feeder.fix.latitude == 48.1
    page._on_reported(None, 48.1, 11.6, 3.0)
    assert "apps get 48.100000, 11.600000 (±3 m)" in page.status.get_label()
    app.activate_action("stop-simulation", None)
    assert not app.simulation.running
    assert page.start.get_label() == "Start"
    assert not page.map.reported.get_visible()


def test_start_without_socket_directory_shows_why(app, window, tmp_path):
    app.simulation.feeder.path = str(tmp_path / "missing" / "nmea.sock")
    window.map_page.set_point(1.0, 2.0)
    window.map_page.start.emit("clicked")
    assert not app.simulation.running


def test_coordinates_dialog_validates(window):
    from mirage.dialogs import coordinates_dialog
    got = []
    dialog = coordinates_dialog(None, lambda *p: got.append(p))
    assert not dialog.get_response_enabled("confirm")
    entry = dialog.get_extra_child().get_first_child()
    entry.set_text("geo:48.1,11.6")
    assert dialog.get_response_enabled("confirm")
    dialog.emit("response", "confirm")
    assert got == [(48.1, 11.6)]


def test_saved_place_delete_and_undo(window):
    from mirage import places
    from mirage.places_page import PlacesPage
    window.places.add(places.place("Office", 1.0, 2.0))
    page = PlacesPage(window)
    window.nav.push(page)
    assert page.stack.get_visible_child_name() == "list"
    page._on_delete(None, 0)
    assert page.stack.get_visible_child_name() == "empty"
    page._on_undo(None, places.place("Office", 1.0, 2.0), 0)
    assert len(window.places.load().items) == 1
    page._on_activated(None, window.places.load().items[0])
    assert window.map_page.point() == (1.0, 2.0)
    assert window.nav.get_visible_page() is window.map_page


def test_setup_page_shows_the_command(window):
    from mirage import host_setup
    from mirage.setup_page import SetupPage
    page = SetupPage(window)
    window.nav.push(page)
    assert page.state_row.get_title().startswith("Set up")
    assert window.nav.get_visible_page().get_tag() == "setup"
    assert host_setup.CONF_PATH in host_setup.install_command()


def test_setup_file_is_written(window, tmp_path):
    from gi.repository import Gio
    from mirage import host_setup
    from mirage.setup_page import SetupPage
    page = SetupPage(window)

    class Dialog:
        def save_finish(self, _result):
            return Gio.File.new_for_path(str(tmp_path / "setup.sh"))
    page._on_saved(Dialog(), None, host_setup.install_script("x"))
    assert (tmp_path / "setup.sh").read_text() == host_setup.install_script("x")


def test_minimum_size(app):
    window = new_window(app)
    assert window.get_size_request() == (360, 294)
    window.destroy()


def test_menu_entries(app):
    window = new_window(app)
    model = window.menu_model()
    actions = [model.get_item_attribute_value(i, "action").unpack()
               for i in range(model.get_n_items())]
    assert actions == ["win.setup", "app.preferences",
                       "app.report-problem", "app.about"]
    assert app.lookup_action("report-problem") is not None
    window.destroy()


def test_about_dialog(app):
    dialog = app.about_dialog()
    assert dialog.get_application_name() == NAME
    assert REPO in dialog.get_issue_url()


def test_style_choice_is_saved(app):
    from mirage.preferences import PreferencesDialog
    window = new_window(app)
    dialog = PreferencesDialog(window)
    dialog._on_style("dark")
    assert app.settings_store.load().style == "dark"
    dialog.accuracy_row.set_selected(2)
    assert app.settings_store.load().accuracy == 50
    assert app.simulation.accuracy == 50
    window.destroy()


def test_support_link():
    assert SUPPORT_URL == "https://liberapay.com/suitably"
