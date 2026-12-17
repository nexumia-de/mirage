"""Coordinates typed or pasted by the user: decimal degrees
(`52.5163, 13.3777`, also with a space or semicolon) and `geo:` URIs
(RFC 5870, `geo:52.5163,13.3777;u=10`). Formatting for display. No GTK."""
import re

_NUMBER = r"[-+]?\d+(?:\.\d+)?"
_PAIR = re.compile(rf"^\s*({_NUMBER})\s*[,; ]\s*({_NUMBER})\s*$")


def parse(text):
    """(latitude, longitude) in degrees; ValueError if `text` is neither
    form or out of range."""
    text = text.strip()
    if text.lower().startswith("geo:"):
        # Drop parameters (;u=, ;crs=) and a query (?z=); the third
        # number, if any, is altitude.
        body = re.split(r"[;?]", text[4:], maxsplit=1)[0]
        parts = body.split(",")
        if len(parts) not in (2, 3):
            raise ValueError("A geo: URI needs latitude and longitude")
        text = f"{parts[0]},{parts[1]}"
    match = _PAIR.match(text)
    if not match:
        raise ValueError("Enter latitude and longitude, like 52.5163, 13.3777")
    latitude, longitude = float(match[1]), float(match[2])
    if not -90 <= latitude <= 90:
        raise ValueError("Latitude must be between -90 and 90")
    if not -180 <= longitude <= 180:
        raise ValueError("Longitude must be between -180 and 180")
    return latitude, longitude


def format(latitude, longitude):
    """Six decimals: about 0.1 m, enough to paste back exactly."""
    return f"{latitude:.6f}, {longitude:.6f}"


def short(latitude, longitude):
    """Five decimals (about 1 m) for the status line; format() is for
    text that is pasted back."""
    return f"{latitude:.5f}, {longitude:.5f}"
