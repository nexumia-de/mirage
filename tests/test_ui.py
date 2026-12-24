"""The window, preferences and About dialog through the real widgets.
Needs a display (CI runs pytest under xvfb-run)."""
import os
from pathlib import Path

import pytest

if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
    pytest.skip("needs a display", allow_module_level=True)

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib  # noqa: E402

from ui import iterate, new_window  # noqa: E402

from mirage import NAME, REPO, SUPPORT_URL, VERSION  # noqa: E402


def test_map_page_is_the_root(window):
    page = window.nav.get_visible_page()
    assert page.get_tag() == "map"
    assert window.nav.get_navigation_stack().get_n_items() == 1
    assert not window.map_page.start.get_sensitive()
    assert not window.lookup_action("save-place").get_enabled()


def test_bottom_bar_buttons_are_plain_and_tall(window):
    page = window.map_page
    buttons = [page.start, page.draw_bar.save, page.playback_bar.play]
    for button in buttons:
        assert not button.has_css_class("pill")
        assert button.has_css_class("mirage-bar-button")
    style = (Path(__file__).parent.parent / "mirage" / "style.css").read_text()
    assert ".mirage-bar-button {\n  min-height: 48px;" in style
    assert page.status.has_css_class("dimmed")


def test_banner_when_host_setup_missing(app, tmp_path, monkeypatch):
    from mirage import host_setup
    monkeypatch.setattr(host_setup, "SOCKET_DIR", str(tmp_path / "missing"))
    window = new_window(app)
    assert window.map_page.banner.get_revealed()
    window.destroy()


def test_pick_start_move_stop(app, window, monkeypatch):
    page = window.map_page
    page.map.emit("picked", 52.5, 13.4)
    assert app.settings_store.load().latitude == 52.5
    assert page.start.get_sensitive() and page.start.get_label() == "Start"
    page.start.emit("clicked")
    assert app.simulation.running
    assert page.start.get_label() == "Stop"
    assert page.status.get_label().startswith("Simulating 52.50000, 13.40000")
    page.map.emit("picked", 48.1, 11.6)
    assert app.simulation.feeder.fix.latitude == 48.1
    page._on_reported(None, 48.1, 11.6, 3.0)
    assert "apps receive 48.10000, 11.60000 (±3 m)" in page.status.get_label()
    # Issue #50: a failed check is a toast, not text in the status line.
    toasts = []
    monkeypatch.setattr(window, "toast", toasts.append)
    page._on_reported_failed(None, "portal said no")
    page._on_reported_failed(None, "portal said no")
    assert toasts == ["Cannot check which position apps receive"]
    assert "portal said no" not in page.status.get_label()
    assert "GeoClue" not in page.status.get_label()
    app.activate_action("stop-simulation", None)
    assert not app.simulation.running
    assert page.start.get_label() == "Start"
    assert page.status.get_label().startswith("Not simulated · 48.10000")
    assert not page.map.reported.get_visible()


def test_stop_tells_that_open_apps_keep_the_last_position(app, window):
    import socket
    page = window.map_page
    page.set_point(52.5, 13.4)
    page.start.emit("clicked")
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.connect(app.simulation.feeder.path)
    ctx = GLib.MainContext.default()
    deadline = GLib.get_monotonic_time() + 3_000_000
    while (not app.simulation.readers
           and GLib.get_monotonic_time() < deadline):
        ctx.iteration(False)
    assert app.simulation.readers == 1
    page.start.emit("clicked")
    iterate()
    assert not app.simulation.running
    assert "keep the last position until you close them" in \
        page.status.get_label()
    page.start.emit("clicked")
    assert app.simulation.running and app.simulation.readers == 1
    client.close()


def settle(condition, seconds=3):
    """Runs the main loop until `condition` holds (layout needs frames)."""
    ctx = GLib.MainContext.default()
    deadline = GLib.get_monotonic_time() + seconds * 1_000_000
    while not condition() and GLib.get_monotonic_time() < deadline:
        if not ctx.iteration(False):
            GLib.usleep(1000)
    return condition()


