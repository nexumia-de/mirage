"""The main page: the map with Search, a banner while the host setup is
missing, and the bottom bar (thumb reach) with the status line over one
of three bars: a point (coordinates, Save Place, Start/Stop), a track
(playback bar) or a route being drawn (Undo, Cancel, Save)."""
import logging

from gi.repository import Adw, GLib, Gtk

from mirage import NAME, coordinates, gpx, host_setup
from mirage.map_search import search_button
from mirage.map_view import POINT_ZOOM, MapView
from mirage.playback_bar import PlaybackBar

# The portal reports every fix (distance threshold 0): Mirage compares
# what it sends with what apps get.
REPORTED_DISTANCE_M = 0

log = logging.getLogger("mirage.map_page")


def _icon_button(icon, label, action=None):
    button = Gtk.Button(icon_name=icon, tooltip_text=label,
                        action_name=action, css_classes=["circular"],
                        valign=Gtk.Align.CENTER)
    button.update_property([Gtk.AccessibleProperty.LABEL], [label])
    button.set_size_request(48, 48)
    return button


class MapPage(Adw.NavigationPage):
    def __init__(self, window):
        super().__init__(title=NAME, tag="map")
        self.window = window
        self.simulation = window.simulation
        self.mode = "point"
        self.drawn = []             # route points while drawing
        self.reported = None        # (latitude, longitude, accuracy)
        self.reported_error = None
        self._location = None

        header = Adw.HeaderBar()
        for icon, label, action in (
                ("view-list-bullet-symbolic", "Saved Places", "win.places"),
                ("media-playlist-consecutive-symbolic", "Tracks",
                 "win.tracks")):
            button = Gtk.Button(icon_name=icon, tooltip_text=label,
                                action_name=action)
            button.update_property([Gtk.AccessibleProperty.LABEL], [label])
            header.pack_start(button)
        header.pack_end(window.menu_button())

        self.banner = Adw.Banner(
            title="Apps cannot get the simulated position yet",
            button_label="Set Up", action_name="win.setup")

        self.map = MapView()
        self.map.connect("picked", self._on_picked)

        overlay = Gtk.Overlay(child=self.map)
        overlay.add_overlay(search_button())
        view = Adw.ToolbarView(content=overlay,
                               bottom_bar_style=Adw.ToolbarStyle.RAISED)
        view.add_top_bar(header)
        view.add_top_bar(self.banner)
        view.add_bottom_bar(self._bottom())
        self.set_child(view)

        settings = window.settings
        if settings.latitude is not None:
            self.map.show_point(settings.latitude, settings.longitude)
            self.map.center(settings.latitude, settings.longitude,
                            settings.zoom)
        else:
            self.map.center(30.0, 10.0, settings.zoom)
        self._handler = self.simulation.connect(
            "changed", lambda *_: self.refresh())
        self.check_setup()
        self.refresh()

    def _bottom(self):
        self.status = Gtk.Label(xalign=0, wrap=True, css_classes=["dimmed"],
                                margin_top=8, margin_start=12, margin_end=12)
        self.bars = Gtk.Stack(vhomogeneous=False)
        self.bars.add_named(self._point_bar(), "point")
        self.playback_bar = PlaybackBar(self)
        self.bars.add_named(self.playback_bar, "track")
        self.bars.add_named(self._draw_bar(), "draw")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.append(self.status)
        box.append(self.bars)
        return Adw.Clamp(maximum_size=600, child=box)

    def _point_bar(self):
        self.start = Gtk.Button(css_classes=["suggested-action", "mirage-bar-button"],
                                hexpand=True, valign=Gtk.Align.CENTER)
        self.start.connect("clicked", self._on_start_clicked)
        bar = Gtk.Box(spacing=12, margin_top=8, margin_bottom=12,
                      margin_start=12, margin_end=12)
        bar.append(_icon_button("document-edit-symbolic", "Enter Coordinates",
                                "win.enter-coordinates"))
        bar.append(_icon_button("starred-symbolic", "Save Place",
                                "win.save-place"))
        bar.append(self.start)
        return bar

    def _draw_bar(self):
        undo = _icon_button("edit-undo-symbolic", "Remove Last Point")
        undo.connect("clicked", lambda *_: self._draw_undo())
        cancel = Gtk.Button(label="Cancel", css_classes=["mirage-bar-button"],
                            valign=Gtk.Align.CENTER)
        cancel.connect("clicked", lambda *_: self.stop_drawing())
        self.draw_save = Gtk.Button(label="Save Route", hexpand=True,
                                    css_classes=["suggested-action",
                                                 "mirage-bar-button"],
                                    valign=Gtk.Align.CENTER)
        self.draw_save.connect("clicked", lambda *_: self._draw_save())
        bar = Gtk.Box(spacing=12, margin_top=8, margin_bottom=12,
                      margin_start=12, margin_end=12)
        for widget in (undo, cancel, self.draw_save):
            bar.append(widget)
        return bar

    # The point

    def point(self):
        settings = self.window.settings
        if settings.latitude is None:
            return None
        return settings.latitude, settings.longitude

    def set_point(self, latitude, longitude, center=False):
        if self.mode != "point":
            self.close_track()
        settings = self.window.settings
        settings.latitude, settings.longitude = latitude, longitude
        settings.zoom = self.map.zoom()
        self.window.save_settings()
        self.map.show_point(latitude, longitude)
        if center:
            self.map.center(latitude, longitude,
                            max(settings.zoom, POINT_ZOOM))
        if self.simulation.running:
            self.simulation.move(latitude, longitude)
        else:
            self.refresh()

    def go_to(self, latitude, longitude):
        """A place from the search: the new position. While a route is
        drawn or a track is shown only the map moves, so neither is
        lost."""
        if self.mode == "point":
            self.set_point(latitude, longitude, center=True)
        else:
            self.map.center(latitude, longitude,
                            max(self.map.zoom(), POINT_ZOOM))

    def _on_picked(self, _map, latitude, longitude):
        if self.mode == "draw":
            self.drawn.append((latitude, longitude))
            self._draw_refresh()
        elif self.mode == "point":
            self.set_point(latitude, longitude)

    def _on_start_clicked(self, _button):
        if self.simulation.running:
            self.simulation.stop()
            return
        point = self.point()
        if point is None:
            return
        try:
            self.simulation.start(*point)
        except (GLib.Error, OSError) as error:   # OSError: #42
            self.check_setup()
            self.window.toast(host_setup.explain(error))
            return
        self.watch_reported()

    # Tracks

    def select_track(self, track_id, track, keep_running=False):
        if self.simulation.running and not keep_running:
            self.simulation.stop()
        self.mode = "track"
        self.bars.set_visible_child_name("track")
        points = [(p.latitude, p.longitude) for p in track.points]
        self.map.show_path(points)
        self.map.fit(points)
        self.playback_bar.set_track(track_id, track)
        self.refresh()

    def close_track(self):
        if self.simulation.playback is not None:
            self.simulation.stop()
        self.mode = "point"
        self.drawn = []
        self.map.show_path([])
        self.bars.set_visible_child_name("point")
        point = self.point()
        if point is None:
            self.map.point.set_visible(False)
        else:
            self.map.show_point(*point)
        self.refresh()

    # Drawing a route

    def start_drawing(self):
        self.close_track()
        self.mode = "draw"
        self.drawn = []
        self.bars.set_visible_child_name("draw")
        self.map.point.set_visible(False)
        self._draw_refresh()

    def stop_drawing(self):
        self.close_track()

    def _draw_undo(self):
        if self.drawn:
            self.drawn.pop()
        self._draw_refresh()

    def _draw_refresh(self):
        self.map.show_path(self.drawn)
        if self.drawn:
            self.map.show_point(*self.drawn[-1])
        else:
            self.map.point.set_visible(False)
        self.draw_save.set_sensitive(len(self.drawn) >= 2)
        count = len(self.drawn)
        self.status.set_label(
            "Tap the map to add points along the route" if count == 0 else
            f"{count} point{'s' if count != 1 else ''} · tap to add more")

    def _draw_save(self):
        from mirage.dialogs import route_name_dialog
        points = [gpx.Point(lat, lon) for lat, lon in self.drawn]

        def save(name):
            track = gpx.Track(name, points)
            track_id = self.window.tracks.add(track)
            self.window.toast(f"“{name}” saved")
            self.select_track(track_id, track)
        route_name_dialog(save).present(self.window)

    def resume(self):
        """A new window while the simulation runs in the background:
        show what it plays and watch what apps get again."""
        playback = self.simulation.playback
        if playback is not None:
            self.select_track(None, playback.track, keep_running=True)
            self.playback_bar.adopt(playback)
        elif self.simulation.point is not None:
            self.map.show_point(*self.simulation.point)
        self.refresh()
        self.watch_reported()

    def detach(self):
        """The window is gone; the simulation may keep running."""
        self.simulation.disconnect(self._handler)
        self.playback_bar.detach()
        if self._location is not None:
            self._location.stop()
            # A portal start still pending may answer later.
            for handler in self._location_handlers:
                self._location.disconnect(handler)
            self._location = None

    # What apps see (GeoClue through the location portal)

    def watch_reported(self):
        from mirage import demo
        if demo.active():
            return              # no portal answer to depend on
        if self._location is None:
            from phosh_toolkit.location import Location
            self._location = Location(REPORTED_DISTANCE_M)
            self._location_handlers = [
                self._location.connect("changed", self._on_reported),
                self._location.connect("failed", self._on_reported_failed)]
        self.reported_error = None
        self._location.start(self.window)

    def stopped(self):
        if self._location is not None:
            self._location.stop()
        self.reported = None
        self.reported_error = None
        self.map.show_reported(None)

    def _on_reported(self, _location, latitude, longitude, accuracy):
        if not self.simulation.running:
            return
        self.reported = (latitude, longitude, accuracy)
        self.reported_error = None
        self.map.show_reported((latitude, longitude))
        self.refresh()

    def _on_reported_failed(self, _location, message):
        # The error goes to the log and a toast, never into the status
        # line (issue #50); the line then says what is known.
        log.warning("cannot check the position apps receive: %s", message)
        if message != self.reported_error:
            self.window.toast("Cannot check which position apps receive")
        self.reported_error = message
        self.refresh()

    def open_apps_note(self):
        # GeoClue keeps an open app on the last position; the real one
        # comes back only when the location apps are closed.
        if self.simulation.idle_readers:
            return (" · location apps that are open keep the last position"
                    " until you close them")
        return ""

    def reported_text(self):
        """What apps receive, in words without service names (issue
        #50); GeoClue is named only on the Host Setup page."""
        if self.reported is not None and not self.reported_error:
            latitude, longitude, accuracy = self.reported
            return (f"apps receive {coordinates.short(latitude, longitude)} "
                    f"(±{accuracy:.0f} m)")
        if self.simulation.readers:
            return "apps receive this position"
        return "waiting for an app to ask for the position"

    # State

    def check_setup(self):
        self.setup_state = host_setup.state()
        self.banner.set_revealed(self.setup_state is not host_setup.State.READY)
        return self.setup_state

    def refresh(self):
        running = self.simulation.running
        if not running and self.reported is not None:
            self.stopped()
        point = self.point()
        self.window.lookup_action("save-place").set_enabled(
            point is not None and self.mode == "point")
        if self.mode == "track":
            self.playback_bar.refresh()
            return
        if self.mode == "draw":
            self._draw_refresh()
            return
        self.start.set_label("Stop" if running else "Start")
        self.start.set_sensitive(running or point is not None)
        for name in ("suggested-action", "destructive-action"):
            self.start.remove_css_class(name)
        self.start.add_css_class("destructive-action" if running
                                 else "suggested-action")
        self.status.set_label(self.status_text())

    def status_text(self):
        point = self.point()
        if point is None:
            return "Tap the map or enter coordinates to choose a position"
        here = coordinates.short(*point)
        if not self.simulation.running:
            return f"Not simulated · {here}{self.open_apps_note()}"
        return f"Simulating {here} · {self.reported_text()}"
