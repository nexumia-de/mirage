"""Routes along roads between the points of a drawn route, from the
FOSSGIS OSRM server (docs/routing.md). A request sends the points to
that server, so it is made only when the user asks for it. `Router`
blocks; call it in a worker thread. No GTK."""
import json
import logging
import math
import threading
import time
from dataclasses import dataclass

from gi.repository import GLib
from phosh_toolkit import http

from mirage import USER_AGENT

SERVER = "https://routing.openstreetmap.de"
# The usage policy asks for attribution and a link to fix the map.
ATTRIBUTION = "Routes by FOSSGIS from OpenStreetMap data"
FIX_THE_MAP_URL = "https://www.openstreetmap.org/fixthemap"
# (id in the server's path, words for the status line, menu entry)
PROFILES = (("car", "by car", "By Car"),
            ("bike", "by bike", "By Bike"),
            ("foot", "on foot", "On Foot"))
# The usage policy allows one request per second.
MIN_INTERVAL_S = 1.0
MAX_ANSWER_BYTES = 16 * 1024 * 1024
# OSRM moves every point onto the nearest road, however far away
# (100 km from a point in the sea, tried 2026-12-22); farther than this
# is not the route the user drew.
MAX_SNAP_M = 1000
_CHUNK = 256 * 1024

CANCELLED = http.CANCELLED
NETWORK = "network"             # the server cannot be reached
BUSY = "busy"                   # it refuses for now (429, 5xx)
NO_ROUTE = "no-route"           # no road near a point or between them
FAR = "far"                     # a point far from any road
TOO_BIG = "too-big"             # more than it accepts or Mirage reads
BAD_ANSWER = "bad-answer"       # not what OSRM's documentation says

_MESSAGES = {
    CANCELLED: "Cancelled",
    NETWORK: "Cannot reach the routing service",
    BUSY: "The routing service is busy, try again later",
    NO_ROUTE: "Found no way along roads between these points",
    FAR: "A point is more than 1 km from the nearest road",
    TOO_BIG: "This route is too long for the routing service",
    BAD_ANSWER: "The routing service gave no usable answer",
}
_CODES = {"NoRoute": NO_ROUTE, "NoSegment": NO_ROUTE, "TooBig": TOO_BIG}

log = logging.getLogger("mirage.routing")


class RoutingError(Exception):
    """`kind` is one of the constants above; the text is for the user."""

    def __init__(self, kind):
        super().__init__(_MESSAGES[kind])
        self.kind = kind


@dataclass(frozen=True)
class Route:
    points: tuple               # (latitude, longitude)
    distance: float             # metres


def url(server, profile, points):
    """OSRM's route service; it takes longitude before latitude."""
    if profile not in {name for name, *_ in PROFILES}:
        raise ValueError(f"Unknown profile {profile}")
    coordinates = ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in points)
    return (f"{server}/routed-{profile}/route/v1/driving/{coordinates}"
            "?overview=full&geometries=geojson")


def parse(status, data):
    """The Route in an answer of OSRM's route service."""
    if status == 429 or status >= 500:
        raise RoutingError(BUSY)
    if status in (413, 414):            # an address with many points
        raise RoutingError(TOO_BIG)
    try:
        answer = json.loads(data)
        code = answer["code"]
        if code != "Ok":
            log.warning("the routing service answered %s", str(code)[:40])
            raise RoutingError(_CODES.get(code, BAD_ANSWER))
        best = answer["routes"][0]
        distance = float(best["distance"])
        snapped = [float(w["distance"]) for w in answer.get("waypoints", ())]
        points = tuple((float(lat), float(lon)) for lon, lat, *_
                       in best["geometry"]["coordinates"])
    except (ValueError, TypeError, KeyError, IndexError,
            RecursionError) as error:
        log.warning("cannot read the routing answer (HTTP %d, %s)", status,
                    type(error).__name__)
        raise RoutingError(BAD_ANSWER) from None
    # A comparison with NaN is false, so NaN is refused as well.
    if not (math.isfinite(distance) and distance >= 0
            and all(math.isfinite(d) for d in snapped)
            and all(-90 <= lat <= 90 and -180 <= lon <= 180
                    for lat, lon in points)):
        raise RoutingError(BAD_ANSWER)
    if any(d > MAX_SNAP_M for d in snapped):
        raise RoutingError(FAR)
    if len(set(points)) < 2:
        raise RoutingError(NO_ROUTE)    # all points at the same spot
    return Route(points, distance)


def shared():
    """The app's one Router, so the limit of one request per second
    holds across windows. Main thread."""
    global _shared
    if _shared is None:
        _shared = Router()
    return _shared


_shared = None


class Router:
    def __init__(self, client=None, server=SERVER):
        self.client = client or http.Client(USER_AGENT)
        self.server = server
        self._lock = threading.Lock()
        self._last = -math.inf

    def route(self, profile, points, cancellable=None):
        """Blocking; raises RoutingError. `points`: [(latitude,
        longitude)], at least two."""
        address = url(self.server, profile, points)
        with self._lock:
            time.sleep(max(0.0, self._last + MIN_INTERVAL_S
                           - time.monotonic()))
            if cancellable is not None and cancellable.is_cancelled():
                raise RoutingError(CANCELLED)
            try:
                status, data = self._get(address, cancellable)
            finally:
                self._last = time.monotonic()
        return parse(status, data)

    def _get(self, address, cancellable):
        # open(), not request(): OSRM says in the body of an HTTP 400
        # why there is no route.
        try:
            status, _headers, stream = self.client.open(
                "GET", address, {"Accept": "application/json"},
                cancellable=cancellable)
        except http.HttpError as error:
            # Never the message: it may name the address, which holds
            # the points.
            if error.kind != http.CANCELLED:
                log.warning("routing request failed: %s", error.kind)
                raise RoutingError(NETWORK) from None
            raise RoutingError(CANCELLED) from None
        data = bytearray()
        try:
            while len(data) <= MAX_ANSWER_BYTES:
                chunk = stream.read_bytes(_CHUNK, cancellable)
                if chunk.get_size() == 0:
                    return status, bytes(data)
                data += chunk.get_data()
        except GLib.Error:
            if cancellable is not None and cancellable.is_cancelled():
                raise RoutingError(CANCELLED) from None
            log.warning("the routing answer broke off")
            raise RoutingError(NETWORK) from None
        finally:
            try:
                stream.close(None)
            except GLib.Error:
                pass
        log.warning("the routing answer is too large")
        raise RoutingError(TOO_BIG)
