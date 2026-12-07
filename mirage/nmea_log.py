"""Reader of NMEA 0183 logs (`.nmea` recordings of real drives): the
positions of GGA and RMC sentences with a fix, at the times they were
recorded, as one timed track. Details in docs/nmea-logs.md. No GTK."""
import math
import re
from datetime import datetime, timezone

from mirage.gpx import Gpx, Point, Track

DAY = 86400
# A sentence anywhere in a line: loggers often put a time stamp first.
# `$` (or `!`), talker and type, fields, an optional `*` checksum.
_SENTENCE = re.compile(r"[$!]([A-Z]{2}(GGA|RMC)),([^*$!\r\n]*)(\*([0-9A-Fa-f]{2}))?")


class NmeaLogError(ValueError):
    pass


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
    try:
        hours, minutes, seconds = int(text[0:2]), int(text[2:4]), float(text[4:])
    except (ValueError, IndexError):
        return None
    if hours > 23 or minutes > 59 or not 0 <= seconds < 61:
        return None
    return hours * 3600 + minutes * 60 + seconds


def _date(text):
    """ddmmyy as seconds since the epoch at midnight UTC, or None."""
    try:
        day = datetime.strptime(text, "%d%m%y").replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    return day.timestamp()


def _angle(value, hemisphere, degree_digits, limit):
    """(D)DDMM.MMMM and N/S/E/W as signed degrees, or None."""
    if hemisphere not in ("N", "S", "E", "W") or len(value) < degree_digits + 2:
        return None
    try:
        degrees = int(value[:degree_digits])
        minutes = float(value[degree_digits:])
    except ValueError:
        return None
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


def _read(kind, fields):
    """(seconds of day, date or None, latitude, longitude, altitude or
    None) of a sentence with a fix, else None."""
    if kind == "GGA":
        # time, lat, N/S, lon, E/W, quality, satellites, HDOP, altitude, M
        if len(fields) < 9 or fields[5] in ("", "0"):
            return None
        date, altitude = None, _float(fields[8])
        time, lat, ns, lon, ew = fields[0:5]
    else:
        # time, status, lat, N/S, lon, E/W, knots, course, date
        if len(fields) < 9 or fields[1] != "A":
            return None
        date, altitude = _date(fields[8]), None
        time, lat, ns, lon, ew = fields[0], *fields[2:6]
    seconds = _seconds_of_day(time)
    latitude = _angle(lat, ns, 2, 90)
    longitude = _angle(lon, ew, 3, 180)
    if seconds is None or latitude is None or longitude is None:
        return None
    return seconds, date, latitude, longitude, altitude


def _epochs(text):
    """The fixes, one per recorded second (GGA and RMC of the same time
    merged): [seconds of day, date, latitude, longitude, altitude]."""
    epochs = []
    for match in _SENTENCE.finditer(text):
        body, kind, fields, _, given = match.groups()
        if not _checksum_ok(f"{body},{fields}", given):
            continue
        read = _read(kind, fields.split(","))
        if read is None:
            continue
        seconds, date, latitude, longitude, altitude = read
        last = epochs[-1] if epochs else None
        if last is not None and last[0] == seconds:
            last[1] = last[1] if date is None else date
            last[4] = last[4] if altitude is None else altitude
        else:
            epochs.append([seconds, date, latitude, longitude, altitude])
    return epochs


def _times(epochs):
    """Seconds since the epoch of each fix. RMC gives the date; fixes
    before the first date take it too, and a log of GGA only starts on
    1 January 2000. Midnight without a new date moves to the next day."""
    first = next((e[1] for e in epochs if e[1] is not None), None)
    date = _date("010100") if first is None else first
    times, previous = [], None
    for seconds, day, *_ in epochs:
        date = date if day is None else day
        time = date + seconds
        while previous is not None and time < previous - DAY / 2:
            time += DAY
        times.append(time)
        previous = time
    return times


def parse(data, name="Track"):
    """`data`: bytes or str of an NMEA log. Returns a Gpx with one timed
    track named `name`. Raises NmeaLogError."""
    if isinstance(data, bytes):
        data = data.decode("ascii", "replace")
    epochs = _epochs(data)
    points, last = [], None
    for epoch, time in zip(epochs, _times(epochs)):
        if last is not None and time <= last:
            continue            # a repeated or earlier second
        _, _, latitude, longitude, altitude = epoch
        points.append(Point(latitude, longitude, altitude, time))
        last = time
    if len(points) < 2:
        raise NmeaLogError("The file has no NMEA positions with a fix")
    return Gpx(tracks=[Track(name, points)])
