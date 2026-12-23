"""The bar at the bottom of the map page (thumb reach) while a route is
drawn: Remove Last Point, Follow Roads, Cancel and Save Route. It holds
the tapped points and, once the user asked for it, the way along roads
between them (docs/routing.md)."""
from gi.repository import Gio, GLib, Gtk
from phosh_toolkit import tasks
from phosh_toolkit.widgets import weakly

from mirage import gpx, routing


class DrawBar(Gtk.Box):
    """Its own widgets and actions call it with weakly(), or it would hold
    itself and the closed window (phosh-toolkit docs/closed-pages.md)."""

    def __init__(self, page):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                         margin_top=8, margin_bottom=12, margin_start=12,
                         margin_end=12)
        self.page = page
        self.window = page.window
        self.router = routing.shared()
        self.points = []            # tapped, (latitude, longitude)
        self.route = None           # routing.Route through `points`
        self.profile = None         # the profile of `route`
        self._outdated = False      # the points changed after a route
        self._pending = None        # Gio.Cancellable of a request

        self.undo = Gtk.Button(icon_name="edit-undo-symbolic",
                               tooltip_text="Remove Last Point",
                               css_classes=["circular"],
                               valign=Gtk.Align.CENTER)
        self.undo.update_property([Gtk.AccessibleProperty.LABEL],
                                  ["Remove Last Point"])
        self.undo.set_size_request(48, 48)
        self.undo.connect("clicked", weakly(self.remove_last))
        self.follow = Gtk.MenuButton(label="Follow Roads", hexpand=True,
                                     menu_model=self._menu(),
                                     direction=Gtk.ArrowType.UP,
                                     valign=Gtk.Align.CENTER)
        self.follow.set_size_request(-1, 48)
        cancel = Gtk.Button(label="Cancel", css_classes=["mirage-bar-button"],
                            valign=Gtk.Align.CENTER)
        cancel.connect("clicked", weakly(self._on_cancel))
        self.save = Gtk.Button(label="Save Route", hexpand=True,
                               css_classes=["suggested-action",
                                            "mirage-bar-button"],
                               valign=Gtk.Align.CENTER)
        self.save.connect("clicked", weakly(self.save_route))
        for widgets in ((self.undo, self.follow), (cancel, self.save)):
            row = Gtk.Box(spacing=12)
            for widget in widgets:
                row.append(widget)
            self.append(row)

        actions = Gio.SimpleActionGroup()
        follow = self.follow_action = Gio.SimpleAction.new(
            "follow-roads", GLib.VariantType("s"))
        follow.connect("activate", weakly(self._on_follow))
        self.straight = Gio.SimpleAction.new("straight-lines", None)
        self.straight.connect("activate", weakly(self.straight_lines))
        fix = Gio.SimpleAction.new("fix-the-map", None)
        fix.connect("activate", weakly(self._on_fix_the_map))
        for action in (follow, self.straight, fix):
            actions.add_action(action)
        self.insert_action_group("draw", actions)

    @staticmethod
    def _menu():
        # Says where the points go before anything is sent. Short
        # titles: a menu wider than the phone's 360 px does not open.
        ways = Gio.Menu()
        for profile, _words, label in routing.PROFILES:
            ways.append(label, f"draw.follow-roads::{profile}")
        straight = Gio.Menu()
        straight.append("Straight Lines", "draw.straight-lines")
        about = Gio.Menu()
        about.append("Fix the Map…", "draw.fix-the-map")
        menu = Gio.Menu()
        menu.append_section("Points go to FOSSGIS", ways)
        menu.append_section(None, straight)
        menu.append_section("OpenStreetMap Data", about)
        return menu

    def _on_cancel(self, _button):
        self.page.stop_drawing()

    def _on_follow(self, _action, profile):
        self.follow_roads(profile.get_string())

    def _on_fix_the_map(self, *_):
        Gtk.UriLauncher.new(routing.FIX_THE_MAP_URL).launch(
            self.window, None, None)

    # The points

    def start(self):
        self._change([])
        self._outdated = False
        self.refresh()

    def stop(self):
        """Drawing ends (saved, cancelled, the window is gone): a late
        answer must not touch the map."""
        self._cancel_request()
        self.points, self.route, self.profile = [], None, None

    def add(self, latitude, longitude):
        self._change([*self.points, (latitude, longitude)])
        self.refresh()

    def remove_last(self, *_):
        if self.points:
            self._change(self.points[:-1])
        self.refresh()

    def _change(self, points):
        # The way along the roads is not asked for again by itself: every
        # request sends the points away.
        self._cancel_request()
        self._outdated = self.route is not None
        self.points, self.route, self.profile = points, None, None

    def path(self):
        """What the map shows and Save Route saves."""
        return list(self.route.points) if self.route else self.points

    # Along roads

    def follow_roads(self, profile):
        if len(self.points) < 2:
            return
        self._cancel_request()
        cancellable = self._pending = Gio.Cancellable()

        def done(route, error):
            if self._pending is not cancellable:
                return              # the points changed or drawing ended
            self._pending = None
            if error is None:
                self.route, self.profile = route, profile
                self._outdated = False
            else:
                self.window.toast(
                    str(error) if isinstance(error, routing.RoutingError)
                    else str(routing.RoutingError(routing.BAD_ANSWER)))
            self.refresh()
            if error is None:
                self.page.map.fit(self.path())
        tasks.run(self.router.route, done, profile, list(self.points),
                  cancellable)
        self.refresh()

    def straight_lines(self, *_):
        self._cancel_request()
        self.route, self.profile, self._outdated = None, None, False
        self.refresh()

    def _cancel_request(self):
        if self._pending is not None:
            self._pending.cancel()
            self._pending = None

    # State

    def refresh(self):
        self.page.map.show_path(self.path())
        if self.points:
            self.page.map.show_point(*self.points[-1])
        else:
            self.page.map.point.set_visible(False)
        enough = len(self.points) >= 2
        waiting = self._pending is not None
        self.undo.set_sensitive(bool(self.points))
        # While the service answers, Straight Lines in the menu cancels.
        self.follow.set_sensitive(enough)
        self.follow_action.set_enabled(not waiting)
        self.straight.set_enabled(self.route is not None or waiting)
        self.save.set_sensitive(enough and not waiting)
        self.page.status.set_label(self.status_text())

    def status_text(self):
        count = len(self.points)
        if count == 0:
            return "Tap the map to add points along the route"
        if self._pending is not None:
            return "Looking for the way along roads…"
        if self.route is not None:
            words = {name: text for name, text, _ in routing.PROFILES}
            # The attribution on a line of its own (docs/design.md).
            return (f"{self.route.distance / 1000:.1f} km along roads "
                    f"{words[self.profile]}\n{routing.ATTRIBUTION}")
        text = f"{count} point{'s' if count != 1 else ''}"
        if self._outdated and count >= 2:
            return f"{text} · back to straight lines"
        return f"{text} · tap to add more"

    def save_route(self, *_):
        from mirage.dialogs import route_name_dialog
        points = [gpx.Point(lat, lon) for lat, lon in self.path()]

        def save(name):
            track = gpx.Track(name, points)
            track_id = self.window.tracks.add(track)
            self.window.toast(f"“{name}” saved")
            self.page.select_track(track_id, track)
        route_name_dialog(save).present(self.window)
