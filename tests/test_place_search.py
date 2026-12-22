"""Place search from the map, through the real window and the toolkit's
dialog, with a stand-in for Nominatim (docs/place-search.md)."""
import json
import os
from pathlib import Path

import pytest

if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
    pytest.skip("needs a display", allow_module_level=True)

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from ui import iterate  # noqa: E402

from mirage import gpx  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FREIBURG = (47.99609, 7.8494)


@pytest.fixture
def search(window, monkeypatch):
    """Opens the dialog, searches and picks the only result."""
    from phosh_toolkit.geocode import Result
    from phosh_toolkit.testing import run_until

    from mirage import geocoder
    monkeypatch.setattr(geocoder.GEOCODER, "search", lambda query: [
        Result(query, "Germany", *FREIBURG)])

    def run():
        assert window.activate_action("win.search", None)
        iterate()
        dialog = window.get_visible_dialog()
        dialog.entry.set_text("Freiburg")
        dialog.entry.emit("activate")
        run_until(
            lambda: dialog.stack.get_visible_child_name() == "results")
        dialog.results.emit("row-activated",
                            dialog.results.get_row_at_index(0))
        iterate()
    return run


def centre(page):
    viewport = page.map.viewport
    return (pytest.approx(viewport.get_latitude(), abs=0.01),
            pytest.approx(viewport.get_longitude(), abs=0.01))


def track():
    return gpx.Track("Way", [gpx.Point(52.5, 13.4), gpx.Point(52.6, 13.4)])


def test_a_result_becomes_the_position(window, search):
    page = window.map_page
    search()
    assert page.point() == FREIBURG
    assert FREIBURG == centre(page)
    assert window.settings_store.load().latitude == FREIBURG[0]
    assert page.start.get_sensitive()


def test_a_running_simulation_moves_there(app, window, search):
    page = window.map_page
    page.map.emit("picked", 52.5, 13.4)
    page.start.emit("clicked")
    search()
    assert app.simulation.running
    assert app.simulation.point == FREIBURG


def test_drawing_keeps_its_points(window, search):
    page = window.map_page
    page.start_drawing()
    page.map.emit("picked", 48.0, 7.8)
    search()
    assert page.mode == "draw"
    assert page.point() is None
    assert FREIBURG == centre(page)
    # The point drawn before the search is still the first of two.
    page.map.emit("picked", 47.9, 7.8)
    assert page.status.get_label().startswith("2 points")


def test_a_track_stays_selected(window, search):
    page = window.map_page
    page.select_track(None, track())
    search()
    assert page.mode == "track"
    assert page.point() is None
    assert FREIBURG == centre(page)


def test_a_search_from_another_page_returns_to_the_map(window, search):
    window.activate_action("win.places", None)
    search()
    assert window.nav.get_visible_page() is window.map_page
    assert window.map_page.point() == FREIBURG


def test_one_dialog_at_a_time(window):
    window.activate_action("win.search", None)
    first = window.get_visible_dialog()
    window.activate_action("win.search", None)
    assert window.get_visible_dialog() is first
    assert window.get_dialogs().get_n_items() == 1


def test_the_button_is_large_and_named():
    from mirage.map_search import search_button
    button = search_button()
    assert button.get_action_name() == "win.search"
    assert button.get_tooltip_text() == "Search Places"
    assert button.get_size_request() == (48, 48)


def test_the_switch_file_names_the_built_in_server():
    from phosh_toolkit import services

    from mirage.geocoder import SWITCH
    data = json.loads((ROOT / "data" / "services.json").read_text())
    assert services.parse(data, SWITCH.defaults) == SWITCH.defaults