def test_a_wrapped_status_line_does_not_cut_off_the_bar(window, monkeypatch):
    """#58: the buttons keep their height at 360 px under a long line,
    also after the width changed and when the line gets longer still."""
    from gi.repository import Gtk
    page = window.map_page
    bars, status = page.bars, page.status

    def fits():
        box = bars.get_parent()
        needed = box.measure(Gtk.Orientation.VERTICAL, box.get_width())[0]
        found, bounds = bars.compute_bounds(window)
        return (box.get_height() >= needed and found
                and bounds.get_y() + bounds.get_height() <= window.get_height())

    def lines():
        return status.get_layout().get_line_count()

    note = (" · location apps that are open keep the last position"
            " until you close them")
    monkeypatch.setattr(page, "open_apps_note", lambda: note)
    window.set_default_size(360, 720)
    assert settle(lambda: 0 < window.get_width() <= 360)
    page.set_point(52.51628, 13.37771)
    assert settle(lambda: lines() > 1 and fits())
    window.set_default_size(900, 720)
    assert settle(lambda: window.get_width() > 600 and fits())
    window.set_default_size(360, 720)
    assert settle(lambda: window.get_width() <= 360 and lines() > 1 and fits())
    before = lines()
    status.set_label(status.get_label() + note * 2)
    assert settle(lambda: lines() > before and fits())


def test_start_without_socket_directory_shows_why(app, window, tmp_path):
    app.simulation.feeder.path = str(tmp_path / "missing" / "nmea.sock")
    window.map_page.set_point(1.0, 2.0)
    window.map_page.start.emit("clicked")
    assert not app.simulation.running


def test_start_and_play_show_why_the_socket_failed(app, window, monkeypatch):
    """#42: Feeder.open() raising OSError (a stale socket of another user)
    makes a toast on Start and on Play, as a GLib.Error does."""
    from mirage import gpx
    from mirage.playback import Playback

    def refuse():
        raise PermissionError(13, "Permission denied", app.simulation.feeder.path)
    monkeypatch.setattr(app.simulation.feeder, "_remove_stale_socket", refuse)
    toasts = []
    monkeypatch.setattr(window, "toast", toasts.append)
    page = window.map_page
    page.set_point(1.0, 2.0)
    page.start.emit("clicked")
    assert not app.simulation.running
    assert toasts == ["Can't create the location socket: Permission denied"]
    bar = page.playback_bar
    monkeypatch.setattr(bar, "new_playback", lambda: Playback(gpx.Track("t", [
        gpx.Point(1.0, 2.0), gpx.Point(1.001, 2.0)]), speed=10))
    bar.play.emit("clicked")
    assert not app.simulation.running and bar.playback is None
    assert toasts[1:] == ["Can't create the location socket: Permission denied"]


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
    assert page.headline.title == "Ready"
    assert window.nav.get_visible_page().get_tag() == "setup"
    assert host_setup.CONF_PATH in host_setup.install_command()


def test_setup_page_leads_with_the_state(window, tmp_path, monkeypatch):
    """Issue #51: the state is the headline; once ready the steps fold
    away behind Set Up Again; the switch has a group of its own."""
    from gi.repository import Adw
    from mirage import host_setup
    from mirage.setup_page import SetupPage
    page = SetupPage(window)
    assert page.headline.line == \
        "Apps receive the simulated position while you simulate one"
    intro, options, steps = page.step_groups
    assert not any(group.get_visible() for group in page.step_groups)
    assert page.again_group.get_visible()
    page._show_steps(True)
    assert all(group.get_visible() for group in page.step_groups)
    assert not page.again_group.get_visible()
    assert page.exclusive.get_parent() is not None
    assert isinstance(page.exclusive, Adw.SwitchRow)

    monkeypatch.setattr(host_setup, "SOCKET_DIR", str(tmp_path / "missing"))
    page = SetupPage(window)
    assert page.headline.title == "Not Set Up"
    assert all(group.get_visible() for group in page.step_groups)
    assert not page.again_group.get_visible()


def test_check_again_updates_the_headline(window, tmp_path, monkeypatch):
    from mirage import host_setup
    from mirage.setup_page import SetupPage
    page = SetupPage(window)
    assert page.headline.title == "Ready"
    monkeypatch.setattr(host_setup, "SOCKET_DIR", str(tmp_path / "missing"))
    again = page.headline.get_last_child()
    assert again.get_label() == "Check Again"
    again.emit("clicked")
    assert page.headline.title == "Not Set Up"
    assert "steps below" in page.headline.line
    assert not page.again_group.get_visible()


