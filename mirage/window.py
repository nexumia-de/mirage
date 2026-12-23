"""The window: one navigation view (swipe back everywhere) with toasts.
Its root is the map page; setup, saved places and tracks are pushed
onto it."""
from gi.repository import Adw, Gio, Gtk
from phosh_toolkit import closing

from mirage import NAME, coordinates, places, tracks


class Window(Adw.ApplicationWindow):
    def __init__(self, app, settings_store):
        super().__init__(application=app, default_width=1000,
                         default_height=700, title=NAME)
        # Breakpoints need a minimum size (phosh-toolkit adaptive rules).
        self.set_size_request(360, 294)
        self.settings_store = settings_store
        self.settings = settings_store.load()
        self.simulation = app.simulation
        self.places = places.Store()
        self.tracks = tracks.Store()
        for name, callback in (("places", self._on_places),
                               ("tracks", self._on_tracks),
                               ("setup", self._on_setup),
                               ("search", self._on_search),
                               ("enter-coordinates", self._on_enter),
                               ("save-place", self._on_save_place)):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", callback)
            self.add_action(action)
        self.nav = Adw.NavigationView(vexpand=True)
        self.toasts = Adw.ToastOverlay(child=self.nav)
        self.set_content(self.toasts)
        from mirage.map_page import MapPage
        self.map_page = MapPage(self)
        self.nav.replace([self.map_page])
        # Closed pages and dialogs lose their content; late answers ask
        # closing.closed() (phosh-toolkit docs/closed-pages.md).
        closer = closing.Closer("mirage")
        closer.follow(self, self.nav)
        # The simulation outlives the window (it runs on in the
        # background): the closed window is emptied too, and its map page
        # stops listening. Not in "destroy", which GTK 4 emits only when
        # nothing holds the window any more.
        closer.free_window(self)
        self.connect("unrealize", lambda *_: self.map_page.detach())

    def menu_model(self):
        menu = Gio.Menu()
        menu.append("Host Setup", "win.setup")
        menu.append("Preferences", "app.preferences")
        menu.append("Report a Problem…", "app.report-problem")
        menu.append("What's New", "app.whats-new")
        menu.append(f"About {NAME}", "app.about")
        return menu

    def menu_button(self):
        button = Gtk.MenuButton(icon_name="open-menu-symbolic",
                                tooltip_text="Main Menu", primary=True,
                                menu_model=self.menu_model())
        button.update_property([Gtk.AccessibleProperty.LABEL], ["Main Menu"])
        return button

    def _on_places(self, *_):
        from mirage.places_page import PlacesPage
        self.nav.push(PlacesPage(self))

    def _on_tracks(self, *_):
        from mirage.tracks_page import TracksPage
        self.nav.push(TracksPage(self))

    def _on_setup(self, *_):
        from mirage.setup_page import SetupPage
        self.nav.push(SetupPage(self))

    def _on_search(self, *_):
        from mirage.map_search import open_dialog
        open_dialog(self)

    def _on_enter(self, *_):
        from mirage.dialogs import coordinates_dialog
        coordinates_dialog(
            self.map_page.point(),
            lambda lat, lon: self.map_page.set_point(lat, lon, center=True),
        ).present(self)

    def _on_save_place(self, *_):
        point = self.map_page.point()
        if point is None:
            return
        from mirage.dialogs import place_name_dialog

        def save(name):
            self.places.add(places.place(name, *point))
            self.toast(f"“{name}” saved")
        place_name_dialog(coordinates.format(*point), save).present(self)

    def refresh_page(self, tag):
        """After Undo or an import changed a list: refresh the page that
        shows it now, if any. It need not be the page the change came
        from, which may have been closed and opened again."""
        if closing.closed(self):
            return              # an import that outlived the window
        for page in self.nav.get_navigation_stack():
            if page.get_tag() == tag:
                page.refresh()

    def toast(self, title):
        """`title` is plain text: it may hold a name or a file's name."""
        if closing.closed(self):
            return              # nobody would see it
        self.toasts.add_toast(Adw.Toast(title=title, use_markup=False))

    def save_settings(self):
        self.settings_store.save(self.settings)
