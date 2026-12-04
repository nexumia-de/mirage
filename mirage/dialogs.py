"""Small dialogs of the map page: enter coordinates, name a place."""
from gi.repository import Adw, Gtk

from mirage import coordinates


def text_dialog(heading, body, text, confirm, validate, on_confirm):
    """An alert with one entry; `validate(text)` raises ValueError to
    keep `confirm` disabled; `on_confirm(text)` when confirmed."""
    entry = Gtk.Entry(text=text, activates_default=True)
    error = Gtk.Label(wrap=True, xalign=0, css_classes=["caption", "error"])
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    box.append(entry)
    box.append(error)
    dialog = Adw.AlertDialog(heading=heading, body=body, extra_child=box,
                             default_response="confirm",
                             close_response="cancel")
    dialog.add_response("cancel", "Cancel")
    dialog.add_response("confirm", confirm)
    dialog.set_response_appearance("confirm",
                                   Adw.ResponseAppearance.SUGGESTED)

    def check(*_):
        try:
            validate(entry.get_text())
        except ValueError as problem:
            ok = False
            error.set_label(str(problem) if entry.get_text().strip() else "")
        else:
            ok = True
            error.set_label("")
        dialog.set_response_enabled("confirm", ok)
    entry.connect("changed", check)
    check()

    def on_response(_dialog, response):
        if response == "confirm":
            on_confirm(entry.get_text())
    dialog.connect("response", on_response)
    return dialog


def coordinates_dialog(point, on_point):
    text = coordinates.format(*point) if point else ""
    return text_dialog(
        "Enter Coordinates",
        "Latitude and longitude in degrees, or a geo: link.",
        text, "Go", coordinates.parse,
        lambda value: on_point(*coordinates.parse(value)))


def _name(text):
    if not text.strip():
        raise ValueError("Enter a name")


def route_name_dialog(on_name):
    return text_dialog("Save Route", "Saved routes play at a set speed.",
                       "Route", "Save", _name,
                       lambda value: on_name(value.strip()))


def place_name_dialog(default, on_name):
    return text_dialog("Save Place", None, default, "Save", _name,
                       lambda value: on_name(value.strip()))
