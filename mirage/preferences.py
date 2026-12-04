"""Preferences: the accuracy apps are told, and the style (Follow
System, Light, Dark)."""
from gi.repository import Adw, Gtk
from phosh_toolkit.style import style_row

from mirage import nmea


class PreferencesDialog(Adw.PreferencesDialog):
    def __init__(self, window):
        super().__init__(title="Preferences")
        self.window = window
        page = Adw.PreferencesPage(title="General",
                                   icon_name="preferences-system-symbolic")

        simulation = Adw.PreferencesGroup(title="Simulation")
        # Only the steps GeoClue can derive from an NMEA stream.
        self.accuracy_row = Adw.ComboRow(
            title="Accuracy",
            subtitle="How exact apps are told the position is",
            model=Gtk.StringList.new(
                [f"{metres} m" for metres in nmea.ACCURACIES]))
        accuracy = window.settings.accuracy
        if accuracy in nmea.ACCURACIES:
            self.accuracy_row.set_selected(nmea.ACCURACIES.index(accuracy))
        self.accuracy_row.connect("notify::selected", self._on_accuracy)
        simulation.add(self.accuracy_row)
        page.add(simulation)

        appearance = Adw.PreferencesGroup(title="Appearance")
        self.style_row = style_row(window.settings.style, self._on_style)
        appearance.add(self.style_row)
        page.add(appearance)
        self.add(page)

    def _on_accuracy(self, row, _pspec):
        accuracy = nmea.ACCURACIES[row.get_selected()]
        self.window.settings.accuracy = accuracy
        self.window.save_settings()
        self.window.simulation.set_accuracy(accuracy)

    def _on_style(self, style):
        self.window.settings.style = style
        self.window.save_settings()
