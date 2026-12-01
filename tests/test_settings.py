"""The settings file: defaults and a round trip."""
from mirage import settings


def test_defaults_without_file():
    assert settings.Store().load().style == "system"


def test_round_trip():
    store = settings.Store()
    saved = store.load()
    saved.style = "dark"
    store.save(saved)
    assert settings.Store().load().style == "dark"
