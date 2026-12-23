"""What's New after an update: when the toast comes and what its button
opens. Which notes count as missed is tested in phosh-toolkit. Needs a
display."""
import json
import os

import pytest

if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
    pytest.skip("needs a display", allow_module_level=True)

from ui import iterate  # noqa: E402

from mirage import APP_ID  # noqa: E402
from mirage.main import SOURCE_METAINFO  # noqa: E402

OLD = "0.9.0"


@pytest.fixture
def seen(tmp_path):
    """The file in the app's data directory (XDG_DATA_HOME of this
    test), as a user has it who last ran OLD."""
    path = tmp_path / "xdg_data_home" / APP_ID / "whats-new.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(
        {"version": 1, "account": {"version": OLD, "entries": []}}))
    return path


@pytest.fixture
def start(app):
    """start(): what a new process does with What's New. The application
    itself stays, a second one cannot have its name on the bus."""
    from phosh_toolkit import whats_new
    saved = app.whats_new

    def new_start():
        app.whats_new = whats_new.install(app, source=SOURCE_METAINFO)
    yield new_start
    app.whats_new = saved


@pytest.fixture
def toasts(window, monkeypatch):
    shown = []
    monkeypatch.setattr(window.toasts, "add_toast", shown.append)
    return shown


def last_version(path):
    return json.loads(path.read_text())["account"]["version"]


def test_one_toast_after_an_update_and_none_on_the_next_start(
        app, seen, start, toasts):
    start()
    app.activate()
    assert [t.get_action_name() for t in toasts] == ["app.whats-new"]
    assert last_version(seen) != OLD
    app.activate()          # opened again while it runs
    start()
    app.activate()
    assert len(toasts) == 1


def test_the_first_window_of_a_start_shows_the_toast(app, seen, start,
                                                     monkeypatch, tmp_path):
    """The branch of do_activate that makes the window."""
    from gi.repository import Adw

    from mirage import host_setup, settings
    monkeypatch.setattr(host_setup, "SOCKET_DIR", str(tmp_path))
    app.settings_store = settings.Store()
    app.simulation.feeder.path = str(tmp_path / "nmea.sock")
    shown = []
    monkeypatch.setattr(Adw.ToastOverlay, "add_toast",
                        lambda _overlay, toast: shown.append(toast))
    start()
    assert app.props.active_window is None
    app.activate()
    window = app.props.active_window
    assert [t.get_action_name() for t in shown] == ["app.whats-new"]
    app.simulation.close()
    window.destroy()


def test_no_toast_on_a_fresh_install(app, start, toasts):
    start()
    app.activate()
    assert toasts == []


def test_whats_new_opens_the_notes_over_the_window(app, seen, start, window):
    start()
    app.activate_action("whats-new", None)
    iterate()
    dialog = window.get_visible_dialog()
    assert dialog.get_title() == "What's New"
    dialog.force_close()
    iterate()
