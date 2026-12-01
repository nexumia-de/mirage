"""Mirage's own preferences on disk: the style. No GTK."""
from dataclasses import dataclass

from phosh_toolkit.settings import JsonStore, app_dir

VERSION = 1


@dataclass
class Settings:
    style: str = "system"


def config_dir():
    return app_dir("config", "mirage")


class Store(JsonStore):
    def __init__(self, path=None):
        super().__init__(path or config_dir() / "settings.json", Settings, VERSION)