def test_a_long_folder_never_widens_the_setup_page(window, monkeypatch):
    """Issue #85: the path in the headline's line wraps anywhere."""
    from gi.repository import Gtk
    from mirage import host_setup, setup_page
    state = host_setup.State.NOT_WRITABLE
    monkeypatch.setitem(setup_page.STATE_LOOKS, state, (
        *setup_page.STATE_LOOKS[state][:3],
        f"/var/lib/{'mirage' * 20} belongs to another user"))
    monkeypatch.setattr(window.map_page, "check_setup", lambda: state)
    page = setup_page.SetupPage(window)
    minimum, *_ = page.measure(Gtk.Orientation.HORIZONTAL, -1)
    assert minimum <= 360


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
                       "app.report-problem", "app.whats-new", "app.about"]
    assert app.lookup_action("report-problem") is not None
    window.destroy()


def test_about_dialog(app):
    dialog = app.about_dialog()
    assert dialog.get_application_name() == NAME
    assert REPO in dialog.get_issue_url()
    assert dialog.get_release_notes_version() == VERSION
    assert dialog.get_release_notes().startswith("<")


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


def test_gpsd_switch_is_saved(app):
    from mirage.preferences import PreferencesDialog
    window = new_window(app)
    dialog = PreferencesDialog(window)
    assert dialog.gpsd_row.get_active()
    assert "port 2947" in dialog.gpsd_row.get_subtitle()
    dialog.gpsd_row.set_active(False)
    assert app.settings_store.load().gpsd is False
    assert not app.simulation.gpsd_enabled and not app.simulation.gpsd.serving
    dialog.gpsd_row.set_active(True)
    assert app.settings_store.load().gpsd is True
    assert app.simulation.gpsd.serving
    window.destroy()


def test_gpsd_port_in_use_until_it_is_free(app):
    """Preferences says when a real gpsd holds the port, and takes the
    port when opened after that gpsd has stopped."""
    import socket

    from mirage.preferences import PreferencesDialog
    window = new_window(app)
    simulation = app.simulation
    simulation.gpsd.close()
    with socket.create_server(("127.0.0.1", 0)) as other:
        simulation.gpsd.port = other.getsockname()[1]
        dialog = PreferencesDialog(window)
        assert "in use" in dialog.gpsd_row.get_subtitle()
        assert not simulation.gpsd.serving
    dialog = PreferencesDialog(window)
    assert "in use" not in dialog.gpsd_row.get_subtitle()
    assert simulation.gpsd.serving and simulation.gpsd_error is None
    window.destroy()


def test_support_link():
    assert SUPPORT_URL == "https://liberapay.com/suitably"


TRACK_GPX = b"""<gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1">
<wpt lat="52.6" lon="13.5"><name>Depot</name></wpt>
<trk><name>Drive</name><trkseg>
<trkpt lat="52.0" lon="13.0"><time>2026-12-04T10:00:00Z</time></trkpt>
<trkpt lat="52.01" lon="13.0"><time>2026-12-04T10:01:40Z</time></trkpt>
</trkseg></trk></gpx>"""


def test_import_play_pause_seek_and_stop(app, window):
    from mirage.tracks_page import TracksPage
    page = TracksPage(window)
    window.nav.push(page)
    assert page.import_data(TRACK_GPX, "drive") == 1
    assert [p["name"] for p in window.places.load().items] == ["Depot"]
    (track_id, track), = window.tracks.list()
    page._on_activated(None, track_id, track)
    map_page = window.map_page
    bar = map_page.playback_bar
    assert map_page.mode == "track"
    assert window.nav.get_visible_page() is map_page
    assert bar.speed.get_selected_item().get_string() == "Real Time"
    assert bar.time.get_label() == "0:00 / 1:40"

    bar.play.emit("clicked")
    assert app.simulation.playback is bar.playback
    assert bar.play.get_label() == "Pause"
    fix = app.simulation.feeder.source()          # one second
    assert fix.speed == pytest.approx(11.1, abs=0.1)
    bar.speed.set_selected(3)                     # real time x10
    assert bar.playback.multiplier == 10
    bar.scale.set_value(0.5)
    assert bar.playback.position == pytest.approx(50)
    bar.play.emit("clicked")
    assert bar.playback.paused and bar.play.get_label() == "Resume"
    bar.stop.emit("clicked")
    assert not app.simulation.running
    assert bar.play.get_label() == "Play"
    assert app.settings_store.load().speed == 3
    map_page.close_track()
    assert map_page.mode == "point"


