"""Place search on the map: the button over the map's lower end and the
dialog. The map page decides what a chosen place does (`go_to`)."""
from gi.repository import Gtk

# Clear of the map's attribution, which wraps to several lines at
# 360 px.
ATTRIBUTION_HEIGHT = 52


def search_button():
    """Within thumb reach and there in every mode of the bottom bar."""
    button = Gtk.Button(icon_name="system-search-symbolic",
                        tooltip_text="Search Places",
                        action_name="win.search", css_classes=["osd"],
                        halign=Gtk.Align.END, valign=Gtk.Align.END,
                        margin_end=6, margin_bottom=ATTRIBUTION_HEIGHT)
    button.update_property([Gtk.AccessibleProperty.LABEL], ["Search Places"])
    button.set_size_request(48, 48)
    return button


def open_dialog(window):
    if window.get_visible_dialog() is not None:
        return              # Ctrl+F while a dialog is open
    from phosh_toolkit.place_search import SearchDialog

    from mirage.geocoder import GEOCODER

    def chosen(_dialog, _name, latitude, longitude):
        # Ctrl+F also works on the pages opened from the map.
        window.nav.pop_to_page(window.map_page)
        window.map_page.go_to(latitude, longitude)
    dialog = SearchDialog(GEOCODER)
    dialog.connect("chosen", chosen)
    dialog.present(window)
