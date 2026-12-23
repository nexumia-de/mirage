"""Helpers of the tests that drive the real widgets."""
import gc
import time
from collections import Counter

from gi.repository import GLib

LINE = [(52.5, 13.4), (52.6, 13.5)]


def iterate(times=20):
    ctx = GLib.MainContext.default()
    for _ in range(times):
        while ctx.pending():
            ctx.iteration(False)


def new_window(app):
    from mirage.window import Window
    return Window(app, app.settings_store)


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


def draw_and_save(window):
    window.map_page.start_drawing()
    for point in LINE:
        window.map_page.draw_bar.add(*point)
    window.map_page.draw_bar.save_route()


# How each dialog opens over a window that has a position.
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
