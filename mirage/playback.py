"""Playback of a track at 1 Hz: where on the track the vehicle is after
a given time, with speed and heading. Real time from the file's
timestamps (times a multiplier) or a constant speed; pause, seek, loop;
optional noise and a stretch without signal, and the signal loss and
accuracy of a recording as recorded (docs/recorded-signal.md). The caller
advances the clock, so tests need no timers. No GTK."""
import math
import random
from bisect import bisect_right
from dataclasses import dataclass

from mirage import nmea

EARTH_RADIUS_M = 6371008.8
# This close to a point (seconds or metres) counts as at the point, so
# rounding never drops the last fix before a signal loss or the first
# one after it.
AT_POINT = 0.001


def distance(a, b):
    """Great-circle distance in metres between two points."""
    lat1, lat2 = math.radians(a.latitude), math.radians(b.latitude)
    dlat = lat2 - lat1
    dlon = math.radians(b.longitude - a.longitude)
    h = (math.sin(dlat / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2)
    return 2 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(h)))


def bearing(a, b):
    """Initial course from a to b in degrees from north."""
    lat1, lat2 = math.radians(a.latitude), math.radians(b.latitude)
    dlon = math.radians(b.longitude - a.longitude)
    y = math.sin(dlon) * math.cos(lat2)
    x = (math.cos(lat1) * math.sin(lat2)
         - math.sin(lat1) * math.cos(lat2) * math.cos(dlon))
    return math.degrees(math.atan2(y, x)) % 360


def _lerp(a, b, f):
    lon = a.longitude + (b.longitude - a.longitude) * f
    if abs(b.longitude - a.longitude) > 180:      # across the antimeridian
        span = (b.longitude - a.longitude) % 360
        span = span - 360 if span > 180 else span
        lon = (a.longitude + span * f + 180) % 360 - 180
    elevation = None
    if a.elevation is not None and b.elevation is not None:
        elevation = a.elevation + (b.elevation - a.elevation) * f
    return a.latitude + (b.latitude - a.latitude) * f, lon, elevation


@dataclass
class Realism:
    noise_m: float = 0.0            # standard deviation of the position
    # A stretch without fixes (tunnel), as fractions of the track.
    loss_start: float | None = None
    loss_end: float | None = None
    recorded: bool = True           # signal loss and accuracy as recorded
    seed: int | None = None


