"""Tracks: import GPX files and NMEA logs (through the file chooser
portal), draw a route on the map, and the saved tracks; tap one to play
it, delete with Undo."""
from gi.repository import Adw, Gio, GLib, Gtk
from phosh_toolkit import closing

from mirage import places, track_files
from mirage import playback as pb

# File name suffixes the file chooser offers. NMEA loggers also save as
# .log or .txt; the content tells the formats apart.
TRACK_SUFFIXES = ("gpx", "nmea", "nma", "log", "txt")


class TracksPage(Adw.NavigationPage):
    def __init__(self, window):
        super().__init__(title="Tracks", tag="tracks")
        self.window = window
        self.store = window.tracks
        page = Adw.PreferencesPage()

        add = Adw.PreferencesGroup()
        for title, icon, callback in (
                ("Import Track File…", "document-open-symbolic", self.import_),
                ("Draw a Route", "document-edit-symbolic", self._on_draw)):
            row = Adw.ActionRow(title=title, activatable=True)
            row.add_prefix(Gtk.Image(icon_name=icon))
            row.connect("activated", lambda *_, c=callback: c())
            add.add(row)
        page.add(add)

        self.group = Adw.PreferencesGroup(title="Saved Tracks")
        self.empty = Adw.ActionRow(
            title="No Tracks Yet",
            subtitle="Import a GPX file or NMEA log of a drive, or draw "
                     "a route",
            css_classes=["dimmed"])
        page.add(self.group)
        view = Adw.ToolbarView(content=page)
        view.add_top_bar(Adw.HeaderBar())
        self.set_child(view)
        self._rows = []
        self.refresh()

    def refresh(self):
        if closing.closed(self):
            return              # a late Undo or file chooser
        for row in self._rows:
            self.group.remove(row)
        self._rows = []
        items = self.store.list()
        for track_id, track in items:
            player = pb.Playback(track, speed=None if track.timed else
                                 pb.SPEEDS[pb.DEFAULT_SPEED][1])
            kind = "with times" if track.timed else "50 km/h"
            row = Adw.ActionRow(
                title=track.name, activatable=True, use_markup=False,
                subtitle=f"{player.length / 1000:.1f} km · "
                         f"{pb.clock(player.duration)} {kind}")
            row.connect("activated", self._on_activated, track_id, track)
            delete = Gtk.Button(icon_name="user-trash-symbolic",
                                tooltip_text="Delete",
                                valign=Gtk.Align.CENTER, css_classes=["flat"])
            delete.update_property([Gtk.AccessibleProperty.LABEL], ["Delete"])
            delete.connect("clicked", self._on_delete, track_id)
            row.add_suffix(delete)
            self._rows.append(row)
        if not items:
            self._rows.append(self.empty)
        for row in self._rows:
            self.group.add(row)

    def _on_activated(self, _row, track_id, track):
        self.window.nav.pop_to_tag("map")
        self.window.map_page.select_track(track_id, track)

    def _on_draw(self):
        self.window.nav.pop_to_tag("map")
        self.window.map_page.start_drawing()

    def _on_delete(self, _button, track_id):
        track = self.store.remove(track_id)
        self.refresh()
        toast = Adw.Toast(title=f"“{track.name}” deleted",
                          button_label="Undo", use_markup=False)
        toast.connect("button-clicked", self._on_undo, track, track_id)
        self.window.toasts.add_toast(toast)

    def _on_undo(self, _toast, track, track_id):
        self.store.add(track, track_id)
        self.window.refresh_page("tracks")

    # Import

    def import_(self):
        tracks = Gtk.FileFilter(name="GPX Files and NMEA Logs")
        for suffix in TRACK_SUFFIXES:
            tracks.add_suffix(suffix)
        tracks.add_mime_type("application/gpx+xml")
        everything = Gtk.FileFilter(name="All Files")
        everything.add_pattern("*")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(tracks)
        filters.append(everything)
        dialog = Gtk.FileDialog(title="Import Track File", filters=filters)
        dialog.open(self.window, None, self._on_opened)

    def _on_opened(self, dialog, result):
        try:
            file = dialog.open_finish(result)
        except GLib.Error:
            return              # cancelled
        try:
            _ok, data, _etag = file.load_contents(None)
        except GLib.Error as error:
            self.window.toast(f"Could not read the file: {error.message}")
            return
        name = (file.get_basename() or "Track").rsplit(".", 1)[0]
        self.import_data(bytes(data), name)

    def import_data(self, data, name):
        """Saves the tracks and routes of a GPX file or the drive of an
        NMEA log as tracks, the waypoints as places. Returns the number
        of tracks."""
        try:
            parsed = track_files.parse(data, name)
        except track_files.ERRORS as error:
            self.window.toast(str(error))
            return 0
        for track in parsed.tracks:
            self.store.add(track)
        for title, point in parsed.waypoints:
            self.window.places.add(
                places.place(title, point.latitude, point.longitude))
        parts = []
        if parsed.tracks:
            n = len(parsed.tracks)
            parts.append(f"{n} track{'s' if n != 1 else ''}")
        if parsed.waypoints:
            n = len(parsed.waypoints)
            parts.append(f"{n} place{'s' if n != 1 else ''}")
        self.window.toast("Imported " + " and ".join(parts))
        self.window.refresh_page("tracks")
        self.window.refresh_page("places")
        return len(parsed.tracks)
