"""Names with "&" and "<" (#81) are shown as typed in the rows and in
the toasts: checked on the text the labels really draw, under Xvfb, not
on a phone. Needs a display."""
import os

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

# Invalid markup, valid markup and an entity: none may be interpreted.
NAMES = ["A & <B>", "<b>Bar</b>", "Q&amp;A"]
LINE = [gpx.Point(52.5, 13.4), gpx.Point(52.6, 13.5)]


def widgets(widget, kind):
    if isinstance(widget, kind):
        yield widget
    child = widget.get_first_child()
    while child is not None:
        yield from widgets(child, kind)
        child = child.get_next_sibling()


def texts(widget):
    return [label.get_text() for label in widgets(widget, Gtk.Label)]


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("kind", ["places", "tracks"])
def test_row_and_deleted_toast_show_the_name(window, kind, name):
    window.places.add(place(name, 52.5, 13.4))
    window.tracks.add(gpx.Track(name, LINE))
    window.activate_action(f"win.{kind}", None)
    iterate()
    row, = window.nav.get_visible_page()._rows
    assert name in texts(row)
    next(widgets(row, Gtk.Button)).emit("clicked")
    iterate()
    assert f"“{name}” deleted" in texts(window.toasts)


@pytest.mark.parametrize("name", NAMES)
def test_saved_toast_shows_the_name(window, name):
    window.map_page.set_point(52.5, 13.4)
    window.activate_action("win.save-place", None)
    iterate()
    dialog = window.get_visible_dialog()
    next(widgets(dialog.get_extra_child(), Gtk.Entry)).set_text(name)
    dialog.emit("response", "confirm")
    iterate()
    assert f"“{name}” saved" in texts(window.toasts)
