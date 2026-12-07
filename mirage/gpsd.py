"""The gpsd JSON protocol for apps that read gpsd instead of GeoClue:
the requests a client sends (`?WATCH`, `?POLL`, `?VERSION`,
`?DEVICES`, `?DEVICE`) and the reports it gets (TPV, SKY, raw NMEA).
Formats as gpsd 3.25 writes them and libgps 3.22 to 3.25 reads them
(docs/gpsd.md). One `Session` per client; no GTK, no GLib."""
import json
from datetime import datetime, timezone

from mirage import nmea

PORT = 2947
# What DEVICES, TPV and SKY name as the receiver.
DEVICE = "mirage"
# The gpsd release whose protocol this follows (3.25: protocol 3.15).
RELEASE = "3.25"
PROTO_MAJOR = 3
PROTO_MINOR = 15
# A request without `;` or newline longer than this is dropped.
MAX_REQUEST = 4096

# The 8 satellites GGA reports, all used, spread over the sky.
SATELLITES = tuple(
    {"PRN": prn, "el": 30 + (prn % 3) * 20, "az": (prn - 1) * 45,
     "ss": 40, "used": True}
    for prn in range(1, 9))


def _iso(when):
    return when.strftime("%Y-%m-%dT%H:%M:%S.") \
        + f"{when.microsecond // 1000:03d}Z"


def _line(report):
    # Compact: libgps finds the class by the text `"class":"TPV"`.
    return json.dumps(report, separators=(",", ":")) + "\r\n"


def version():
    return _line({"class": "VERSION", "release": RELEASE, "rev": "mirage",
                  "proto_major": PROTO_MAJOR, "proto_minor": PROTO_MINOR})


def device(activated):
    return {"class": "DEVICE", "path": DEVICE, "driver": "NMEA0183",
            "activated": _iso(activated), "flags": 1, "native": 0,
            "bps": 4800, "parity": "N", "stopbits": 1, "cycle": 1.0}


def devices(activated):
    return _line({"class": "DEVICES", "devices": [device(activated)]})


def error(message):
    return _line({"class": "ERROR", "message": message})


def tpv(fix, when):
    """Time-position-velocity of `fix`; mode 1 (no fix) for None."""
    report = {"class": "TPV", "device": DEVICE, "mode": 1,
              "time": _iso(when)}
    if fix is None:
        return report
    report["mode"] = 2 if fix.altitude is None else 3
    report.update(ept=0.005, lat=fix.latitude, lon=fix.longitude)
    if fix.altitude is not None:
        # GGA says geoid separation 0, so ellipsoid height = MSL.
        report.update(alt=fix.altitude, altMSL=fix.altitude,
                      altHAE=fix.altitude)
    report.update(epx=float(fix.accuracy), epy=float(fix.accuracy),
                  eph=float(fix.accuracy))
    if fix.heading is not None:
        report["track"] = fix.heading % 360
    if fix.speed is not None:
        report["speed"] = fix.speed
    return report


def sky(fix, when):
    """The satellites GGA claims, with the HDOP it sends."""
    report = {"class": "SKY", "device": DEVICE, "time": _iso(when)}
    if fix is not None:
        report.update(hdop=nmea.hdop(fix.accuracy), nSat=len(SATELLITES),
                      uSat=len(SATELLITES),
                      satellites=[dict(s) for s in SATELLITES])
    return report


class Session:
    """One client: `greeting()` on connect, `feed(text, fix)` for what
    it sends (returns the replies), `report(fix)` once a second for
    what a watching client gets. `fix` is the current position or None
    (stopped or signal lost)."""

    def __init__(self, activated=None):
        self.activated = activated or datetime.now(timezone.utc)
        self.watching = False
        self.json = False
        self.nmea = False
        self.raw = 0
        self._buffer = ""

    @staticmethod
    def greeting():
        return version()

    def feed(self, text, fix, when=None):
        when = when or datetime.now(timezone.utc)
        self._buffer += text
        replies = []
        while True:
            ends = [i for i in (self._buffer.find(";"),
                                self._buffer.find("\n")) if i >= 0]
            if not ends:
                break
            end = min(ends)
            request, self._buffer = (self._buffer[:end].strip(),
                                     self._buffer[end + 1:])
            if request:
                replies.append(self._handle(request, fix, when))
        if len(self._buffer) > MAX_REQUEST:
            self._buffer = ""
            replies.append(error("Request too long"))
        return "".join(replies)

    def report(self, fix, when=None):
        """What a watching client gets for this second: TPV and SKY in
        JSON mode, GGA and RMC in NMEA or raw mode (nothing without a
        fix)."""
        if not self.watching:
            return ""
        when = when or datetime.now(timezone.utc)
        text = ""
        if self.json:
            text += _line(tpv(fix, when)) + _line(sky(fix, when))
        # gpsd copies an NMEA device's sentences to `nmea` and `raw`
        # clients alike.
        if (self.nmea or self.raw) and fix is not None:
            text += nmea.sentences(fix, when)
        return text

    def _handle(self, request, fix, when):
        if request == "?VERSION":
            return version()
        if request == "?DEVICES":
            return devices(self.activated)
        if request == "?DEVICE" or request.startswith("?DEVICE="):
            return _line(device(self.activated))
        if request == "?POLL":
            return self._poll(fix, when)
        if request == "?WATCH":
            return devices(self.activated) + self._watch_state()
        if request.startswith("?WATCH="):
            return self._watch(request[len("?WATCH="):])
        return error(f"Unrecognized request '{request}'")

    def _watch(self, text):
        try:
            policy = json.loads(text)
        except ValueError:
            policy = None
        if not isinstance(policy, dict):
            return error("Invalid WATCH: JSON parse failed")
        raw = policy.get("raw", self.raw)
        if not isinstance(raw, int) or isinstance(raw, bool):
            return error("Invalid WATCH: raw is not an integer")
        # As gpsd: `enable` defaults to true, `json`, `nmea` and `raw`
        # keep their earlier value when left out.
        self.watching = bool(policy.get("enable", True))
        self.json = bool(policy.get("json", self.json))
        self.nmea = bool(policy.get("nmea", self.nmea))
        self.raw = raw
        return devices(self.activated) + self._watch_state()

    def _watch_state(self):
        return _line({"class": "WATCH", "enable": self.watching,
                      "json": self.json, "nmea": self.nmea, "raw": self.raw,
                      "scaled": False, "timing": False, "split24": False,
                      "pps": False})

    def _poll(self, fix, when):
        active = 0 if fix is None else 1
        return _line({"class": "POLL", "time": _iso(when), "active": active,
                      "tpv": [tpv(fix, when)] if active else [],
                      "gst": [],
                      "sky": [sky(fix, when)] if active else []})
