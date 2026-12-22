"""NMEA 0183 sentences for GeoClue: GGA (position, accuracy, altitude)
and RMC (speed, heading). What GeoClue reads of them, and how it turns
HDOP into accuracy, is in docs/geoclue.md. No GTK, no GLib."""
from dataclasses import dataclass
from datetime import datetime, timezone

# Metres per second in one knot (RMC gives speed in knots).
KNOT = 1852 / 3600

# GeoClue maps HDOP to accuracy in steps (get_accuracy_from_hdop):
# HDOP <= 1 -> 0 m, <= 2 -> 1 m, <= 5 -> 3 m, <= 10 -> 50 m,
# <= 20 -> 100 m, above -> 300 m. These are the accuracies an NMEA
# source can report, with the HDOP that yields each.
ACCURACY_HDOP = ((1, 2.0), (3, 5.0), (50, 10.0), (100, 20.0), (300, 25.0))
ACCURACIES = tuple(accuracy for accuracy, _ in ACCURACY_HDOP)
DEFAULT_ACCURACY = 3


@dataclass(frozen=True)
class Fix:
    """A position to report. Speed in m/s, heading in degrees from
    north, altitude in metres above sea level; None for unknown."""
    latitude: float
    longitude: float
    accuracy: float = DEFAULT_ACCURACY
    altitude: float | None = None
    speed: float | None = None
    heading: float | None = None

    def __post_init__(self):
        if not -90 <= self.latitude <= 90:
            raise ValueError(f"latitude {self.latitude} out of range")
        if not -180 <= self.longitude <= 180:
            raise ValueError(f"longitude {self.longitude} out of range")


def hdop(accuracy):
    """The HDOP for which GeoClue reports the smallest accuracy that is
    not better than `accuracy` metres."""
    for step, value in ACCURACY_HDOP:
        if accuracy <= step:
            return value
    return ACCURACY_HDOP[-1][1]


def accuracy(hdop):
    """The step of ACCURACIES an app gets for a recorded HDOP. The best
    is 1 m: GeoClue's 0 m for an HDOP up to 1 would say "exact"."""
    for step, value in ACCURACY_HDOP:
        if hdop <= value:
            return step
    return ACCURACY_HDOP[-1][0]


def checksum(body):
    """XOR of all characters between `$` and `*`."""
    value = 0
    for char in body.encode("ascii"):
        value ^= char
    return value


def sentence(body):
    """`body` framed as a sentence: `$body*CS` and CR LF."""
    return f"${body}*{checksum(body):02X}\r\n"


def _angle(value, degree_digits, positive, negative):
    """(D)DDMM.MMMMM and the hemisphere letter."""
    # Round in whole units of 1e-5 minutes so minutes never read 60.
    units = round(abs(value) * 60 * 100000)
    degrees, rest = divmod(units, 60 * 100000)
    minutes = rest / 100000
    text = f"{degrees:0{degree_digits}d}{minutes:08.5f}"
    return text, negative if value < 0 else positive


def _time(when):
    return when.strftime("%H%M%S.") + f"{when.microsecond // 10000:02d}"


def _number(value, digits=1):
    return "" if value is None else f"{value:.{digits}f}"


def gga(fix, when):
    lat, ns = _angle(fix.latitude, 2, "N", "S")
    lon, ew = _angle(fix.longitude, 3, "E", "W")
    # Quality 1 (GPS fix), 8 satellites: GeoClue ignores quality 0 only.
    return sentence(",".join((
        "GPGGA", _time(when), lat, ns, lon, ew, "1", "08",
        f"{hdop(fix.accuracy):.1f}", _number(fix.altitude), "M",
        "0.0", "M", "", "")))


def rmc(fix, when):
    lat, ns = _angle(fix.latitude, 2, "N", "S")
    lon, ew = _angle(fix.longitude, 3, "E", "W")
    speed = None if fix.speed is None else fix.speed / KNOT
    heading = None if fix.heading is None else fix.heading % 360
    return sentence(",".join((
        "GPRMC", _time(when), "A", lat, ns, lon, ew,
        _number(speed), _number(heading), when.strftime("%d%m%y"),
        "", "", "A")))


def sentences(fix, when=None):
    """GGA and RMC of one fix, to be written in one go: GeoClue combines
    the sentences it finds in its buffer at once."""
    when = when or datetime.now(timezone.utc)
    return gga(fix, when) + rmc(fix, when)
