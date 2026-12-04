"""The main page: the map to pick a point, a banner while the host setup
is missing, and the bottom bar (thumb reach) with the status, coordinate
entry, Save Place and Start/Stop."""
from gi.repository import Adw, GLib, Gtk

from mirage import NAME, coordinates, host_setup
from mirage.map_view import POINT_ZOOM, MapView

# The portal reports every fix (distance threshold 0): Mirage compares
# what it sends with what apps get.
REPORTED_DISTANCE_M = 0


class MapPage(Adw.NavigationPage):
    def __init__(self, window):
        super().__init__(title=NAME, tag="map")
        self.window = window
        self.simulation = window.simulation
        self.reported = None        # (latitude, longitude, accuracy)
        self.reported_error = None
        self._location = None

        header = Adw.HeaderBar()
        places = Gtk.Button(icon_name="view-list-bullet-symbolic",
                            tooltip_text="Saved Places",
                            action_name="win.places")
        places.update_property([Gtk.AccessibleProperty.LABEL],
                               ["Saved Places"])
        header.pack_start(places)
        header.pack_end(window.menu_button())

        self.banner = Adw.Banner(
            title="Apps cannot get the simulated position yet",
            button_label="Set Up", action_name="win.setup")

        self.map = MapView()
        self.map.connect("picked", self._on_picked)

        view = Adw.ToolbarView(content=self.map,
                               bottom_bar_style=Adw.ToolbarStyle.RAISED)
        view.add_top_bar(header)
        view.add_top_bar(self.banner)
        view.add_bottom_bar(self._bottom_bar())
        self.set_child(view)

        settings = window.settings
        if settings.latitude is not None:
            self.map.show_point(settings.latitude, settings.longitude)
            self.map.center(settings.latitude, settings.longitude,
                            settings.zoom)
        else:
            self.map.center(30.0, 10.0, settings.zoom)
        self.simulation.connect("changed", lambda *_: self.refresh())
        self.check_setup()
        self.refresh()

    def _bottom_bar(self):
        self.status = Gtk.Label(xalign=0, wrap=True, css_classes=["dim-label"],
                                hexpand=True)
        edit = Gtk.Button(icon_name="document-edit-symbolic",
                          tooltip_text="Enter Coordinates",
                          action_name="win.enter-coordinates")
        edit.update_property([Gtk.AccessibleProperty.LABEL],
                             ["Enter Coordinates"])
        self.save = Gtk.Button(icon_name="starred-symbolic",
                               tooltip_text="Save Place",
                               action_name="win.save-place")
        self.save.update_property([Gtk.AccessibleProperty.LABEL],
                                  ["Save Place"])
        self.start = Gtk.Button(css_classes=["pill", "suggested-action"],
                                hexpand=True)
        self.start.connect("clicked", self._on_start_clicked)
        buttons = Gtk.Box(spacing=12)
        for button in (edit, self.save):
            button.add_css_class("circular")
            button.set_size_request(48, 48)
            button.set_valign(Gtk.Align.CENTER)
            buttons.append(button)
        buttons.append(self.start)
        bar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8,
                      margin_top=8, margin_bottom=12, margin_start=12,
                      margin_end=12)
        bar.append(self.status)
        bar.append(buttons)
        clamp = Adw.Clamp(maximum_size=600, child=bar)
        return clamp

    # The point

    def point(self):
        settings = self.window.settings
        if settings.latitude is None:
            return None
        return settings.latitude, settings.longitude

    def set_point(self, latitude, longitude, center=False):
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

    def _on_picked(self, _map, latitude, longitude):
        self.set_point(latitude, longitude)

    # Start and stop

    def _on_start_clicked(self, _button):
        if self.simulation.running:
            self.simulation.stop()
            return
        point = self.point()
        if point is None:
            return
        try:
            self.simulation.start(*point)
        except GLib.Error as error:
            self.check_setup()
            self.window.toast(f"Could not start: {error.message}")
            return
        self._watch_reported()

    def stopped(self):
        if self._location is not None:
            self._location.stop()
        self.reported = None
        self.reported_error = None
        self.map.show_reported(None)

    # What apps see (GeoClue through the location portal)

    def _watch_reported(self):
        if self._location is None:
            from phosh_toolkit.location import Location
            self._location = Location(REPORTED_DISTANCE_M)
            self._location.connect("changed", self._on_reported)
            self._location.connect("failed", self._on_reported_failed)
        self.reported_error = None
        self._location.start(self.window)

    def _on_reported(self, _location, latitude, longitude, accuracy):
        if not self.simulation.running:
            return
        self.reported = (latitude, longitude, accuracy)
        self.reported_error = None
        self.map.show_reported((latitude, longitude))
        self.refresh()

    def _on_reported_failed(self, _location, message):
        self.reported_error = message
        self.refresh()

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
        self.start.set_label("Stop" if running else "Start")
        self.start.set_sensitive(running or point is not None)
        for name in ("suggested-action", "destructive-action"):
            self.start.remove_css_class(name)
        self.start.add_css_class("destructive-action" if running
                                 else "suggested-action")
        self.window.lookup_action("save-place").set_enabled(point is not None)
        self.status.set_label(self.status_text())

    def status_text(self):
        point = self.point()
        if point is None:
            return "Tap the map or enter coordinates to choose a position"
        here = coordinates.format(*point)
        if not self.simulation.running:
            return f"{here} · not simulated"
        if self.reported_error:
            return f"Simulating {here} · cannot check what apps get: " \
                   f"{self.reported_error}"
        if self.reported is not None:
            latitude, longitude, accuracy = self.reported
            return (f"Simulating {here} · apps get "
                    f"{coordinates.format(latitude, longitude)} "
                    f"(±{accuracy:.0f} m)")
        if self.simulation.readers:
            return f"Simulating {here} · GeoClue is reading"
        return f"Simulating {here} · waiting for GeoClue"
