"""The application: actions, style sheet, the simulation (stopped on
quit, Stop from its notification; it keeps the app running in the
background after the window is closed), "Report a Problem…", What's New
after an update and the About dialog."""
import logging
import os
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from mirage import (APP_ID, NAME, NIGHTLY, REPO, REPO_URL,  # noqa: E402
                    SUPPORT_URL, VERSION_LABEL)

log = logging.getLogger("mirage")

# The release notes for a run from the source tree; the installed app
# reads those of its own id (phosh_toolkit.release_notes.find).
SOURCE_METAINFO = (Path(__file__).resolve().parent.parent / "data"
                   / "de.nexumia.Mirage.metainfo.xml")


class Application(Adw.Application):
    def __init__(self):
        # Command line options reach the running instance (mirage/cli.py).
        super().__init__(application_id=APP_ID,
                         flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.settings_store = None
        self.simulation = None
        self.whats_new = None
        self.held = False
        for name, callback in (("about", self._on_about),
                               ("preferences", self._on_preferences),
                               ("stop-simulation", self._on_stop_simulation),
                               ("show-places", self._on_show("places")),
                               ("show-tracks", self._on_show("tracks")),
                               ("show-search", self._on_show("search")),
                               ("quit", self._on_quit)):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", callback)
            self.add_action(action)
        # The command line's --position and --track as actions, for
        # scripts over D-Bus (`gapplication action`) and the screenshots.
        for name, kind, callback in (
                ("simulate-position", "(dd)", self._on_simulate_position),
                ("play-track", "s", self._on_play_track)):
            action = Gio.SimpleAction.new(name, GLib.VariantType(kind))
            action.connect("activate", callback)
            self.add_action(action)
        self.set_accels_for_action("app.quit", ["<Control>q"])
        self.set_accels_for_action("app.preferences", ["<Control>comma"])
        self.set_accels_for_action("app.show-places", ["<Control>p"])
        self.set_accels_for_action("app.show-tracks", ["<Control>t"])
        self.set_accels_for_action("win.search", ["<Control>f"])

    def do_startup(self):
        Adw.Application.do_startup(self)
        display = Gdk.Display.get_default()
        css = Gtk.CssProvider()
        css.load_from_path(str(Path(__file__).with_name("style.css")))
        Gtk.StyleContext.add_provider_for_display(
            display, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        # The app's symbolic icon, also when run from the source tree.
        icons = Path(__file__).resolve().parent.parent / "data" / "icons"
        if icons.is_dir():
            Gtk.IconTheme.get_for_display(display).add_search_path(str(icons))
        from phosh_toolkit import feedback, style, whats_new

        from mirage import settings
        from mirage.simulation import Simulation
        self.settings_store = settings.Store()
        saved = self.settings_store.load()
        style.apply(saved.style)
        self.simulation = Simulation(self, accuracy=saved.accuracy,
                                     gpsd=saved.gpsd)
        self.simulation.connect("changed", self._on_simulation_changed)
        from mirage import demo
        self.demo_reader = demo.start_reader()
        # "Report a Problem…" (phosh-toolkit docs/feedback.md).
        feedback.install(self, repo=REPO, app_name=NAME, version=VERSION_LABEL)
        # What an update brought (phosh-toolkit docs/shared-connection.md).
        self.whats_new = whats_new.install(self, source=SOURCE_METAINFO)

    def do_activate(self):
        from mirage.window import Window
        window = self.props.active_window
        if window is None:
            window = Window(self, self.settings_store)
            if NIGHTLY:
                window.add_css_class("devel")
            self.simulation.claim()
            window.present()
            # After present(): the location portal needs the window's
            # exported handle, which exists only once it is realized.
            if self.simulation.running:
                window.map_page.resume()
        else:
            window.present()
        # Shows its toast once, on the first start after an update.
        self.whats_new.announce(window.toasts.add_toast)

    def do_command_line(self, command_line):
        from mirage import cli
        try:
            command = cli.parse(command_line.get_arguments()[1:])
        except cli.CliError as error:
            command_line.printerr_literal(f"mirage: {error}\n")
            return 2
        if command.stop:
            # No window: with none open the app quits after Stop, which
            # gives GeoClue the phone's GPS back.
            self.simulation.stop()
            return 0
        self.activate()
        if command.empty:
            return 0
        try:
            self.run_command(command, command_line.get_cwd())
        except (ValueError, OSError, GLib.Error) as error:
            from mirage import host_setup
            command_line.printerr_literal(
                f"mirage: {host_setup.explain(error)}\n")
            return 1
        return 0

    def run_command(self, command, cwd=None):
        """Raises ValueError, OSError or GLib.Error with a message."""
        from mirage import playback as pb
        from mirage import track_files
        if command.stop:
            self.simulation.stop()
            return
        window = self._window()
        page = window.map_page
        if command.position:
            page.set_point(*command.position, center=True)
            self.simulation.start(*command.position)
            page.watch_reported()
            return
        track_id = None
        if command.play:
            path = Path(cwd or ".") / command.play
            tracks = track_files.parse(path.read_bytes(), path.stem).tracks
            if not tracks:
                raise ValueError(f"No track in {command.play}")
            track = tracks[0]
        else:
            found = [(i, t) for i, t in window.tracks.list()
                     if t.name == command.track]
            if not found:
                raise ValueError(f"No saved track named “{command.track}”")
            track_id, track = found[0]
        page.select_track(track_id, track)
        settings = window.settings
        playback = pb.Playback(
            track, speed=None if command.speed is None else command.speed / 3.6,
            multiplier=command.multiplier, loop=command.loop,
            realism=pb.realism(settings.noise, settings.tunnel,
                               settings.recorded))
        page.playback_bar.playback = playback
        self.simulation.play(playback)
        page.watch_reported()

    def do_shutdown(self):
        # Never leave GeoClue fed after the app is gone.
        if self.simulation is not None:
            self.simulation.close()
        Adw.Application.do_shutdown(self)

    def _on_simulation_changed(self, simulation):
        """A running simulation holds the app: closing the window leaves
        it running in the background, with its notification and Stop.
        Stop releases it; without a window the app then quits, which
        gives GeoClue the phone's GPS back."""
        if simulation.running and not self.held:
            self.hold()
            self.held = True
        elif not simulation.running and self.held:
            self.held = False
            self.release()

    def _on_stop_simulation(self, *_):
        if self.simulation is not None:
            self.simulation.stop()

    def _on_show(self, page):
        """Opens a page of the window (app.* so D-Bus can reach it)."""
        def show(*_):
            self.activate()
            self._window().activate_action(f"win.{page}", None)
        return show

    def _on_simulate_position(self, _action, value):
        from mirage import cli
        self._run_action(cli.Command(position=tuple(value.unpack())))

    def _on_play_track(self, _action, value):
        from mirage import cli
        self._run_action(cli.Command(track=value.get_string()))

    def _run_action(self, command):
        self.activate()
        try:
            self.run_command(command)
        except (ValueError, OSError, GLib.Error) as error:
            from mirage import host_setup
            log.warning("%s", host_setup.explain(error))

    def _window(self):
        return self.props.active_window

    def _on_quit(self, *_):
        self.quit()

    def _on_preferences(self, *_):
        window = self._window()
        if window:
            from mirage.preferences import PreferencesDialog
            PreferencesDialog(window).present(window)

    def _on_about(self, *_):
        self.about_dialog().present(self._window())

    def about_dialog(self):
        from phosh_toolkit import feedback, release_notes
        dialog = Adw.AboutDialog(
            application_name=NAME,
            application_icon=APP_ID,
            version=VERSION_LABEL,
            developer_name="suitably",
            website=REPO_URL,
            issue_url=feedback.issue_url(REPO, VERSION_LABEL),
            license_type=Gtk.License.AGPL_3_0,
            comments="A simulated position or track for testing "
                     "location and navigation apps.",
        )
        dialog.add_link("Support Development", SUPPORT_URL)
        release_notes.add_to(dialog, APP_ID, SOURCE_METAINFO)
        return dialog


def main(argv):
    # MIRAGE_DEBUG=1 logs more.
    logging.basicConfig(format="mirage: %(name)s: %(message)s")
    if os.environ.get("MIRAGE_DEBUG"):
        log.setLevel(logging.DEBUG)
    from mirage import demo
    demo.setup()
    return Application().run(argv)
