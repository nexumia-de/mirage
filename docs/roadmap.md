---
type: Plan
title: Roadmap
description: Goals and exit criteria of the milestones M0–M3, the GeoClue path first, then a fixed position, then tracks; the work items are GitHub issues in the milestones linked here.
tags: [plan, roadmap, milestones]
generated: { by: claude-code/2.1.333, at: 2026-12-01T07:30:00Z }
---

# How the plan is tracked

Work items are [issues](https://github.com/nexumia-de/mirage/issues),
grouped by [milestones](https://github.com/nexumia-de/mirage/milestones)
and `area: …` labels; issues without a milestone are the
[backlog](https://github.com/nexumia-de/mirage/issues?q=is%3Aissue+is%3Aopen+no%3Amilestone).
This file keeps only the goals; never add task checklists here. The
workflow is the toolkit's
[planning with issues and milestones](../../phosh-toolkit/docs/planning.md).

# Principle

Prove the way in first. Everything Mirage does is worthless if the
position does not reach other apps, and the Flatpak sandbox limits how
it can ([GeoClue](geoclue.md)). M0 settles that on the phone; M1 then
delivers the simplest useful thing, a fixed position; M2 adds tracks
for navigation tests.

# M0 – Scaffold and the way into GeoClue

[Milestone M0](https://github.com/nexumia-de/mirage/milestone/1)

**Goal**: an empty but installable app, and a verified way for a
Flatpak to feed GeoClue on the phone.

**Exit criteria**: the app scaffolded from the toolkit skeleton with
metadata, manifest, CI, ruleset and tests; a decision record that names
the mechanism (socket, network NMEA or host helper), the one-time host
setup and the Flatpak permissions, verified on the phone with GNOME
Maps showing a hand-written NMEA position.

# M1 – A fixed position

[Milestone M1](https://github.com/nexumia-de/mirage/milestone/2)

**Goal**: pick a place on the map and every location app on the device
shows it until Stop.

**Exit criteria**: GTK-free NMEA writer with tests; the feeder from M0;
map page with OSM tiles to pick a point or enter coordinates; start and
stop with a notification while active; a setup page that detects the
missing host setup and shows the command; the position GeoClue reports
shown next to the simulated one; saved places.

# M2 – Tracks for navigation tests

[Milestone M2](https://github.com/nexumia-de/mirage/milestone/3)

**Goal**: drive a GPX track or a drawn route through the location
service at a chosen speed, to test turn-by-turn navigation.

**Exit criteria**: GPX import (tracks, routes) through the file chooser
portal; playback engine with interpolation, heading and speed at 1 Hz,
real time or a set speed, pause, seek and loop; routes drawn on the
map; playback bar at the bottom (thumb reach); optional GPS noise and
signal loss; command line control for scripted tests.

# M3 – First release

[Milestone M3](https://github.com/nexumia-de/mirage/milestone/4)

**Goal**: version 1.0.0 installable from the shared repository (the
owner chose 1.0.0 over 0.1.0 on 2026-12-06: M0–M2 are complete and
M4 only adds to them).

**Exit criteria**: demo track and store screenshots from recorded data;
release 1.0.0 tagged; the app listed in phosh-apps' `apps.txt`.