class Playback:
    """`speed`: None to follow the timestamps, else metres per second.
    `multiplier` speeds up either. `position` is seconds since the start
    of playback (track time, not wall time)."""

    def __init__(self, track, speed=None, multiplier=1.0, loop=False,
                 accuracy=nmea.DEFAULT_ACCURACY, realism=None):
        points = track.points
        if len(points) < 2:
            raise ValueError("A track needs at least two points")
        self.track = track
        self.cumulative = [0.0]
        for a, b in zip(points, points[1:]):
            self.cumulative.append(self.cumulative[-1] + distance(a, b))
        self.length = self.cumulative[-1]
        self.speed = speed
        self.multiplier = multiplier
        self.loop = loop
        self.accuracy = accuracy
        self.realism = realism or Realism()
        self._random = random.Random(self.realism.seed)
        self.position = 0.0
        self.paused = False
        if speed is None and not track.timed:
            raise ValueError("The track has no times; choose a speed")

    @property
    def duration(self):
        """Seconds the whole track takes at multiplier 1."""
        if self.speed is None:
            times = [p.time for p in self.track.points]
            return times[-1] - times[0]
        return self.length / self.speed if self.speed > 0 else math.inf

    @property
    def finished(self):
        return not self.loop and self.position >= self.duration

    @property
    def progress(self):
        """0 … 1 along the track."""
        if self.duration in (0, math.inf):
            return 0.0
        return min(1.0, self.position / self.duration)

    def seek(self, progress):
        self.position = max(0.0, min(1.0, progress)) * self.duration

    def advance(self, seconds):
        """Wall seconds passed; returns the fix to send (None while the
        signal is lost) and moves on unless paused."""
        if not self.paused:
            self.position += seconds * self.multiplier
            if self.position >= self.duration:
                if self.loop and self.duration > 0:
                    self.position %= self.duration
                else:
                    self.position = self.duration
        return self.fix()

    def _segment_at_time(self, t):
        times = [p.time for p in self.track.points]
        target = times[0] + t
        index = max(0, min(len(times) - 2, bisect_right(times, target) - 1))
        a, b = times[index], times[index + 1]
        return self._in_segment(index, target - a, b - a)

    def _segment_at_distance(self, d):
        index = max(0, min(len(self.cumulative) - 2,
                           bisect_right(self.cumulative, d) - 1))
        a, b = self.cumulative[index], self.cumulative[index + 1]
        return self._in_segment(index, d - a, b - a)

    def _in_segment(self, index, offset, span):
        """(index, fraction) `offset` into segment `index`. The ends of
        a stretch without signal belong to the segments beside it: the
        fix there has their speed and heading."""
        if self._lost_after(index):
            if offset <= AT_POINT:
                return (index - 1, 1.0) if index > 0 else (index, 0.0)
            if span - offset <= AT_POINT:
                return ((index + 1, 0.0)
                        if index + 2 < len(self.track.points)
                        else (index, 1.0))
        fraction = 0.0 if span == 0 else offset / span
        return index, max(0.0, min(1.0, fraction))

    def _lost_after(self, index):
        """The recording had no signal between points index and index + 1."""
        return (self.realism.recorded
                and self.track.points[index + 1].after_loss)

    def _segment(self):
        if self.speed is None:
            return self._segment_at_time(self.position)
        return self._segment_at_distance(self.position * self.speed)

    def where(self):
        """(latitude, longitude, elevation, speed m/s, heading)."""
        index, fraction = self._segment()
        a, b = self.track.points[index:index + 2]
        if self.speed is None:
            span = b.time - a.time
            speed = distance(a, b) / span if span > 0 else 0.0
        else:
            speed = self.speed
        if self.paused or (self.finished and not self.loop):
            speed = 0.0
        latitude, longitude, elevation = _lerp(a, b, fraction)
        heading = bearing(a, b) if distance(a, b) > 0 else None
        return latitude, longitude, elevation, speed, heading

    def in_recorded_loss(self):
        """Between two points of a recording that had no signal there."""
        index, fraction = self._segment()
        return self._lost_after(index) and 0 < fraction < 1

    def _accuracy(self):
        """Of the last recorded fix passed, or the chosen one if the
        track has none."""
        index, fraction = self._segment()
        hdop = self.track.points[index + (fraction == 1)].hdop
        if hdop is None or not self.realism.recorded:
            return self.accuracy
        return nmea.accuracy(hdop)

    def in_tunnel(self):
        """In the stretch without signal of the preferences."""
        start, end = self.realism.loss_start, self.realism.loss_end
        return (start is not None and end is not None
                and start <= self.progress < end)

    def fix(self):
        if self.in_tunnel() or self.in_recorded_loss():
            return None
        latitude, longitude, elevation, speed, heading = self.where()
        noise = self.realism.noise_m
        if noise > 0:
            north = self._random.gauss(0, noise)
            east = self._random.gauss(0, noise)
            latitude += math.degrees(north / EARTH_RADIUS_M)
            longitude += math.degrees(
                east / (EARTH_RADIUS_M * max(0.01, math.cos(
                    math.radians(latitude)))))
            latitude = max(-90.0, min(90.0, latitude))
            longitude = (longitude + 180) % 360 - 180
        if speed == 0:
            heading = None
        return nmea.Fix(latitude, longitude, accuracy=self._accuracy(),
                        altitude=elevation, speed=speed, heading=heading)


# Choices of the playback bar: (label, speed in m/s or None for the
# file's times, multiplier). Real-time choices need a timed track.
SPEEDS = (
    ("Real Time", None, 1), ("Real Time ×2", None, 2),
    ("Real Time ×5", None, 5), ("Real Time ×10", None, 10),
    ("Walking, 5 km/h", 5 / 3.6, 1), ("Cycling, 20 km/h", 20 / 3.6, 1),
    ("30 km/h", 30 / 3.6, 1), ("50 km/h", 50 / 3.6, 1),
    ("80 km/h", 80 / 3.6, 1), ("100 km/h", 100 / 3.6, 1),
    ("130 km/h", 130 / 3.6, 1),
)
DEFAULT_SPEED = 7                       # 50 km/h for tracks without times

# Signal loss, if switched on: no fixes from 40 % to 50 % of the track.
TUNNEL = (0.4, 0.5)
NOISE_CHOICES = (0, 5, 15, 50)          # metres


def speeds_for(track):
    """The SPEEDS indices that suit `track`."""
    return [i for i, (_, speed, _) in enumerate(SPEEDS)
            if speed is not None or track.timed]


def realism(noise_m, tunnel, recorded=True):
    start, end = TUNNEL if tunnel else (None, None)
    return Realism(noise_m=noise_m, loss_start=start, loss_end=end,
                   recorded=recorded)


def clock(seconds):
    """m:ss or h:mm:ss."""
    seconds = int(round(seconds)) if seconds != math.inf else 0
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"
