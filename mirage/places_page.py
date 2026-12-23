"""Saved places: tap one to simulate it, delete with Undo."""
from gi.repository import Adw, Gtk
from phosh_toolkit import closing

from mirage import coordinates


class PlacesPage(Adw.NavigationPage):
    def __init__(self, window):
        super().__init__(title="Saved Places", tag="places")
        self.window = window
        self.store = window.places
        self.empty = Adw.StatusPage(
            icon_name="starred-symbolic", title="No Saved Places",
            description="Choose a position on the map and save it with the "
                        "star button")
        self.group = Adw.PreferencesGroup()
        self.list_page = Adw.PreferencesPage()
        self.list_page.add(self.group)
        self.stack = Gtk.Stack()
        self.stack.add_named(self.empty, "empty")
        self.stack.add_named(self.list_page, "list")
        view = Adw.ToolbarView(content=self.stack)
        view.add_top_bar(Adw.HeaderBar())
        self.set_child(view)
        self._rows = []
        self.refresh()

    def refresh(self):
        if closing.closed(self):
            return              # Undo in a toast that outlived the page
        for row in self._rows:
            self.group.remove(row)
        self._rows = []
        # What the rows show; the saved list may change without them.
        self._items = items = self.store.load().items
        for index, item in enumerate(items):
            row = Adw.ActionRow(
                title=item["name"], activatable=True, use_markup=False,
                subtitle=coordinates.format(item["latitude"],
                                            item["longitude"]))
            row.connect("activated", self._on_activated, item)
            delete = Gtk.Button(icon_name="user-trash-symbolic",
                                tooltip_text="Delete",
                                valign=Gtk.Align.CENTER, css_classes=["flat"])
            delete.update_property([Gtk.AccessibleProperty.LABEL], ["Delete"])
            delete.connect("clicked", self._on_delete, index)
            row.add_suffix(delete)
            self.group.add(row)
            self._rows.append(row)
        self.stack.set_visible_child_name("list" if items else "empty")

    def _on_activated(self, _row, item):
        self.window.map_page.set_point(item["latitude"], item["longitude"],
                                       center=True)
        self.window.nav.pop()

    def _on_delete(self, _button, index):
        item = self._items[index]
        index = self.store.remove(item, index)
        self.refresh()
        if index is None:
            return              # already gone
        toast = Adw.Toast(title=f"“{item['name']}” deleted",
                          button_label="Undo", use_markup=False)
        toast.connect("button-clicked", self._on_undo, item, index)
        self.window.toasts.add_toast(toast)

    def _on_undo(self, _toast, item, index):
        self.store.add(item, index)
        self.window.refresh_page("places")
