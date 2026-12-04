"""NMEA writer, checked against what GeoClue's parser expects
(docs/geoclue.md): field counts, hemispheres, HDOP steps, units."""
from datetime import datetime, timezone

import pytest

from mirage import nmea

WHEN = datetime(2026, 12, 4, 9, 5, 7, 250000, tzinfo=timezone.utc)


def fields(sentence):
    assert sentence.startswith("$") and sentence.endswith("\r\n")
    body, checksum = sentence[1:-2].split("*")
    assert int(checksum, 16) == nmea.checksum(body)
    return body.split(",")


def degrees(text, hemisphere):
    """GeoClue's parse_coordinate_string: minutes are the two digits
    before the dot and the rest."""
    dot = text.index(".")
    value = int(text[:dot - 2]) + float(text[dot - 2:]) / 60
    return -value if hemisphere in "SW" else value


def test_checksum_of_the_textbook_sentence():
    body = "GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,"
    assert nmea.sentence(body).endswith("*47\r\n")


def test_gga_fields_geoclue_reads():
    fix = nmea.Fix(52.516275, 13.377704, accuracy=3, altitude=34.5)
    parts = fields(nmea.gga(fix, WHEN))
    assert len(parts) >= 11
    assert parts[0] == "GPGGA"
    assert parts[1] == "090507.25"
    assert degrees(parts[2], parts[3]) == pytest.approx(52.516275, abs=1e-7)
    assert degrees(parts[4], parts[5]) == pytest.approx(13.377704, abs=1e-7)
    assert parts[6] == "1"           # quality 0 would be ignored
    assert parts[8] == "5.0"         # HDOP <= 5 -> 3 m
    assert parts[9:11] == ["34.5", "M"]


def test_rmc_fields_geoclue_reads():
    fix = nmea.Fix(-33.856784, -151.215297, speed=10.0,
                   heading=-90)
    parts = fields(nmea.rmc(fix, WHEN))
    assert len(parts) >= 12
    assert parts[0] == "GPRMC"
    assert parts[2] == "A"           # V would be ignored
    assert parts[4] == "S" and parts[6] == "W"
    assert degrees(parts[3], parts[4]) == pytest.approx(-33.856784, abs=1e-7)
    assert degrees(parts[5], parts[6]) == pytest.approx(-151.215297, abs=1e-7)
    assert float(parts[7]) * nmea.KNOT == pytest.approx(10.0, abs=0.05)
    assert parts[8] == "270.0"
    assert parts[9] == "041226"


def test_unknown_speed_heading_and_altitude_stay_empty():
    fix = nmea.Fix(1.0, 2.0)
    assert fields(nmea.gga(fix, WHEN))[9] == ""
    rmc = fields(nmea.rmc(fix, WHEN))
    assert rmc[7] == "" and rmc[8] == ""


def test_standing_still_keeps_speed_but_not_a_fake_heading():
    # GeoClue drops both if speed and heading are 0.0.
    rmc = fields(nmea.rmc(nmea.Fix(1.0, 2.0, speed=0.0), WHEN))
    assert rmc[7] == "0.0" and rmc[8] == ""


def test_minutes_never_round_up_to_sixty():
    parts = fields(nmea.gga(nmea.Fix(10.9999999999, 0.0), WHEN))
    assert parts[2] == "1100.00000"


@pytest.mark.parametrize("accuracy, hdop", [
    (0, 2.0), (1, 2.0), (2, 5.0), (3, 5.0), (20, 10.0), (50, 10.0),
    (100, 20.0), (300, 25.0), (1000, 25.0)])
def test_hdop_gives_the_geoclue_accuracy_step(accuracy, hdop):
    assert nmea.hdop(accuracy) == hdop


def test_sentences_are_gga_then_rmc_of_the_same_second():
    text = nmea.sentences(nmea.Fix(1.0, 2.0), WHEN)
    gga, rmc, rest = text.split("\r\n")
    assert gga.startswith("$GPGGA,090507.25,")
    assert rmc.startswith("$GPRMC,090507.25,")
    assert rest == ""


@pytest.mark.parametrize("lat, lon", [(91, 0), (-91, 0), (0, 181)])
def test_out_of_range_is_refused(lat, lon):
    with pytest.raises(ValueError):
        nmea.Fix(lat, lon)
