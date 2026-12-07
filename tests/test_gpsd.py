"""The gpsd protocol as gpsd 3.25 speaks it: requests, replies and the
reports a watching client gets; no sockets."""
import json
from datetime import datetime, timezone

from mirage import gpsd, nmea

WHEN = datetime(2026, 12, 7, 10, 30, 5, 250000, tzinfo=timezone.utc)
FIX = nmea.Fix(52.516275, 13.377704, accuracy=3, speed=13.9, heading=370)


def lines(text):
    assert text.endswith("\r\n")
    return [json.loads(line) for line in text.split("\r\n") if line]


def test_lines_are_compact_with_the_class_first():
    # libgps finds the class by the text `"class":"TPV"`.
    text = gpsd.Session().report(FIX, WHEN)
    assert text == ""
    session = gpsd.Session()
    session.feed('?WATCH={"enable":true,"json":true};', None, WHEN)
    text = session.report(FIX, WHEN)
    assert text.startswith('{"class":"TPV",')
    assert '\r\n{"class":"SKY",' in text


def test_greeting_is_the_version():
    (version,) = lines(gpsd.Session.greeting())
    assert version == {"class": "VERSION", "release": "3.25", "rev": "mirage",
                       "proto_major": 3, "proto_minor": 15}


def test_watch_replies_devices_and_watch_then_reports():
    session = gpsd.Session(activated=WHEN)
    devices, watch = lines(session.feed(
        '?WATCH={"enable":true,"json":true};\n', FIX, WHEN))
    assert devices["class"] == "DEVICES"
    assert devices["devices"][0]["path"] == gpsd.DEVICE
    assert devices["devices"][0]["activated"] == "2026-12-07T10:30:05.250Z"
    assert watch["class"] == "WATCH"
    assert (watch["enable"], watch["json"], watch["nmea"]) == (
        True, True, False)
    tpv, sky = lines(session.report(FIX, WHEN))
    assert tpv == {"class": "TPV", "device": gpsd.DEVICE, "mode": 2,
                   "time": "2026-12-07T10:30:05.250Z", "ept": 0.005,
                   "lat": 52.516275, "lon": 13.377704, "epx": 3.0,
                   "epy": 3.0, "eph": 3.0, "track": 10, "speed": 13.9}
    assert sky["hdop"] == nmea.hdop(3)
    assert sky["uSat"] == sky["nSat"] == len(sky["satellites"]) == 8
    assert all(s["used"] for s in sky["satellites"])


def test_altitude_makes_a_3d_fix():
    fix = nmea.Fix(1.0, 2.0, altitude=34.5)
    tpv = gpsd.tpv(fix, WHEN)
    assert tpv["mode"] == 3
    assert tpv["alt"] == tpv["altMSL"] == tpv["altHAE"] == 34.5
    assert "speed" not in tpv and "track" not in tpv


def test_no_fix_is_mode_1():
    session = gpsd.Session()
    session.feed('?WATCH={"enable":true,"json":true,"nmea":true}', None, WHEN)
    session.feed(";", None, WHEN)
    tpv, sky = lines(session.report(None, WHEN))
    assert tpv == {"class": "TPV", "device": gpsd.DEVICE, "mode": 1,
                   "time": "2026-12-07T10:30:05.250Z"}
    assert "satellites" not in sky


def test_nmea_mode_sends_the_geoclue_sentences():
    session = gpsd.Session()
    session.feed('?WATCH={"enable":true,"nmea":true};', None, WHEN)
    assert session.report(FIX, WHEN) == nmea.sentences(FIX, WHEN)
    # `json` and `nmea` keep their value when left out.
    session.feed('?WATCH={"json":true};', None, WHEN)
    report = session.report(FIX, WHEN)
    assert report.startswith('{"class":"TPV"')
    assert report.endswith(nmea.sentences(FIX, WHEN))


def test_raw_mode_sends_the_sentences_too():
    """gpsd copies an NMEA device's sentences to `raw` clients as to
    `nmea` ones (the `gps` client sends `"raw":1` for WATCH_RARE and
    2 for WATCH_RAW)."""
    session = gpsd.Session()
    (_devices, watch) = lines(session.feed(
        '?WATCH={"enable":true,"raw":1};', None, WHEN))
    assert (watch["raw"], watch["nmea"], watch["json"]) == (1, False, False)
    assert session.report(FIX, WHEN) == nmea.sentences(FIX, WHEN)
    assert session.report(None, WHEN) == ""
    assert "ERROR" in session.feed('?WATCH={"raw":"yes"};', None, WHEN)
    assert session.raw == 1


def test_watch_disable_stops_reports():
    session = gpsd.Session()
    session.feed('?WATCH={"enable":true,"json":true};', FIX, WHEN)
    (_devices, watch) = lines(session.feed('?WATCH={"enable":false};',
                                           FIX, WHEN))
    assert watch["enable"] is False
    assert session.report(FIX, WHEN) == ""


def test_requests_split_across_reads_and_several_at_once():
    session = gpsd.Session()
    assert session.feed("?VERS", FIX, WHEN) == ""
    replies = lines(session.feed("ION;?DEVICES;?DEVICE;?WATCH;", FIX, WHEN))
    assert [r["class"] for r in replies] == [
        "VERSION", "DEVICES", "DEVICE", "DEVICES", "WATCH"]
    assert replies[-1]["enable"] is False


def test_poll():
    session = gpsd.Session()
    (poll,) = lines(session.feed("?POLL;", FIX, WHEN))
    assert poll["active"] == 1
    assert poll["tpv"][0]["lat"] == FIX.latitude
    assert poll["sky"][0]["hdop"] == nmea.hdop(FIX.accuracy)
    (poll,) = lines(session.feed("?POLL;", None, WHEN))
    assert (poll["active"], poll["tpv"], poll["sky"]) == (0, [], [])


def test_errors():
    session = gpsd.Session()
    (error,) = lines(session.feed("?FOO;", FIX, WHEN))
    assert error == {"class": "ERROR", "message": "Unrecognized request '?FOO'"}
    (error,) = lines(session.feed("?WATCH={nonsense;", FIX, WHEN))
    assert error["message"].startswith("Invalid WATCH")
    (error,) = lines(session.feed("x" * (gpsd.MAX_REQUEST + 1), FIX, WHEN))
    assert error["message"] == "Request too long"
    assert lines(session.feed("?VERSION;", FIX, WHEN))[0]["class"] == "VERSION"