def test_draw_a_route_and_play_it_at_a_set_speed(app, window, monkeypatch):
    import mirage.dialogs as dialogs
    map_page = window.map_page
    map_page.start_drawing()
    assert not map_page.draw_bar.save.get_sensitive()
    for lat in (52.0, 52.001, 52.002):
        map_page.map.emit("picked", lat, 13.0)
    map_page.draw_bar.undo.emit("clicked")
    assert map_page.draw_bar.points == [(52.0, 13.0), (52.001, 13.0)]
    assert map_page.draw_bar.save.get_sensitive()

    class Shown:
        def present(self, _parent):
            pass
    monkeypatch.setattr(dialogs, "route_name_dialog",
                        lambda on_name: (on_name("Test route"), Shown())[1])
    map_page.draw_bar.save.emit("clicked")
    assert map_page.mode == "track"
    assert [t.name for _, t in window.tracks.list()] == ["Test route"]
    bar = map_page.playback_bar
    assert bar.speed.get_selected_item().get_string() == "50 km/h"
    bar.play.emit("clicked")
    assert app.simulation.feeder.source().speed == pytest.approx(50 / 3.6)
    app.simulation.stop()


@pytest.fixture
def drawing(window, monkeypatch):
    """The draw bar with three points and a stand-in routing service."""
    import osrm_server
    from mirage import routing
    monkeypatch.setattr(routing, "MIN_INTERVAL_S", 0)
    with osrm_server.serve() as osrm:
        bar = window.map_page.draw_bar
        bar.router = routing.Router(server=osrm.url)
        window.map_page.start_drawing()
        assert not bar.follow.get_sensitive()
        for lat, lon in ((52.0, 13.0), (52.01, 13.01), (52.02, 13.0)):
            window.map_page.map.emit("picked", lat, lon)
        yield bar, osrm
        window.map_page.stop_drawing()


def _follow(bar, profile):
    from phosh_toolkit.testing import run_until
    bar.activate_action("draw.follow-roads", GLib.Variant("s", profile))
    run_until(lambda: bar._pending is None)


def test_follow_roads_and_save(window, drawing, monkeypatch):
    import mirage.dialogs as dialogs
    bar, osrm = drawing
    status = window.map_page.status
    assert not osrm.requests                    # nothing is sent unasked
    assert bar.follow.get_sensitive() and not bar.straight.get_enabled()
    osrm.gate.clear()
    bar.activate_action("draw.follow-roads", GLib.Variant("s", "bike"))
    assert status.get_label() == "Looking for the way along roads…"
    assert not bar.save.get_sensitive()
    assert not bar.follow_action.get_enabled() and bar.straight.get_enabled()
    osrm.gate.set()
    from phosh_toolkit.testing import run_until
    run_until(lambda: bar._pending is None)
    assert status.get_label() == ("4.3 km along roads by bike\nRoutes by "
                                  "FOSSGIS from OpenStreetMap data")
    assert len(window.map_page.map.path.get_nodes()) == 5
    assert bar.save.get_sensitive() and bar.straight.get_enabled()

    class Shown:
        def present(self, _parent):
            pass
    monkeypatch.setattr(dialogs, "route_name_dialog",
                        lambda on_name: (on_name("Roads"), Shown())[1])
    bar.save.emit("clicked")
    (_track_id, track), = window.tracks.list()
    assert [(p.latitude, p.longitude) for p in track.points] == [
        (52.0, 13.0), (52.0, 13.01), (52.01, 13.01), (52.01, 13.0),
        (52.02, 13.0)]
    assert window.map_page.mode == "track" and len(osrm.requests) == 1


def test_the_follow_roads_menu_fits_a_phone(window, drawing):
    """GTK closes a menu wider than the 360 px screen at once."""
    from gi.repository import Gtk
    from phosh_toolkit.testing import run_until
    bar, _osrm = drawing
    popover = bar.follow.get_popover()
    popover.set_autohide(False)         # no window manager gives it focus
    bar.follow.popup()
    run_until(lambda: popover.get_width() > 0 or not popover.get_visible())
    width = popover.measure(Gtk.Orientation.HORIZONTAL, -1)[1]
    bar.follow.popdown()
    assert 0 < width < 340


