"""The settings file: defaults and a round trip."""
import json

from mirage import settings


def test_defaults_without_file():
    assert settings.Store().load().style == "system"


def test_round_trip():
    store = settings.Store()
    saved = store.load()
    saved.style = "dark"
    store.save(saved)
    assert settings.Store().load().style == "dark"


def test_file_of_a_version_without_gpsd(tmp_path):
    """Settings saved by 1.1.0, before the gpsd and Recorded Signal
    switches, keep their values; the switches get their default."""
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"version": 1, "account": {
        "style": "dark", "accuracy": 10, "latitude": 52.5,
        "longitude": 13.4, "zoom": 12.0, "speed": 2, "loop": True,
        "noise": 5, "tunnel": True}}))
    saved = settings.Store(path).load()
    assert saved.gpsd is True and saved.recorded is True
    assert (saved.style, saved.accuracy, saved.latitude, saved.longitude,
            saved.zoom, saved.speed, saved.loop, saved.noise,
            saved.tunnel) == ("dark", 10, 52.5, 13.4, 12.0, 2, True, 5, True)
