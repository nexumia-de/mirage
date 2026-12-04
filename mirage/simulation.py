"""The running simulation: the feeder with the chosen point, and the
notification that says so and offers Stop while it runs (never leave a
simulation running unnoticed). Gio only, no GTK."""
from gi.repository import Gio, GObject

from mirage import coordinates, host_setup, nmea
from mirage.feeder import Feeder

NOTIFICATION_ID = "simulation"
STOP_ACTION = "app.stop-simulation"


class Simulation(GObject.Object):
    """`changed` after start, stop, a new point or a reader (GeoClue)
    connecting or leaving."""

    __gsignals__ = {"changed": (GObject.SignalFlags.RUN_FIRST, None, ())}

    def __init__(self, app, path=host_setup.SOCKET_PATH,
                 accuracy=nmea.DEFAULT_ACCURACY):
        super().__init__()
        self.app = app
        self.accuracy = accuracy
        self.point = None           # (latitude, longitude)
        self.feeder = Feeder(path)
        self.feeder.connect("readers-changed", lambda *_: self.emit("changed"))

    @property
    def running(self):
        return self.feeder.running

    @property
    def readers(self):
        return self.feeder.readers

    def start(self, latitude, longitude):
        """Raises GLib.Error if the socket cannot be created."""
        self.point = (latitude, longitude)
        self.feeder.start(self._fix())
        self._notify()
        self.emit("changed")

    def move(self, latitude, longitude):
        self.point = (latitude, longitude)
        if self.running:
            self.feeder.fix = self._fix()
            self._notify()
        self.emit("changed")

    def set_accuracy(self, accuracy):
        self.accuracy = accuracy
        if self.running:
            self.feeder.fix = self._fix()

    def stop(self):
        if not self.running:
            return
        self.feeder.stop()
        self.app.withdraw_notification(NOTIFICATION_ID)
        self.emit("changed")

    def _fix(self):
        # Standing still: speed 0, heading unknown.
        return nmea.Fix(*self.point, accuracy=self.accuracy, speed=0.0)

    def _notify(self):
        notification = Gio.Notification.new("Simulating the location")
        notification.set_body(
            "Apps on this device see " + coordinates.format(*self.point))
        notification.add_button("Stop", STOP_ACTION)
        self.app.send_notification(NOTIFICATION_ID, notification)
