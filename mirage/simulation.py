"""The running simulation: the feeder with the chosen point or a track
being played, and the notification that says so and offers Stop while
it runs (never leave a simulation running unnoticed). Once a window
opens or a simulation starts, GeoClue is asked to take the socket
instead of the phone's GPS until the app quits (geoclue_mode). Gio
only, no GTK."""
import logging
import os

from gi.repository import Gio, GLib, GObject

from mirage import coordinates, geoclue_mode, host_setup, nmea
from mirage.feeder import Feeder
from mirage.gpsd_server import GpsdServer

log = logging.getLogger("mirage.simulation")

NOTIFICATION_ID = "simulation"
STOP_ACTION = "app.stop-simulation"


class Simulation(GObject.Object):
    """`changed` after start, stop, a new point or a reader (GeoClue)
    connecting or leaving; `tick` every second while a track plays."""

    __gsignals__ = {"changed": (GObject.SignalFlags.RUN_FIRST, None, ()),
                    "tick": (GObject.SignalFlags.RUN_FIRST, None, ())}

    def __init__(self, app, path=None,
                 accuracy=nmea.DEFAULT_ACCURACY, gpsd=True, gpsd_port=None):
        super().__init__()
        self.app = app
        self.accuracy = accuracy
        self.point = None           # (latitude, longitude)
        self.playback = None        # playback.Playback while a track plays
        self.last_fix = None
        path = path or host_setup.SOCKET_PATH
        self.claimed = False
        self.feeder = Feeder(path)
        self.feeder.connect("readers-changed", lambda *_: self.emit("changed"))
        # Apps that read gpsd get the same stream (docs/gpsd.md).
        self.gpsd = GpsdServer() if gpsd_port is None else GpsdServer(gpsd_port)
        self.gpsd_enabled = gpsd
        self.gpsd_error = None
        self.feeder.connect("position",
                            lambda _feeder, fix: self.gpsd.report(fix))

    def claim(self):
        """Opens the socket, then asks the host to give GeoClue the
        socket instead of the phone's GPS. Called when a window opens, so
        GeoClue's restart (which drops the apps that are open) happens
        before the app under test is opened and Stop/Start keep the
        connections; Start and Play call it too for a start without a
        window (a no-op once claimed). Not at process start: a D-Bus
        activation that only delivers a notification action must not
        switch GeoClue.

        The socket must exist before GeoClue restarts: on the phone a
        failed first connect was never retried (issue #40). If it cannot
        be created (no host setup yet, or a stale socket of another user
        in the way), GeoClue is left alone, the window still opens and
        the next Start or Play tries again and reports the error.

        The gpsd port opens here too, independent of the socket."""
        self.open_gpsd()
        try:
            self.feeder.open()
        except (GLib.Error, OSError) as error:
            log.debug("not claiming GeoClue: %s", error)
            return
        self.claimed = True
        geoclue_mode.request(geoclue_mode.MIRAGE,
                             os.path.dirname(self.feeder.path))

    def set_gpsd(self, enabled):
        """Opens or closes the gpsd port; while closed the app does not
        claim it at the next window either."""
        self.gpsd_enabled = enabled
        if enabled:
            self.open_gpsd()
        else:
            self.gpsd.close()
            self.gpsd_error = None

    def open_gpsd(self):
        """Opens the gpsd port if enabled. If it is taken (a real gpsd
        runs), `gpsd_error` says so and the simulation runs without."""
        if not self.gpsd_enabled:
            return
        try:
            self.gpsd.open()
            self.gpsd_error = None
        except GLib.Error as error:
            log.debug("no gpsd port: %s", error.message)
            self.gpsd_error = error.message

    @property
    def running(self):
        return self.feeder.running

    @property
    def idle_readers(self):
        """Readers that got a position and are still connected after
        Stop: GeoClue keeps that position for the apps that are open."""
        return 0 if self.running else self.feeder.fed_readers

    @property
    def readers(self):
        return self.feeder.readers

    def start(self, latitude, longitude):
        """Raises GLib.Error or OSError if the socket cannot be created."""
        self.point = (latitude, longitude)
        self.playback = None
        self.feeder.source = None
        self.claim()
        self.feeder.start(self._fix())
        self._notify()
        self.emit("changed")

    def play(self, playback):
        """Plays `playback` (a playback.Playback) from where it stands.
        Raises GLib.Error or OSError like start()."""
        self.playback = playback
        playback.accuracy = self.accuracy
        self.last_fix = playback.fix()
        self.feeder.source = self._next
        self.claim()
        self.feeder.start(self.last_fix)
        self._notify()
        self.emit("changed")

    def _next(self):
        seconds = self.feeder.interval_ms / 1000
        self.last_fix = self.playback.advance(seconds)
        self.emit("tick")
        return self.last_fix

    def move(self, latitude, longitude):
        self.point = (latitude, longitude)
        if self.running and self.playback is not None:
            return
        if self.running:
            self.feeder.fix = self._fix()
            self._notify()
        self.emit("changed")

    def set_accuracy(self, accuracy):
        self.accuracy = accuracy
        if self.playback is not None:
            self.playback.accuracy = accuracy
        elif self.running:
            self.feeder.fix = self._fix()

    def stop(self):
        if not self.running:
            return
        self.feeder.stop()
        self.feeder.source = None
        self.playback = None
        self.last_fix = None
        self.app.withdraw_notification(NOTIFICATION_ID)
        self.emit("changed")

    def close(self):
        """Stops and closes the socket; on quit only. After `stop()` it
        stays open so apps that stayed open see the next start. Gives
        GeoClue the phone's GPS back if this process claimed it."""
        self.stop()
        self.feeder.close()
        self.gpsd.close()
        if self.claimed:
            geoclue_mode.request(geoclue_mode.GPS,
                                 os.path.dirname(self.feeder.path))

    def _fix(self):
        # Standing still: speed 0, heading unknown.
        return nmea.Fix(*self.point, accuracy=self.accuracy, speed=0.0)

    def _notify(self):
        notification = Gio.Notification.new("Simulating the location")
        if self.playback is not None:
            body = f"Apps on this device follow “{self.playback.track.name}”"
        else:
            body = "Apps on this device see " + coordinates.format(*self.point)
        notification.set_body(body)
        notification.add_button("Stop", STOP_ACTION)
        self.app.send_notification(NOTIFICATION_ID, notification)
