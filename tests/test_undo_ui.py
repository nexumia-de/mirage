"""Undo and an import that end after their page was closed and opened
again (#79): the page that is open now shows the change, and Delete
removes the place it stands next to. Drives the real buttons under
Xvfb, not a phone. Needs a display."""
import os
import time

import pytest

if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
    pytest.skip("needs a display", allow_module_level=True)

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk  # noqa: E402
from ui import iterate  # noqa: E402

from mirage import gpx  # noqa: E402
from mirage.places import place  # noqa: E402

LINE = [gpx.Point(52.5, 13.4), gpx.Point(52.6, 13.5)]
IMPORT = b"""<gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1">
<wpt lat="1" lon="2"><name>C</name></wpt>
<trk><name>C</name><trkseg><trkpt lat="1" lon="2"/>
<trkpt lat="1.1" lon="2"/></trkseg></trk></gpx>"""
SAVED = {"places": lambda w: [p["name"] for p in w.places.load().items],
         "tracks": lambda w: [track.name for _, track in w.tracks.list()]}


@pytest.fixture
def toasts(window, monkeypatch):
    """The window has A and B in both lists; its toasts end up here."""
    for name in "AB":
        window.places.add(place(name, 52.5, 13.4))
        window.tracks.add(gpx.Track(name, LINE))
    shown = []
    monkeypatch.setattr(window.toasts, "add_toast", shown.append)
    return shown


def open_page(window, name):
    window.activate_action(f"win.{name}", None)
    page = window.nav.get_visible_page()
    assert page.get_tag() == name
    return page


def close_page(window, page):
    window.nav.pop()
    # Drawn until it slid out; its tag is taken until then.
    end = time.monotonic() + 10
    while page.get_parent() is not None and time.monotonic() < end:
        iterate()
        time.sleep(0.01)
    assert page.get_parent() is None


def titles(page):
    return [row.get_title() for row in page._rows]


def delete(page, title):
    """Taps Delete in the row of `title`."""
    def button(widget):
        if isinstance(widget, Gtk.Button):
            return widget
        child = widget.get_first_child()
        while child is not None:
            if found := button(child):
                return found
            child = child.get_next_sibling()
        return None
    row, = (row for row in page._rows if row.get_title() == title)
    button(row).emit("clicked")


@pytest.mark.parametrize("name", ["places", "tracks"])
def test_undo_after_the_page_was_opened_again(window, toasts, name):
    page = open_page(window, name)
    delete(page, "A")
    close_page(window, page)
    page = open_page(window, name)
    assert titles(page) == ["B"]
    toasts[0].emit("button-clicked")
    assert titles(page) == ["A", "B"]
    delete(page, "B")
    assert toasts[1].get_title() == "“B” deleted"
    assert SAVED[name](window) == titles(page) == ["A"]


@pytest.mark.parametrize("name", ["places", "tracks"])
def test_import_that_ends_on_another_page(window, toasts, name):
    """The file chooser answers late; the file has a track and a place."""
    old = open_page(window, "tracks")
    close_page(window, old)
    page = open_page(window, name)
    old.import_data(IMPORT, "late")
    assert SAVED[name](window) == titles(page) == ["A", "B", "C"]


def test_delete_removes_the_place_of_its_row(window, toasts):
    """The saved places changed without the page (a second window)."""
    page = open_page(window, "places")
    window.places.add(place("New", 1.0, 2.0), 0)
    delete(page, "B")
    assert toasts[0].get_title() == "“B” deleted"
    assert SAVED["places"](window) == titles(page) == ["New", "A"]
    toasts[0].emit("button-clicked")
    assert SAVED["places"](window) == titles(page) == ["New", "A", "B"]


def test_delete_of_a_place_that_is_already_gone(window, toasts):
    page = open_page(window, "places")
    window.places.remove(place("A", 52.5, 13.4), 0)
    delete(page, "A")
    assert not toasts
    assert SAVED["places"](window) == titles(page) == ["B"]