def test_changed_points_go_back_to_straight_lines(window, drawing):
    bar, osrm = drawing
    _follow(bar, "car")
    window.map_page.map.emit("picked", 52.03, 13.0)
    assert bar.route is None and len(bar.path()) == 4
    assert window.map_page.status.get_label() == (
        "4 points · back to straight lines")
    window.map_page.map.emit("picked", 52.04, 13.0)
    assert window.map_page.status.get_label() == "5 points · tap to add more"
    _follow(bar, "foot")
    assert "on foot" in window.map_page.status.get_label()
    bar.activate_action("draw.straight-lines", None)
    assert bar.path() == bar.points
    assert window.map_page.status.get_label() == "5 points · tap to add more"
    assert len(osrm.requests) == 2


def test_straight_lines_cancels_a_waiting_request(window, drawing):
    bar, osrm = drawing
    osrm.gate.clear()
    bar.activate_action("draw.follow-roads", GLib.Variant("s", "car"))
    assert bar._pending is not None
    bar.activate_action("draw.straight-lines", None)
    assert bar._pending is None and bar.route is None
    assert bar.save.get_sensitive() and bar.follow_action.get_enabled()
    assert window.map_page.status.get_label() == "3 points · tap to add more"
    osrm.gate.set()


def test_no_way_along_roads_keeps_the_straight_lines(window, drawing,
                                                     monkeypatch):
    bar, osrm = drawing
    toasts = []
    monkeypatch.setattr(window, "toast", toasts.append)
    osrm.reply = 400, b'{"code": "NoRoute"}'
    _follow(bar, "car")
    assert toasts == ["Found no way along roads between these points"]
    assert bar.path() == bar.points and bar.save.get_sensitive()


def test_a_late_route_does_not_touch_the_map(window, drawing, monkeypatch):
    """Points added or drawing cancelled while the service answers."""
    from phosh_toolkit import tasks
    bar, osrm = drawing
    page = window.map_page
    answers = []
    monkeypatch.setattr(tasks, "run",
                        lambda _fn, done, *_args: answers.append(done))
    from mirage.routing import Route
    route = Route(((1.0, 1.0), (2.0, 2.0)), 1.0)
    bar.follow_roads("car")
    page.map.emit("picked", 52.03, 13.0)
    answers.pop()(route, None)
    assert bar.route is None and len(bar.points) == 4
    bar.follow_roads("car")
    page.stop_drawing()
    answers.pop()(route, None)
    assert page.mode == "point" and not page.map.path.get_nodes()


def test_realism_preferences_reach_new_playbacks(app, window):
    from mirage.preferences import PreferencesDialog
    dialog = PreferencesDialog(window)
    dialog.noise_row.set_selected(2)
    dialog.tunnel_row.set_active(True)
    saved = app.settings_store.load()
    assert saved.noise == 15 and saved.tunnel


def test_recorded_signal_loss_shows_and_can_be_switched_off(app, window):
    from mirage.gpx import Point, Track
    from mirage.preferences import PreferencesDialog
    page = window.map_page
    page.select_track("t", Track("Tunnel", [
        Point(52.0, 13.0, time=0), Point(52.001, 13.0, time=10),
        Point(52.002, 13.0, time=60, after_loss=True),
        Point(52.003, 13.0, time=70)]))
    bar = page.playback_bar
    bar.play.emit("clicked")
    app.simulation._next()
    bar.playback.seek(0.5)
    app.simulation._next()
    assert app.simulation.last_fix is None
    assert page.status.get_label() == (
        "Signal lost (as recorded) · apps receive no position")
    # The marker stays where apps last saw the position.
    assert page.map.point.get_latitude() == pytest.approx(52.0001)
    app.simulation.stop()
    dialog = PreferencesDialog(window)
    assert dialog.recorded_row.get_active()
    dialog.recorded_row.set_active(False)
    assert app.settings_store.load().recorded is False
    assert not bar.new_playback().realism.recorded


