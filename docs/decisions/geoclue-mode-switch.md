---
type: Decision Record
title: Switch GeoClue to the socket only while Mirage is open
description: With systemd, the host setup installs a path unit and a root helper; Mirage writes "mirage" or "gps" into /var/lib/mirage/mode at start and quit, and the helper writes or removes the GeoClue drop-in and restarts GeoClue. The phone's GPS works whenever Mirage is closed.
tags: [decision, geoclue, systemd, setup, gps]
generated: { by: claude-code/2.1.336, at: 2026-12-06T13:00:00Z }
sources:
  - id: locator
    resource: https://gitlab.freedesktop.org/geoclue/geoclue/-/blob/2.8.2/src/gclue-locator.c
    title: GeoClue src/gclue-locator.c at 2.8.2, read 2026-12-06
  - id: geoclue
    resource: ../geoclue.md
    title: GeoClue as the way in
---

# Status

Accepted (2026-12-06), issue #28. Amends
[Feed GeoClue through its NMEA socket](geoclue-nmea-socket.md).

# Context

The NMEA socket and the modem GPS are both priority sources; any
priority fix better than 20 m passes, whichever source sent it, so with
a GPS fix the two alternate[^locator]. The setup therefore turned the
modem GPS off for good, and the owner had to run the setup and the undo
file by hand to get the real GPS back between simulations. GeoClue reads
its configuration only at start[^geoclue]. The sandbox can neither write
`/etc/geoclue/conf.d` nor restart GeoClue without permissions that give
up the sandbox (systemd on the system bus, `flatpak-spawn --host`).

# Decision

- The app writes the wanted mode into `/var/lib/mirage/mode`, which it
  can already write (the socket directory): `mirage` when a window opens
  or a simulation starts, `gps` when it quits (`mirage/geoclue_mode.py`).
  Not at process start: a D-Bus activation for a notification action
  must not switch GeoClue (#33).
- On systemd, the setup installs `mirage-geoclue.path`
  (`PathChanged=/var/lib/mirage/mode`), the template
  `mirage-geoclue@.service` and the helper
  `/usr/local/libexec/mirage-geoclue-mode`. The helper writes the drop-in
  for `mirage` and removes it otherwise, and restarts GeoClue only if the
  drop-in changed. `mirage-geoclue@boot.service` resets the mode to the
  GPS at boot, so a crashed app does not keep the GPS off.
- The units have no ordering against `geoclue.service`, and the helper
  only queues the restart (`systemctl --no-block try-restart`): with
  `Before=geoclue.service`, a restart waited for from inside the helper's
  job would wait for that job itself (review of #29).
  `TimeoutStartSec=30` ends a helper stuck on a mode file swapped for a
  FIFO.
- The helper runs as root and reads a file the user owns: it accepts
  only a regular file (no symlink, no FIFO) starting with `mirage`;
  anything else means the GPS. It writes only fixed text and lives in a
  root-owned directory.
- The mode is asked for when the window opens, not at the first Start: a GeoClue
  restart drops the apps that are open, so it happens before the app
  under test is opened, and Stop and Start keep the connections (#26).
  Mirage creates its socket first and asks for nothing if that fails:
  GeoClue did not connect later to a socket missing at its restart
  (#40).
- Without systemd the setup writes the drop-in as before; the one-line
  command also does only that.

# Why

- No new sandbox permission, no polkit rule, no password per switch;
  the only privileged code is installed once by the owner and is short
  enough to read on the setup page's file.
- A path unit is plain systemd: nothing to keep running, nothing to
  update with the app.

# Consequences

- While Mirage is open the phone's GPS is off, also when no simulation
  runs; quitting the app brings it back.
- Opening and quitting Mirage restart GeoClue when the drop-in changes;
  location apps open at that moment have to be reopened (confirmed on
  the phone, [GeoClue](../geoclue.md)). Since #30 a running simulation
  keeps the app alive when the window is closed, so it quits (and
  restarts GeoClue) only on Quit or on Stop without a window.
- Installs from before this change keep the GPS off until the new setup
  file is run once.
