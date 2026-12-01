"""The window: one navigation view (swipe back everywhere) with toasts.
Its root is the start page until the simulation pages exist."""
from gi.repository import Adw, Gio, Gtk

from mirage import APP_ID, NAME


class Window(Adw.ApplicationWindow):
    def __init__(self, app, settings_store):
        super().__init__(application=app, default_width=1000,
                         default_height=700, title=NAME)
        # Breakpoints need a minimum size (phosh-toolkit adaptive rules).
        self.set_size_request(360, 294)
        self.settings_store = settings_store
        self.settings = settings_store.load()
        self.nav = Adw.NavigationView(vexpand=True)
        self.toasts = Adw.ToastOverlay(child=self.nav)
        self.set_content(self.toasts)
        self.nav.replace([self.start_page()])

    def start_page(self):
        header = Adw.HeaderBar()
        header.pack_end(self.menu_button())
        status = Adw.StatusPage(
            icon_name=f"{APP_ID}-symbolic", title=NAME,
            description="Simulate a position or drive a track for the "
                        "location and navigation apps on this device.")
        view = Adw.ToolbarView(content=status)
        view.add_top_bar(header)
        return Adw.NavigationPage(title=NAME, tag="start", child=view)

    def menu_model(self):
        menu = Gio.Menu()
        menu.append("Preferences", "app.preferences")
        menu.append("Report a Problem…", "app.report-problem")
        menu.append(f"About {NAME}", "app.about")
        return menu

    def menu_button(self):
        button = Gtk.MenuButton(icon_name="open-menu-symbolic",
                                tooltip_text="Main Menu", primary=True,
                                menu_model=self.menu_model())
        button.update_property([Gtk.AccessibleProperty.LABEL], ["Main Menu"])
        return button

    def toast(self, title):
        self.toasts.add_toast(Adw.Toast(title=title))

    def save_settings(self):
        self.settings_store.save(self.settings)
