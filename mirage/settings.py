"""Mirage's own preferences on disk: the style, the accuracy to report
where the map was and how tracks play. No GTK."""
from dataclasses import dataclass

from phosh_toolkit.settings import JsonStore, app_dir

from mirage.nmea import DEFAULT_ACCURACY

VERSION = 1


@dataclass
class Settings:
    style: str = "system"
    # Metres; one of nmea.ACCURACIES (the steps GeoClue can report).
    accuracy: int = DEFAULT_ACCURACY
    # The chosen point (None until the user picks one) and the map view.
    latitude: float | None = None
    longitude: float | None = None
    zoom: float = 3.0
    # Serve apps that read gpsd on localhost port 2947 (docs/gpsd.md).
    gpsd: bool = True
    # Tracks: playback.SPEEDS index (None: real time if the track has
    # times), loop, position noise in metres, a tunnel stretch, signal
    # loss and accuracy of a recording as recorded.
    speed: int | None = None
    loop: bool = False
    noise: int = 0
    tunnel: bool = False
    recorded: bool = True


def config_dir():
    return app_dir("config", "mirage")


class Store(JsonStore):
    def __init__(self, path=None):
        super().__init__(path or config_dir() / "settings.json", Settings, VERSION)
