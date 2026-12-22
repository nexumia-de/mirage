"""Mirage: a simulated location or track for the apps on a Phosh phone."""

try:
    from mirage.config import APP_ID, BUILD_LABEL
except ImportError:  # run from the source tree, config.py is not built
    APP_ID = "de.nexumia.Mirage"
    BUILD_LABEL = ""
VERSION = "1.1.0"
# The nightly app is built from every push to main.
NIGHTLY = APP_ID.endswith(".Devel")
NAME = "Location Simulator (Nightly)" if NIGHTLY else "Location Simulator"
# About dialog, e.g. "0.1.0 (main · 8534d2c)" for a nightly build.
VERSION_LABEL = f"{VERSION} ({BUILD_LABEL})" if BUILD_LABEL else VERSION
REPO = "nexumia-de/mirage"
REPO_URL = f"https://github.com/{REPO}"
# Sent with every request (OpenStreetMap tiles, place search, routing
# service).
USER_AGENT = f"Mirage/{VERSION} (+{REPO_URL})"
# Voluntary support for development (phosh-toolkit docs/support.md).
SUPPORT_URL = "https://liberapay.com/suitably"
