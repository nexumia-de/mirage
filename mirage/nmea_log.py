"""Reader of NMEA 0183 logs (`.nmea` recordings of real drives): the
positions of GGA and RMC sentences with a fix, at the times they were
recorded, as one timed track with the HDOP of each fix and the
stretches without one. Details in docs/nmea-logs.md. No GTK."""
import functools
import math
import re
import statistics
from dataclasses import dataclass, replace
from datetime import datetime, timezone

from mirage.gpx import Gpx, Point, Track

DAY = 86400
# A stretch between two fixes in which the receiver reported "no fix" is
# a signal loss if it is longer than this many usual intervals; one in
# which the log is silent only if it is also this many seconds long
# (a few lost lines, or a logger that records rarely, are none).
LOSS_INTERVALS = 1.5
SILENT_INTERVALS, SILENT_SECONDS = 5, 10
# The usual interval of a log that has no two fixes in a row.
DEFAULT_INTERVAL = 1
# A sentence anywhere in a line: loggers often put a time stamp first.
# `$` (or `!`), talker and type, fields, an optional `*` checksum.
_SENTENCE = re.compile(r"[$!]([A-Z]{2}(GGA|RMC)),([^*$!\r\n]*)(\*([0-9A-Fa-f]{2}))?")
_TIME = re.compile(r"\d{6}(\.\d+)?")


class NmeaLogError(ValueError):
    pass


@dataclass
class _Epoch:
    """A recorded second with a fix; None for what no sentence of it
    said. `no_fix`: the receiver reported no fix since the one before."""
    seconds: float                  # of the day
    date: float | None
    latitude: float
    longitude: float
    altitude: float | None
    hdop: float | None
    no_fix: bool = False

    def merge(self, other):
        """Adds what another sentence of the same second says."""
        self.date = self.date if other.date is None else other.date
        if other.altitude is not None:
            self.altitude = other.altitude
        self.hdop = self.hdop if other.hdop is None else other.hdop


def looks_like(data):
    """True if `data` (bytes) holds GGA or RMC sentences."""
    return _SENTENCE.search(data[:65536].decode("ascii", "replace")) is not None


def _checksum_ok(body, given):
    if given is None:
        return True
    value = 0
    for char in body.encode("ascii", "replace"):
        value ^= char
    return value == int(given, 16)


def _seconds_of_day(text):
    """hhmmss(.ss) as seconds since midnight, or None."""
    if not _TIME.fullmatch(text):
        return None
    hours, minutes, seconds = int(text[0:2]), int(text[2:4]), float(text[4:])
    if hours > 23 or minutes > 59 or not 0 <= seconds < 61:
        return None
    return hours * 3600 + minutes * 60 + seconds


@functools.lru_cache(maxsize=64)       # strptime is slow; RMC repeats it
def _date(text):
    """ddmmyy as seconds since the epoch at midnight UTC, or None."""
    try:
        day = datetime.strptime(text, "%d%m%y").replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    return day.timestamp()


def _angle(value, hemisphere, degree_digits, limit):
    """(D)DDMM.MMMM and N/S/E/W as signed degrees, or None."""
    digits = rf"\d{{{degree_digits + 2}}}(\.\d*)?"     # degrees and minutes
    if hemisphere not in ("N", "S", "E", "W") or not re.fullmatch(digits, value):
        return None
    degrees = int(value[:degree_digits])
    minutes = float(value[degree_digits:])
    if minutes >= 60:
        return None
    angle = degrees + minutes / 60
    if angle > limit:
        return None
    return -angle if hemisphere in ("S", "W") else angle


def _float(text):
    try:
        value = float(text)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def _says_no_fix(kind, fields):
    if kind == "GGA":
        return len(fields) >= 9 and fields[5] in ("", "0")
    return len(fields) >= 9 and fields[1] == "V"


def _read(kind, fields):
    """The _Epoch of a sentence with a fix, else None."""
    if kind == "GGA":
        # time, lat, N/S, lon, E/W, quality, satellites, HDOP, altitude, M
        if len(fields) < 9 or fields[5] in ("", "0"):
            return None
        date, altitude, hdop = None, _float(fields[8]), _float(fields[7])
        time, lat, ns, lon, ew = fields[0:5]
    else:
        # time, status, lat, N/S, lon, E/W, knots, course, date
        if len(fields) < 9 or fields[1] != "A":
            return None
        date, altitude, hdop = _date(fields[8]), None, None
        time, lat, ns, lon, ew = fields[0], *fields[2:6]
    seconds = _seconds_of_day(time)
    latitude = _angle(lat, ns, 2, 90)
    longitude = _angle(lon, ew, 3, 180)
    if seconds is None or latitude is None or longitude is None:
        return None
    if hdop is not None and hdop <= 0:
        hdop = None
    return _Epoch(seconds, date, latitude, longitude, altitude, hdop)


