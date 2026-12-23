"""Closed pages and dialogs are freed (#77): each is opened, closed as
the user does, and then nothing may hold it. What this does not show:
the memory of a phone, and the report dialog, which asks the keyring.
Needs a display."""
import gc
import os
import time
import weakref
from collections import Counter

import pytest

if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
    pytest.skip("needs a display", allow_module_level=True)

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from phosh_toolkit import closing  # noqa: E402

from ui import iterate  # noqa: E402

from mirage import gpx  # noqa: E402
from mirage.places import place  # noqa: E402

TIMES = 3
LINE = [(52.5, 13.4), (52.6, 13.5)]
SAVED = {"places": lambda w: w.places.load().items,
         "tracks": lambda w: w.tracks.list()}


def run_until(condition, seconds=10):
    end = time.monotonic() + seconds
    while not condition() and time.monotonic() < end:
        iterate()
        time.sleep(0.01)
    assert condition()


def wait(seconds):
    end = time.monotonic() + seconds
    run_until(lambda: time.monotonic() > end, seconds + 1)


def left(refs):
    """The types of what is still there after a while."""
    end = time.monotonic() + 5
    while any(ref() for ref in refs) and time.monotonic() < end:
        wait(0.05)
        gc.collect()
    return Counter(type(ref()).__name__ for ref in refs if ref() is not None)


@pytest.fixture
def filled(window):
    """The window with a place, a track and a chosen position."""
    window.places.add(place("Office", *LINE[0]))
    window.tracks.add(gpx.Track("Drive", [gpx.Point(*p) for p in LINE]))
    window.map_page.set_point(*LINE[0])
    return window


@pytest.mark.parametrize("name", ["places", "tracks", "setup"])
def test_a_closed_page_is_freed(filled, name):
    refs = []
    for _ in range(TIMES):
        filled.activate_action(f"win.{name}", None)
        page = filled.nav.get_visible_page()
        assert page.get_tag() == name
        refs.append(weakref.ref(page))
        filled.nav.pop()
        # Drawn until it slid out; its tag is taken until then.
        run_until(lambda: page.get_parent() is None)
        del page
    assert not left(refs)


def draw_and_save(window):
    window.map_page.start_drawing()
    for point in LINE:
        window.map_page.draw_bar.add(*point)
    window.map_page.draw_bar.save_route()


DIALOGS = {
    "coordinates": lambda w: w.activate_action("win.enter-coordinates", None),
    "place": lambda w: w.activate_action("win.save-place", None),
    "route": draw_and_save,
    "search": lambda w: w.activate_action("win.search", None),
    "preferences": lambda w: w.get_application().activate_action(
        "preferences", None),
    "whats-new": lambda w: w.get_application().activate_action(
        "whats-new", None),
    "about": lambda w: w.get_application().activate_action("about", None),
}


@pytest.mark.parametrize("name", DIALOGS)
def test_a_closed_dialog_is_freed(filled, name):
    refs = []
    for _ in range(TIMES):
        DIALOGS[name](filled)
        run_until(lambda: filled.get_visible_dialog() is not None)
        # libadwaita 1.5 forgets a close() that comes while it opens.
        wait(0.4)
        dialog = filled.get_visible_dialog()
        refs.append(weakref.ref(dialog))
        dialog.close()
        run_until(lambda: dialog.get_parent() is None)
        del dialog
    assert not left(refs)


@pytest.mark.parametrize("name, store", [
    ("coordinates", None), ("place", "places"), ("route", "tracks")])
def test_a_confirmed_dialog_still_does_its_job(filled, name, store):
    """The answer reads the entry of the dialog that is closing."""
    before = store and len(SAVED[store](filled))
    DIALOGS[name](filled)
    wait(0.4)
    dialog = filled.get_visible_dialog()
    entry = dialog.get_extra_child().get_first_child()
    entry.set_text("1.5, 2.5")
    # What Enter in the entry does.
    dialog.get_default_widget().activate()
    run_until(lambda: dialog.get_parent() is None)
    ref = weakref.ref(dialog)
    del dialog, entry
    assert not left([ref])
    if store:
        assert len(SAVED[store](filled)) == before + 1
    else:
        assert filled.map_page.point() == (1.5, 2.5)


@pytest.mark.parametrize("name", ["places", "tracks"])
def test_undo_after_the_page_is_closed(filled, monkeypatch, capfd, name):
    """The toast outlives the page it came from: Undo brings the item
    back and leaves the emptied page alone."""
    toasts = []
    monkeypatch.setattr(filled.toasts, "add_toast", toasts.append)
    filled.activate_action(f"win.{name}", None)
    page = filled.nav.get_visible_page()
    key = 0 if name == "places" else filled.tracks.list()[0][0]
    page._on_delete(None, key)
    assert not SAVED[name](filled)
    filled.nav.pop()
    run_until(lambda: closing.closed(page))
    toasts[0].emit("button-clicked")
    assert len(SAVED[name](filled)) == 1
    assert "Traceback" not in capfd.readouterr().err


def test_an_import_that_ends_after_the_page_is_closed(filled, capfd):
    """The file chooser answers late: the track is saved all the same."""
    filled.activate_action("win.tracks", None)
    page = filled.nav.get_visible_page()
    filled.nav.pop()
    run_until(lambda: closing.closed(page))
    data = gpx.write(gpx.Track("Late", [gpx.Point(*p) for p in LINE]))
    assert page.import_data(data.encode(), "Late") == 1
    assert len(filled.tracks.list()) == 2
    assert "Traceback" not in capfd.readouterr().err
