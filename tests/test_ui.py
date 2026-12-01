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


def test_start_page(app):
    window = new_window(app)
    window.present()
    iterate()
    page = window.nav.get_visible_page()
    assert page.get_tag() == "start"
    assert window.nav.get_navigation_stack().get_n_items() == 1
    window.destroy()


def test_minimum_size(app):
    window = new_window(app)
    assert window.get_size_request() == (360, 294)
    window.destroy()


def test_menu_entries(app):
    window = new_window(app)
    model = window.menu_model()
    actions = [model.get_item_attribute_value(i, "action").unpack()
               for i in range(model.get_n_items())]
    assert actions == ["app.preferences", "app.report-problem", "app.about"]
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
    window.destroy()


def test_support_link():
    assert SUPPORT_URL == "https://liberapay.com/suitably"