def test_import_and_play_an_nmea_log(app, window, tmp_path):
    from mirage import cli
    from mirage.tracks_page import TracksPage
    from test_nmea_log import LOG
    page = TracksPage(window)
    window.nav.push(page)
    assert page.import_data(LOG.encode(), "morning") == 1
    (_track_id, track), = window.tracks.list()
    assert track.name == "morning" and track.timed
    assert page._rows[0].get_subtitle().endswith("0:20 with times")
    assert page.import_data(b"no track here", "x") == 0
    window.map_page.watch_reported = lambda: None
    (tmp_path / "drive.nmea").write_text(LOG)
    app.run_command(cli.parse(["--play", "drive.nmea"]), cwd=str(tmp_path))
    playback = app.simulation.playback
    assert playback.speed is None and playback.duration == 20
    app.run_command(cli.parse(["--stop"]))


def test_command_line_position_track_and_stop(app, window, tmp_path):
    from mirage import cli
    window.map_page.watch_reported = lambda: None
    app.run_command(cli.parse(["--position", "48.1,11.6"]))
    assert app.simulation.running and app.simulation.point == (48.1, 11.6)
    (tmp_path / "drive.gpx").write_bytes(TRACK_GPX)
    app.run_command(cli.parse(["--play", "drive.gpx", "--speed", "36",
                               "--loop"]), cwd=str(tmp_path))
    playback = app.simulation.playback
    assert playback.speed == pytest.approx(10) and playback.loop
    assert window.map_page.playback_bar.mine()
    with pytest.raises(ValueError):
        app.run_command(cli.parse(["--track", "missing"]))
    app.run_command(cli.parse(["--stop"]))
    assert not app.simulation.running


def test_setup_exclusive_switch_changes_the_one_line(window):
    from mirage.setup_page import SetupPage
    page = SetupPage(window)
    assert "[ip]" not in page.line_row.get_title()
    page.exclusive.set_active(True)
    assert "[ip]" in page.line_row.get_title()


def _second_window(app):
    window = new_window(app)
    window.map_page.watch_reported = lambda: None
    return window


def test_simulation_runs_on_after_the_window_closes(app, window):
    """Closing the window keeps a running simulation (the app is held)
    with its notification; Stop releases the app again."""
    other = _second_window(app)
    app.simulation.start(50.7, 7.1)
    iterate()
    assert app.held
    other.destroy()
    iterate()
    assert app.simulation.running
    app.activate_action("stop-simulation", None)
    iterate()
    assert not app.simulation.running and not app.held


def test_new_window_shows_the_background_simulation(app, window):
    from mirage import gpx
    from mirage.playback import Playback
    window.destroy()
    iterate()
    app.simulation.start(50.7, 7.1)
    reopened = _second_window(app)
    reopened.map_page.resume()
    iterate()
    assert reopened.map_page.start.get_label() == "Stop"
    track = gpx.Track("Drive", [gpx.Point(52.0, 13.0), gpx.Point(52.01, 13.0)])
    playback = Playback(track, speed=100 / 3.6,
                        loop=not app.settings_store.load().loop)
    app.simulation.play(playback)
    reopened.destroy()
    iterate()
    again = _second_window(app)
    again.map_page.resume()
    iterate()
    assert app.simulation.running                 # resume did not stop it
    assert again.map_page.mode == "track"
    assert again.map_page.playback_bar.mine()
    # The running playback's speed and loop, not the saved choices.
    from mirage import playback as pb
    bar = again.map_page.playback_bar
    index = bar._choices[bar.speed.get_selected()]
    assert pb.SPEEDS[index][1] == playback.speed
    assert bar.loop.get_active() == playback.loop
    app.simulation.stop()
    again.destroy()


def test_actions_for_scripts_and_screenshots(app, window):
    """app.simulate-position, app.play-track and app.show-tracks reach
    the window over D-Bus like the command line does."""
    from gi.repository import GLib as G
    from mirage import gpx
    app.activate_action("simulate-position", G.Variant("(dd)", (52.5, 13.4)))
    iterate()
    assert app.simulation.running and app.simulation.point == (52.5, 13.4)
    from pathlib import Path
    demo = Path(__file__).parent / "data" / "demo" / "tracks"
    track = gpx.parse((demo / "unter-den-linden.gpx").read_bytes()).tracks[0]
    window.tracks.add(track)
    app.activate_action("play-track", G.Variant("s", track.name))
    iterate()
    assert app.simulation.playback is not None
    assert app.simulation.playback.track.name == track.name
    app.activate_action("show-tracks", None)
    iterate()
    assert window.nav.get_visible_page().get_tag() != "map"
    app.simulation.stop()
