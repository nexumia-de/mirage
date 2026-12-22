"""Preferences: the accuracy apps are told, the gpsd port for apps
that read gpsd, noise, signal loss and the recorded signal for tracks,
and the style (Follow System, Light, Dark)."""
from gi.repository import Adw, Gtk
from phosh_toolkit.style import style_row

from mirage import gpsd, nmea
from mirage import playback as pb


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
        self.gpsd_row = Adw.SwitchRow(title="Serve gpsd Clients",
                                      active=window.settings.gpsd)
        # A gpsd that held the port may have stopped since.
        window.simulation.open_gpsd()
        self._gpsd_subtitle()
        self.gpsd_row.connect("notify::active", self._on_gpsd)
        simulation.add(self.gpsd_row)
        page.add(simulation)

        tracks = Adw.PreferencesGroup(
            title="Tracks",
            # Without a precise fix GeoClue takes other sources after 30 s.
            description="To test how apps handle an imprecise or lost "
                        "position. After a while they may get your real "
                        "one, unless Host Setup turns Wi-Fi and cell "
                        "positions off.")
        self.noise_row = Adw.ComboRow(
            title="Position Noise",
            subtitle="Random offset of each position",
            model=Gtk.StringList.new(
                ["Off" if m == 0 else f"About {m} m" for m in pb.NOISE_CHOICES]))
        if window.settings.noise in pb.NOISE_CHOICES:
            self.noise_row.set_selected(
                pb.NOISE_CHOICES.index(window.settings.noise))
        self.noise_row.connect("notify::selected", self._on_noise)
        tracks.add(self.noise_row)
        self.tunnel_row = Adw.SwitchRow(
            title="Signal Loss",
            subtitle="No position from 40 % to 50 % of the track, like "
                     "a tunnel", active=window.settings.tunnel)
        self.tunnel_row.connect("notify::active", self._on_tunnel)
        tracks.add(self.tunnel_row)
        self.recorded_row = Adw.SwitchRow(
            title="Recorded Signal",
            subtitle="Signal loss and accuracy as in the recording, if "
                     "it has them",
            active=window.settings.recorded)
        self.recorded_row.connect("notify::active", self._on_recorded)
        tracks.add(self.recorded_row)
        page.add(tracks)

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

    def _on_gpsd(self, row, _pspec):
        self.window.settings.gpsd = row.get_active()
        self.window.save_settings()
        self.window.simulation.set_gpsd(row.get_active())
        self._gpsd_subtitle()

    def _gpsd_subtitle(self):
        simulation = self.window.simulation
        if simulation.gpsd_error and simulation.gpsd_enabled:
            text = f"Port {gpsd.PORT} is in use, probably by gpsd"
        else:
            text = (f"For apps that read gpsd instead of the location "
                    f"service, on localhost port {gpsd.PORT}")
        self.gpsd_row.set_subtitle(text)

    def _on_noise(self, row, _pspec):
        self.window.settings.noise = pb.NOISE_CHOICES[row.get_selected()]
        self.window.save_settings()

    def _on_tunnel(self, row, _pspec):
        self.window.settings.tunnel = row.get_active()
        self.window.save_settings()

    def _on_recorded(self, row, _pspec):
        self.window.settings.recorded = row.get_active()
        self.window.save_settings()

    def _on_style(self, style):
        self.window.settings.style = style
        self.window.save_settings()