def _epochs(text):
    """The fixes as _Epochs, one per recorded second (GGA and RMC of the
    same time merged). When the log has checksums, a sentence without
    one is cut off (the last line of a logger that lost power) and
    skipped."""
    epochs = []
    no_fix = set()      # the times (None: without one) since the last fix
    matches = [match.groups() for match in _SENTENCE.finditer(text)]
    checked = any(given is not None for *_, given in matches)
    for body, kind, fields, _, given in matches:
        if checked and given is None:
            continue
        if not _checksum_ok(f"{body},{fields}", given):
            continue
        values = fields.split(",")
        epoch = _read(kind, values)
        if epoch is None:
            if _says_no_fix(kind, values):
                no_fix.add(_seconds_of_day(values[0]))
        elif epochs and epochs[-1].seconds == epoch.seconds:
            epochs[-1].merge(epoch)
        else:
            # Some receivers send status V beside a valid GGA: a second
            # with a fix has one, whatever its other sentence says.
            fixed = {epoch.seconds, epochs[-1].seconds if epochs else None}
            epoch.no_fix = bool(no_fix - fixed)
            no_fix = set()
            epochs.append(epoch)
    return epochs


def _near(seconds, reference):
    """A time of day (seconds) on the day that puts it within 12 hours
    of `reference` (seconds since the epoch)."""
    return seconds + DAY * round((reference - seconds) / DAY)


def _times(epochs):
    """Seconds since the epoch of each fix. A fix with an RMC date is at
    that date. A fix without one is within 12 hours of the fix before it
    (so midnight moves it to the next day), and fixes before the first
    date count back from that fix the same way. A log of GGA only starts
    on 1 January 2000."""
    if not epochs:
        return []
    times = [None] * len(epochs)
    start = next((i for i, e in enumerate(epochs) if e.date is not None), 0)
    seconds, date = epochs[start].seconds, epochs[start].date
    times[start] = (_date("010100") if date is None else date) + seconds
    for index in range(start + 1, len(epochs)):
        seconds, date = epochs[index].seconds, epochs[index].date
        times[index] = (seconds + date if date is not None
                        else _near(seconds, times[index - 1]))
    for index in range(start - 1, -1, -1):
        times[index] = _near(epochs[index].seconds, times[index + 1])
    return times


def _mark_losses(points, no_fix):
    """`points` with `after_loss` set where the recording lost its
    signal. `no_fix`: for each point, whether the receiver reported no
    fix since the point before."""
    intervals = [b.time - a.time for a, b in zip(points, points[1:])]
    # Without the losses: in poor reception they are the majority.
    steady = [interval for interval, reported in zip(intervals, no_fix[1:])
              if not reported]
    usual = statistics.median_low(steady) if steady else DEFAULT_INTERVAL
    result = points[:1]
    for point, interval, reported in zip(points[1:], intervals, no_fix[1:]):
        limit = (LOSS_INTERVALS * usual if reported
                 else max(SILENT_INTERVALS * usual, SILENT_SECONDS))
        result.append(replace(point, after_loss=interval > limit))
    return result


def parse(data, name="Track"):
    """`data`: bytes or str of an NMEA log. Returns a Gpx with one timed
    track named `name`. Raises NmeaLogError."""
    if isinstance(data, bytes):
        data = data.decode("ascii", "replace")
    epochs = _epochs(data)
    times = _times(epochs)
    points, last = [], None
    no_fix, reported = [], False
    for index, (epoch, time) in enumerate(zip(epochs, times)):
        reported = reported or epoch.no_fix
        if last is not None and time <= last:
            continue            # a repeated or earlier second
        after = times[index + 1:index + 3]
        if (len(after) == 2 and max(after) < time
                and (last is None or after[0] > last)):
            continue            # a wrong time: the next two are before it
        points.append(Point(epoch.latitude, epoch.longitude,
                            epoch.altitude, time, epoch.hdop))
        no_fix.append(reported)
        last, reported = time, False
    if len(points) < 2:
        raise NmeaLogError("The file has no NMEA positions with a fix")
    return Gpx(tracks=[Track(name, _mark_losses(points, no_fix))])
