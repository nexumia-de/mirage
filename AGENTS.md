@../phosh-toolkit/agents/core.md
@../phosh-toolkit/agents/gtk-app.md

# Mirage

Location simulator for Phosh: gives the device's location service a
position the user picked or a track played back at a chosen speed, to
test maps and navigation apps.

- App id: `de.nexumia.Mirage`. Visible name: **Location Simulator**
  ([decision](docs/decisions/app-name.md)); the code name Mirage stays
  for the repository, app id, package and docs.
- Plan: [milestones](https://github.com/nexumia-de/mirage/milestones); goals in [docs/roadmap.md](docs/roadmap.md).
- The position reaches apps through GeoClue
  ([docs/geoclue.md](docs/geoclue.md)) and, for apps that read gpsd,
  Mirage's own gpsd stand-in ([docs/gpsd.md](docs/gpsd.md)). Do not
  build on an unverified fact there; verify it (GeoClue or gpsd source
  at a recorded version, or the phone) and record the result in that
  file.
- Core logic (NMEA sentences, GPX reading, playback timing) is GTK-free
  and tested without a display.
- Never leave a simulation running unnoticed: while Mirage feeds a
  position, a notification says so and offers Stop.
- Location data is personal data: tracks stay on the device; no
  analytics, no upload. Two exceptions, each only on the user's action:
  the points of a drawn route go to the routing service when the user
  taps Follow Roads ([routes along roads](docs/routing.md)), and the
  text of a place search goes to Nominatim when the user presses Enter
  ([place search](docs/place-search.md)).
