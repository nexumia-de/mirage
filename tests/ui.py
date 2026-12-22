"""Helpers of the tests that drive the real widgets."""
from gi.repository import GLib


def iterate(times=20):
    ctx = GLib.MainContext.default()
    for _ in range(times):
        while ctx.pending():
            ctx.iteration(False)


def new_window(app):
    from mirage.window import Window
    return Window(app, app.settings_store)
