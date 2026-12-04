"""Saved tracks: one GPX file each in the app's data directory (never
uploaded). Imported and drawn tracks are stored the same way. No GTK."""
import os
import re
import uuid
from pathlib import Path

from phosh_toolkit.settings import app_dir

from mirage import gpx


def tracks_dir():
    return app_dir("data", "mirage") / "tracks"


class Store:
    def __init__(self, directory=None):
        self.directory = Path(directory or tracks_dir())

    def list(self):
        """[(id, Track)] by name; unreadable files are skipped."""
        result = []
        if not self.directory.is_dir():
            return result
        for path in self.directory.glob("*.gpx"):
            try:
                data = gpx.parse(path.read_bytes(), path.stem)
            except (OSError, gpx.GpxError):
                continue
            if data.tracks:
                result.append((path.stem, data.tracks[0]))
        return sorted(result, key=lambda item: item[1].name.lower())

    def add(self, track, track_id=None):
        """Saves `track`; returns its id. `track_id` restores a deleted
        one under its old id (Undo)."""
        slug = re.sub(r"[^a-z0-9]+", "-", track.name.lower()).strip("-")
        track_id = track_id or f"{slug[:40] or 'track'}-{uuid.uuid4().hex[:8]}"
        self.directory.mkdir(parents=True, exist_ok=True)
        path = self.directory / f"{track_id}.gpx"
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(gpx.write(track))
        return track_id

    def load(self, track_id):
        return gpx.parse((self.directory / f"{track_id}.gpx").read_bytes(),
                         track_id).tracks[0]

    def remove(self, track_id):
        """Returns the removed track for Undo."""
        track = self.load(track_id)
        (self.directory / f"{track_id}.gpx").unlink()
        return track
