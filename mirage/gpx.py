"""GPX 1.0/1.1 reader: tracks (`trk`), routes (`rte`) and waypoints
(`wpt`). Times are kept where the file has them; tracks without times
are played at a set speed. No GTK."""
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(frozen=True)
class Point:
    latitude: float
    longitude: float
    elevation: float | None = None
    time: float | None = None       # seconds since the epoch


@dataclass
class Track:
    name: str
    points: list = field(default_factory=list)

    @property
    def timed(self):
        """True if every point has a time and they never go back."""
        times = [p.time for p in self.points]
        return (len(times) > 1 and None not in times
                and all(b >= a for a, b in zip(times, times[1:]))
                and times[-1] > times[0])


@dataclass
class Gpx:
    tracks: list = field(default_factory=list)      # Track, routes included
    waypoints: list = field(default_factory=list)   # (name, Point)


class GpxError(ValueError):
    pass


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _children(element, name):
    return [child for child in element if _local(child.tag) == name]


def _text(element, name):
    for child in _children(element, name):
        if child.text and child.text.strip():
            return child.text.strip()
    return None


def _time(text):
    if text is None:
        return None
    try:
        value = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.timestamp()


def _point(element):
    try:
        latitude = float(element.get("lat"))
        longitude = float(element.get("lon"))
    except (TypeError, ValueError):
        raise GpxError("A point without valid lat and lon") from None
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise GpxError(f"Point out of range: {latitude}, {longitude}")
    elevation = _text(element, "ele")
    try:
        elevation = None if elevation is None else float(elevation)
    except ValueError:
        elevation = None
    return Point(latitude, longitude, elevation, _time(_text(element, "time")))


def parse(data, default_name="Track"):
    """`data`: bytes or str of a GPX file. Raises GpxError."""
    try:
        root = ET.fromstring(data)
    except ET.ParseError as error:
        raise GpxError(f"Not a GPX file: {error}") from None
    if _local(root.tag) != "gpx":
        raise GpxError("Not a GPX file")
    gpx = Gpx()
    for index, trk in enumerate(_children(root, "trk"), 1):
        points = [_point(p) for seg in _children(trk, "trkseg")
                  for p in _children(seg, "trkpt")]
        name = _text(trk, "name") or f"{default_name} {index}"
        if len(points) >= 2:
            gpx.tracks.append(Track(name, points))
    for index, rte in enumerate(_children(root, "rte"), 1):
        points = [_point(p) for p in _children(rte, "rtept")]
        name = _text(rte, "name") or f"Route {index}"
        if len(points) >= 2:
            gpx.tracks.append(Track(name, points))
    for index, wpt in enumerate(_children(root, "wpt"), 1):
        gpx.waypoints.append(
            (_text(wpt, "name") or f"Waypoint {index}", _point(wpt)))
    if not gpx.tracks and not gpx.waypoints:
        raise GpxError("The file has no track, route or waypoint")
    return gpx


def write(track):
    """A GPX 1.1 document of one track, for saved and drawn tracks."""
    gpx = ET.Element("gpx", version="1.1", creator="Mirage",
                     xmlns="http://www.topografix.com/GPX/1/1")
    trk = ET.SubElement(gpx, "trk")
    ET.SubElement(trk, "name").text = track.name
    seg = ET.SubElement(trk, "trkseg")
    for point in track.points:
        pt = ET.SubElement(seg, "trkpt", lat=f"{point.latitude:.7f}",
                           lon=f"{point.longitude:.7f}")
        if point.elevation is not None:
            ET.SubElement(pt, "ele").text = f"{point.elevation:.1f}"
        if point.time is not None:
            ET.SubElement(pt, "time").text = datetime.fromtimestamp(
                point.time, timezone.utc).isoformat().replace("+00:00", "Z")
    return ET.tostring(gpx, encoding="unicode", xml_declaration=True)
