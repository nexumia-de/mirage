"""Mirage's place search service and its switch file, without a display
(docs/place-search.md)."""
import json
from pathlib import Path

import pytest
from phosh_toolkit import services

from mirage import REPO
from mirage.geocoder import ENV, SWITCH, SWITCH_URL

ROOT = Path(__file__).resolve().parents[1]


def test_the_switch_file_names_the_built_in_server():
    data = json.loads((ROOT / "data" / "services.json").read_text())
    assert services.parse(data, SWITCH.defaults) == SWITCH.defaults


def test_the_switch_file_is_read_from_main():
    assert SWITCH_URL == (
        f"https://raw.githubusercontent.com/{REPO}/main/data/services.json")


def test_the_environment_pauses_the_search(monkeypatch):
    monkeypatch.setenv(ENV, "off")
    with pytest.raises(services.ServiceOff):
        SWITCH.url("nominatim")
