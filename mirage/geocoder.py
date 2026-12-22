"""Mirage's place search service: Nominatim at the address the project's
data/services.json names (docs/decisions/place-search.md). No GTK."""
from phosh_toolkit.geocode import NOMINATIM_URL, Geocoder
from phosh_toolkit.services import Switch

from mirage import REPO, USER_AGENT

# Read on a phone, so a change on main moves or pauses the search in
# every installed copy.
SWITCH_URL = f"https://raw.githubusercontent.com/{REPO}/main/data/services.json"
# Another server for tests, or "off".
ENV = "MIRAGE_NOMINATIM_URL"

SWITCH = Switch(SWITCH_URL, USER_AGENT, "mirage",
                {"nominatim": NOMINATIM_URL}, env={"nominatim": ENV})
# One for the app: it keeps the results of the session.
GEOCODER = Geocoder(USER_AGENT, lambda: SWITCH.url("nominatim"))
