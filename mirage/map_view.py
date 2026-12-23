"""The map: OpenStreetMap tiles through libshumate, a tap picks a point.
Two markers: the simulated point (filled) and the position apps get
from GeoClue (ring), to see that they match. A line shows the track
being played or the route being drawn."""
import math

import gi

gi.require_version("Shumate", "1.0")
from gi.repository import Adw, Gdk, GObject, Gtk, Shumate  # noqa: E402
from phosh_toolkit.widgets import weakly  # noqa: E402

from mirage import USER_AGENT  # noqa: E402

# A tap moves less than this; more is a drag of the map.
TAP_SLOP_PX = 10
POINT_ZOOM = 15


class MapView(Gtk.Box):
    """`picked(latitude, longitude)` when the user taps the map."""

    __gsignals__ = {
        "picked": (GObject.SignalFlags.RUN_FIRST, None, (float, float)),
    }

    def __init__(self):
        super().__init__(vexpand=True, hexpand=True)
        # The OSM tile usage policy asks for an identifying User-Agent.
        Shumate.set_user_agent(USER_AGENT)
        registry = Shumate.MapSourceRegistry.new_with_defaults()
        self.simple = Shumate.SimpleMap(
            hexpand=True, vexpand=True,
            # Pinch or scroll to zoom; the buttons would sit under the
            # setup banner on a phone.
            show_zoom_buttons=False,
            map_source=registry.get_by_id(Shumate.MAP_SOURCE_OSM_MAPNIK))
        self.append(self.simple)
        self.map = self.simple.get_map()
        self.viewport = self.simple.get_viewport()
        self.path = Shumate.PathLayer.new(self.viewport)
        self.path.set_stroke_width(5)
        self.simple.add_overlay_layer(self.path)
        layer = Shumate.MarkerLayer.new(self.viewport)
        self.simple.add_overlay_layer(layer)
        self.point = self._marker(layer, "mirage-point", "Simulated position")
        self.reported = self._marker(layer, "mirage-reported",
                                     "Position apps get")
        # weakly(): or the map holds itself and the closed window.
        click = Gtk.GestureClick()
        click.connect("pressed", weakly(self._on_pressed))
        click.connect("released", weakly(self._on_released))
        self.map.add_controller(click)
        self._press = None

    @staticmethod
    def _marker(layer, css_class, label):
        dot = Gtk.Box(css_classes=[css_class], width_request=22,
                      height_request=22, tooltip_text=label)
        dot.update_property([Gtk.AccessibleProperty.LABEL], [label])
        marker = Shumate.Marker(child=dot, visible=False)
        layer.add_marker(marker)
        return marker

    def _on_pressed(self, _gesture, n_press, x, y):
        self._press = (x, y) if n_press == 1 else None

    def _on_released(self, _gesture, _n_press, x, y):
        if self._press is None:
            return
        dx, dy = x - self._press[0], y - self._press[1]
        self._press = None
        if dx * dx + dy * dy > TAP_SLOP_PX * TAP_SLOP_PX:
            return
        latitude, longitude = self.viewport.widget_coords_to_location(
            self.map, x, y)
        self.emit("picked", latitude, max(-180.0, min(180.0, longitude)))

    def show_point(self, latitude, longitude):
        self.point.set_location(latitude, longitude)
        self.point.set_visible(True)

    def show_reported(self, location):
        """`location`: (latitude, longitude) or None to hide."""
        if location is None:
            self.reported.set_visible(False)
            return
        self.reported.set_location(*location)
        self.reported.set_visible(True)

    def show_path(self, points):
        """`points`: [(latitude, longitude)]; empty hides the line."""
        self.path.remove_all()
        # A data colour: the accent of the system (libadwaita 1.6+).
        manager = Adw.StyleManager.get_default()
        if hasattr(manager, "get_accent_color_rgba"):
            colour = manager.get_accent_color_rgba()
        else:
            colour = Gdk.RGBA()
            colour.parse("#a94f0b")
        self.path.set_stroke_color(colour)
        for latitude, longitude in points:
            self.path.add_node(Shumate.Coordinate.new_full(latitude, longitude))

    def fit(self, points):
        """Centre on the bounding box of `points` at a zoom that shows it."""
        if not points:
            return
        lats = [p[0] for p in points]
        lons = [p[1] for p in points]
        span = max(max(lats) - min(lats), max(lons) - min(lons), 1e-4)
        zoom = max(2.0, min(17.0, math.log2(360 / span) - 0.5))
        self.center((max(lats) + min(lats)) / 2, (max(lons) + min(lons)) / 2,
                    zoom)

    def center(self, latitude, longitude, zoom=None):
        if zoom is not None:
            self.viewport.set_zoom_level(zoom)
        self.map.center_on(latitude, longitude)

    def zoom(self):
        return self.viewport.get_zoom_level()
