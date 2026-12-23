"""Closed windows are freed while the app runs on because it simulates
(#83): each is opened as the app does, closed as the user does, and then
nothing may hold it or the app's widgets in it. What this does not show:
the memory of a phone, and a real location portal (a stand-in notes who
listens). Needs a display. Pages and dialogs: test_closed_pages_ui.py."""
import os

import pytest

if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
    pytest.skip("needs a display", allow_module_level=True)

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk  # noqa: E402
from phosh_toolkit import closing, location  # noqa: E402

from ui import (DIALOGS, LINE, iterate, left, new_window,  # noqa: E402
                run_until, wait)

from mirage import gpx, routing  # noqa: E402
from mirage.places import place  # noqa: E402
from mirage.playback import Playback  # noqa: E402

TIMES = 3


def inside(widget):
    """`widget` and all widgets in it."""
    found = [widget]
    for parent in found:        # grows
        child = parent.get_first_child()
        while child is not None:
            found.append(child)
            child = child.get_next_sibling()
    return found


def parts(window):
    """Weak references to `window` and the app's own widgets in it. To
    the widgets, not their Python objects, which may go earlier."""
    return [w.weak_ref() for w in inside(window)
            if type(w).__module__.startswith("mirage.")]


def open_window(app):
    """As do_activate(): a window over the simulation that runs."""
    window = new_window(app)
    window.present()
    run_until(window.get_mapped)
    if app.simulation.running:
        window.map_page.resume()
    iterate()
    return window


def close_window(window):
    """As the user does: the first time only an open dialog closes."""
    window.close()
    if window.get_mapped():
        wait(0.4)       # the dialog slides out
        window.close()
    assert not window.get_mapped()


class FakeLocation(location.Location):
    """The watch of what apps get, without the location portal."""
    made = []

    def __init__(self, distance_m):
        super().__init__(distance_m)
        self.started = False
        self.made.append(self)

    def start(self, _window):
        self.started = True

    def stop(self):
        self.started = False


@pytest.fixture
def background(app, window, monkeypatch):
    """The app simulates a position and has no window."""
    monkeypatch.setattr(FakeLocation, "made", [])
    monkeypatch.setattr(location, "Location", FakeLocation)
    window.close()
    iterate()
    app.simulation.start(*LINE[0])
    return app


def drawing(window):
    window.map_page.start_drawing()
    for point in LINE:
        window.map_page.draw_bar.add(*point)


def on_a_page(name):
    def use(window):
        window.activate_action(f"win.{name}", None)
        wait(0.4)       # it slides in
    return use


def under_a_dialog(name):
    def use(window):
        DIALOGS[name](window)
        wait(0.4)
    return use


USES = {
    "map": lambda w: None,
    "drawing": drawing,
    "places": on_a_page("places"),
    "tracks": on_a_page("tracks"),
    "setup": on_a_page("setup"),
    "coordinates": under_a_dialog("coordinates"),
    "search": under_a_dialog("search"),
    "preferences": under_a_dialog("preferences"),
    "whats-new": under_a_dialog("whats-new"),
}


@pytest.mark.parametrize("use", USES)
def test_closed_windows_are_freed(background, use):
    refs = []
    for _ in range(TIMES):
        window = open_window(background)
        window.places.add(place("Office", *LINE[0]))
        USES[use](window)
        found = parts(window)
        assert len(found) > 3       # the window, map page, map and bars
        refs += found
        close_window(window)
        del window
    assert not left(refs)
    assert background.simulation.running
    assert len(FakeLocation.made) == TIMES
    assert not any(watch.started for watch in FakeLocation.made)


@pytest.mark.parametrize("name", ["coordinates", "search", "preferences"])
def test_a_window_destroyed_under_its_dialog_is_freed(background, name):
    window = open_window(background)
    under_a_dialog(name)(window)
    dialog = window.get_visible_dialog()
    refs = [*parts(window), dialog.weak_ref()]
    window.destroy()
    del window, dialog
    assert not left(refs)


def test_a_closed_window_with_a_track_is_freed(background):
    track = gpx.Track("Drive", [gpx.Point(*p) for p in LINE])
    background.simulation.play(Playback(track, speed=10))
    window = open_window(background)
    assert window.map_page.mode == "track"
    refs = parts(window)
    window.close()
    del window
    assert not left(refs)
    assert background.simulation.playback.track is track


def test_a_simulation_runs_on_without_its_closed_window(background, capfd):
    """What the simulation and a late portal answer say reaches nobody."""
    window = open_window(background)
    page = window.map_page
    watch, = FakeLocation.made
    window.close()
    # At once, before the window is emptied, and afterwards.
    for _ in range(2):
        background.simulation.move(1.5, 2.5)
        background.simulation.emit("tick")
        watch.emit("changed", 1.5, 2.5, 5.0)
        watch.emit("failed", "late")
        assert page.reported is None and page.reported_error is None
        run_until(lambda: closing.closed(window))
    assert background.simulation.running
    assert "Traceback" not in capfd.readouterr().err


def test_answers_for_a_window_that_is_gone(background, monkeypatch, capfd):
    """An import is saved, the way along roads and a message are not
    shown; none of them fails."""
    routes = []
    monkeypatch.setattr("mirage.draw_bar.tasks.run",
                        lambda _work, done, *_args: routes.append(done))
    window = open_window(background)
    window.activate_action("win.tracks", None)
    tracks = window.nav.get_visible_page()
    drawing(window)
    window.map_page.draw_bar.follow_roads(routing.PROFILES[0][0])
    window.close()
    run_until(lambda: closing.closed(window))
    data = gpx.write(gpx.Track("Late", [gpx.Point(*p) for p in LINE]))
    assert tracks.import_data(data.encode(), "Late") == 1
    assert [t.name for _, t in window.tracks.list()] == ["Late"]
    routes[0](None, OSError("late"))
    window.toast("Late")
    refs = [window.weak_ref()]
    del window, tracks
    routes.clear()
    assert not left(refs)
    assert "Traceback" not in capfd.readouterr().err


def test_a_hidden_window_stays_whole(background):
    """Only closing empties it."""
    window = open_window(background)
    window.set_visible(False)
    wait(0.2)
    window.present()
    run_until(window.get_mapped)
    assert not closing.closed(window)
    background.simulation.stop()
    iterate()
    assert window.map_page.start.get_label() == "Start"
    window.close()


def click(widget, name):
    """The button in `widget` with this label or tooltip."""
    button, = [w for w in inside(widget) if isinstance(w, Gtk.Button)
               and name in (w.get_label(), w.get_tooltip_text())]
    button.emit("clicked")


def test_the_widgets_that_do_not_hold_their_bar_still_call_it(window):
    page = window.map_page
    page.start_drawing()
    for controller in list(page.map.map.observe_controllers()):
        if isinstance(controller, Gtk.GestureClick):
            controller.emit("pressed", 1, 50, 50)
            controller.emit("released", 1, 50, 50)
    assert len(page.draw_bar.points) == 1
    click(page.draw_bar, "Cancel")
    assert page.mode == "point"
    page.select_track(None, gpx.Track("Drive", [gpx.Point(*p) for p in LINE]))
    bar = page.playback_bar
    loop = window.settings.loop
    bar.loop.emit("clicked")
    assert window.settings.loop is not loop
    click(bar, "Close Track")
    assert page.mode == "point"
