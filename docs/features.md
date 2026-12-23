---
type: Plan
title: Feature inventory
description: What Mirage will do, grouped by milestone, with the backlog of ideas not scheduled yet.
tags: [plan, features]
generated: { by: claude-code/2.1.333, at: 2026-12-01T07:30:00Z }
---

Each line is a GitHub issue; the [roadmap](roadmap.md) has the goals.

# M0 – Scaffold and the way into GeoClue

- Scaffold from the toolkit skeleton (done with the first commit).
- Verify on the phone how a Flatpak feeds GeoClue and decide
  ([GeoClue](geoclue.md)).

# M1 – A fixed position

- NMEA writer: `GGA`, `RMC` (and `GSA` if GeoClue needs it) from
  position, altitude, speed, heading and accuracy; checksums; no GTK.
- Feeder: serve the sentences to GeoClue the way M0 decided, once a
  second, start and stop.
- Map page: OSM map, tap or long-press to set the point, coordinate
  entry (decimal and `geo:` URI).
- Simulation control: start/stop in the bottom bar, notification with
  Stop while active, stop on quit. The socket and the connections stay
  up until quit, so apps that stay open see the next start.
- Host setup page: detect whether GeoClue is set up for Mirage, show
  the one command with a copy button, check again.
- Check what apps see: GeoClue's position through the location portal
  (`phosh_toolkit.location`) next to the simulated one.
- Saved places with Undo on delete. Undo also refreshes a page that was
  closed and opened again; Delete goes by the place, not its position.
- Place search by name or address ([place search](place-search.md)).

# M2 – Tracks for navigation tests

- GPX import (`trk`, `rte`; `wpt` as places) through the file chooser
  portal, with timestamps if present.
- Playback engine: interpolate at 1 Hz, heading and speed from the
  track, real time from timestamps or a constant speed, multiplier.
- Playback bar: play/pause, speed, progress with seek, loop.
- Draw a route on the map by tapping points: straight segments, or
  along roads on request ([routes along roads](routing.md)).
- Realism options: position noise, accuracy, signal loss for a stretch
  (tunnel), to test rerouting and lost-fix handling; signal loss and
  accuracy of a recording as recorded
  ([recorded signal](recorded-signal.md)).
- Saved tracks library.
- Command line control (`mirage --play track.gpx --speed 50`) for
  scripted tests.

# M3 – First release

- Demo data and store screenshots.
- Release 0.1.0 and listing in phosh-apps.

# Backlog

- Map code shared with Cirro and Vestigia (OSM source, User-Agent,
  track layers) moved into phosh-toolkit when Mirage gets its map.
