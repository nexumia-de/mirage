"""The simulation shows a notification with Stop while it runs and
withdraws it on stop; no GTK."""
import pytest

from mirage import places
from mirage.simulation import NOTIFICATION_ID, STOP_ACTION, Simulation


class FakeApp:
    def __init__(self):
        self.shown = {}

    def send_notification(self, id, notification):
        self.shown[id] = notification

    def withdraw_notification(self, id):
        self.shown.pop(id, None)


@pytest.fixture
def simulation(tmp_path):
    simulation = Simulation(FakeApp(), path=str(tmp_path / "nmea.sock"))
    yield simulation
    simulation.stop()


def test_notification_while_running(simulation):
    changes = []
    simulation.connect("changed", lambda *_: changes.append(1))
    simulation.start(52.5, 13.4)
    assert simulation.running
    assert NOTIFICATION_ID in simulation.app.shown
    simulation.move(48.1, 11.6)
    assert simulation.feeder.fix.latitude == 48.1
    assert simulation.feeder.fix.speed == 0.0
    simulation.stop()
    assert not simulation.running
    assert simulation.app.shown == {}
    assert len(changes) == 3


def test_stop_action_name_matches_the_app_action():
    from mirage.main import Application
    assert STOP_ACTION == "app.stop-simulation"
    assert Application().lookup_action("stop-simulation") is not None


def test_accuracy_change_reaches_the_running_feed(simulation):
    simulation.start(1.0, 2.0)
    simulation.set_accuracy(50)
    assert simulation.feeder.fix.accuracy == 50


def test_places_add_remove_and_undo_in_place():
    store = places.Store()
    store.add(places.place("A", 1.0, 2.0))
    store.add(places.place("B", 3.0, 4.0))
    removed = store.remove(0)
    assert [p["name"] for p in store.load().items] == ["B"]
    store.add(removed, 0)
    assert [p["name"] for p in store.load().items] == ["A", "B"]
