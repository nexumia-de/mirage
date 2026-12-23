"""Saved places: name and coordinates, in the app's data directory
(mode 600, never uploaded). No GTK."""
from dataclasses import dataclass, field

from phosh_toolkit.settings import JsonStore, app_dir

VERSION = 1


@dataclass
class Places:
    # [{"name": str, "latitude": float, "longitude": float}, ...]
    items: list = field(default_factory=list)


def place(name, latitude, longitude):
    return {"name": name, "latitude": latitude, "longitude": longitude}


class Store(JsonStore):
    def __init__(self, path=None):
        super().__init__(path or app_dir("data", "mirage") / "places.json",
                         Places, VERSION)

    def add(self, item, index=None):
        """Insert at `index` (Undo puts a place back where it was);
        returns the index."""
        places = self.load()
        index = len(places.items) if index is None else index
        places.items.insert(index, item)
        self.save(places)
        return index

    def remove(self, item, index):
        """Remove `item`, which was at `index` when the caller read the
        list; of equal places the one there. Returns the index it had
        (for Undo), None if it is already gone."""
        places = self.load()
        if places.items[index:index + 1] != [item]:
            if item not in places.items:
                return None
            index = places.items.index(item)
        del places.items[index]
        self.save(places)
        return index
