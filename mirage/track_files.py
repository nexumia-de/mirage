"""Reads a file the user imports or plays: GPX, or an NMEA log of a real
drive, told apart by their content. No GTK."""
from mirage import gpx, nmea_log

ERRORS = (gpx.GpxError, nmea_log.NmeaLogError)


def parse(data, name="Track"):
    """`data`: bytes of a GPX file or NMEA log. Returns a gpx.Gpx; raises
    one of ERRORS."""
    head = data.lstrip(b"\xef\xbb\xbf \t\r\n")[:2]
    # GPX starts with "<", in UTF-8 or (with or without a BOM) UTF-16.
    if head[:1] == b"<" or head in (b"\xff\xfe", b"\xfe\xff", b"\x00<"):
        return gpx.parse(data, name)
    if nmea_log.looks_like(data):
        return nmea_log.parse(data, name)
    raise gpx.GpxError("Neither a GPX file nor an NMEA log")
