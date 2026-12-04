"""Mirage's own preferences on disk: the style, the accuracy to report
and where the map was. No GTK."""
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


def config_dir():
    return app_dir("config", "mirage")


class Store(JsonStore):
    def __init__(self, path=None):
        super().__init__(path or config_dir() / "settings.json", Settings, VERSION)
