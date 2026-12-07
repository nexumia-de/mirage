"""NMEA log import: GGA and RMC with a fix become one timed track at the
recorded times; everything else is skipped."""
import pytest

from mirage import nmea_log, track_files
from mirage.nmea import sentence
from mirage.playback import Playback

# 52°30.0000' N 13°24.0000' E, then 52°30.0600' N (about 111 m north).
LOG = "".join((
    sentence("GPGSV,1,1,00"),
    sentence("GPGGA,095959.00,,,,,0,00,99.9,,M,,M,,"),        # no fix yet
    sentence("GPRMC,095959.00,V,,,,,,,041226,,,N"),
    "2026-12-04 10:00:00 " + sentence("GNRMC,100000.00,A,5230.0000,N,"
                                      "01324.0000,E,0.0,,041226,,,A"),
    sentence("GNGGA,100000.00,5230.0000,N,01324.0000,E,1,09,0.9,34.5,M,"
             "39.0,M,,"),
    sentence("GNGSA,A,3,01,02,03,,,,,,,,,,1.5,0.9,1.2"),
    sentence("GNGGA,100010.00,5230.0600,N,01324.0000,E,1,09,0.9,36.5,M,"
             "39.0,M,,"),
    sentence("GNRMC,100010.00,A,5230.0600,N,01324.0000,E,21.6,0.0,041226,"
             ",,A"),
    "$GNGGA,100015.00,5231.0000,N,01324.0000,E,1,09,0.9,1.0,M,,M,,*00\r\n",
    sentence("GNGGA,100005.00,5230.0300,N,01324.0000,E,1,09,0.9,99.0,M,"
             ",M,,"),                                            # earlier
    sentence("GPRMC,100020.00,A,3352.0000,S,15112.0000,W,21.6,0.0,041226,"
             ",,A"),
))


def test_fixes_become_a_timed_track():
    track, = nmea_log.parse(LOG.encode(), "Drive").tracks
    assert track.name == "Drive" and track.timed
    assert [p.time - track.points[0].time for p in track.points] == [0, 10, 20]
    first, second, third = track.points
    assert (first.latitude, first.longitude) == pytest.approx((52.5, 13.4))
    assert second.latitude == pytest.approx(52.501)
    assert (first.elevation, second.elevation) == (34.5, 36.5)
    assert third.elevation is None
    assert (third.latitude, third.longitude) == pytest.approx(
        (-33.8667, -151.2), abs=1e-4)
    assert first.time == 1796378400       # 2026-12-04T10:00:00Z


def test_plays_at_the_recorded_times():
    track, = nmea_log.parse(LOG).tracks
    playback = Playback(track)
    assert playback.duration == 20
    fix = playback.advance(5)
    assert fix.latitude == pytest.approx(52.5005)
    assert fix.speed == pytest.approx(11.1, abs=0.1)
    assert fix.heading == pytest.approx(0.0)
    assert fix.altitude == pytest.approx(35.5)


def test_gga_only_log_crosses_midnight():
    log = "\n".join(sentence(f"GPGGA,{time},5230.0000,N,01324.{minutes},E,"
                             f"1,08,1.0,10.0,M,,M,,").strip()
                    for time, minutes in (("235958", "0000"),
                                          ("235959.5", "0100"),
                                          ("000001", "0200")))
    track, = nmea_log.parse(log).tracks
    times = [p.time for p in track.points]
    assert times[0] == 946684800 + 86399 - 1      # 2000-01-01T23:59:58Z
    assert [t - times[0] for t in times] == [0, 1.5, 3]


def test_rmc_date_changes_at_midnight():
    log = (sentence("GPRMC,235959,A,5230.0000,N,01324.0000,E,,,311226,,,A")
           + sentence("GPGGA,000000,5230.0010,N,01324.0000,E,1,08,1.0,,M,,"
                      "M,,")
           + sentence("GPRMC,000000,A,5230.0010,N,01324.0000,E,,,010127,,"
                      ",A"))
    first, second = nmea_log.parse(log).tracks[0].points
    assert second.time - first.time == 1


@pytest.mark.parametrize("text", [
    "", "hello\n", sentence("GPGGA,100000,5230.0,N,01324.0,E,0,00,,,M,,M,,"),
    sentence("GPRMC,100000,A,5230.0,N,01324.0,E,,,041226,,,A")])
def test_logs_without_two_fixes_are_refused(text):
    with pytest.raises(nmea_log.NmeaLogError):
        nmea_log.parse(text)


@pytest.mark.parametrize("fields", [
    "GPGGA,100000,9130.0,N,01324.0,E,1,08,1.0,,M,,M,,",     # latitude
    "GPGGA,100000,5260.0,N,01324.0,E,1,08,1.0,,M,,M,,",     # minutes
    "GPGGA,100000,5230.0,X,01324.0,E,1,08,1.0,,M,,M,,",     # hemisphere
    "GPGGA,250000,5230.0,N,01324.0,E,1,08,1.0,,M,,M,,",     # hour
    "GPRMC,100000,A,5230.0,N,18100.0,E,,,041226,,,A",       # longitude
])
def test_impossible_values_are_skipped(fields):
    good = (sentence("GPGGA,100001,5230.0,N,01324.0,E,1,08,1.0,,M,,M,,")
            + sentence("GPGGA,100002,5230.1,N,01324.0,E,1,08,1.0,,M,,M,,"))
    track, = nmea_log.parse(sentence(fields) + good).tracks
    assert len(track.points) == 2


def test_track_files_tell_gpx_and_nmea_apart():
    assert track_files.parse(LOG.encode(), "log").tracks[0].name == "log"
    gpx = (b'\xef\xbb\xbf<gpx><trk><trkseg><trkpt lat="1" lon="2"/>'
           b'<trkpt lat="1" lon="3"/></trkseg></trk></gpx>')
    assert len(track_files.parse(gpx).tracks[0].points) == 2
    with pytest.raises(track_files.ERRORS):
        track_files.parse(b"PK\x03\x04 not a track")
