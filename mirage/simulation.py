"""The running simulation: the feeder with the chosen point or a track
being played, and the notification that says so and offers Stop while
it runs (never leave a simulation running unnoticed). Gio only, no
GTK."""
from gi.repository import Gio, GObject

from mirage import coordinates, host_setup, nmea
from mirage.feeder import Feeder

NOTIFICATION_ID = "simulation"
STOP_ACTION = "app.stop-simulation"


class Simulation(GObject.Object):
    """`changed` after start, stop, a new point or a reader (GeoClue)
    connecting or leaving; `tick` every second while a track plays."""

    __gsignals__ = {"changed": (GObject.SignalFlags.RUN_FIRST, None, ()),
                    "tick": (GObject.SignalFlags.RUN_FIRST, None, ())}

    def __init__(self, app, path=host_setup.SOCKET_PATH,
                 accuracy=nmea.DEFAULT_ACCURACY):
        super().__init__()
        self.app = app
        self.accuracy = accuracy
        self.point = None           # (latitude, longitude)
        self.playback = None        # playback.Playback while a track plays
        self.last_fix = None
        self.feeder = Feeder(path)
        self.feeder.connect("readers-changed", lambda *_: self.emit("changed"))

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
        """Raises GLib.Error if the socket cannot be created."""
        self.point = (latitude, longitude)
        self.playback = None
        self.feeder.source = None
        self.feeder.start(self._fix())
        self._notify()
        self.emit("changed")

    def play(self, playback):
        """Plays `playback` (a playback.Playback) from where it stands.
        Raises GLib.Error like start()."""
        self.playback = playback
        playback.accuracy = self.accuracy
        self.last_fix = playback.fix()
        self.feeder.source = self._next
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
        stays open so apps that stayed open see the next start."""
        self.stop()
        self.feeder.close()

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
