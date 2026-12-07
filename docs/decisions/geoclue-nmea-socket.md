---
type: Decision Record
title: Feed GeoClue through its NMEA socket
description: Mirage serves NMEA on /var/lib/mirage/nmea.sock, which a one-time host setup points GeoClue at (and turns off the modem GPS); not network NMEA through Avahi, not the static file, not a host helper.
tags: [decision, geoclue, nmea, flatpak]
generated: { by: claude-code/2.1.336, at: 2026-12-04T18:40:00Z }
sources:
  - id: geoclue
    resource: ../geoclue.md
    title: GeoClue as the way in (facts from GeoClue's and Flatpak's source)
---

# Status

Accepted (2026-12-04), from the source[^geoclue]; confirmed on the phone
(issue #2), amended 2026-12-05 for reconnects (issue #26) and 2026-12-06 for
the mode switch (issue #28) and 2026-12-07 for the socket before the
switch (issue #40).

# Context

A Flatpak cannot change GeoClue's configuration, so every way in needs
a one-time setup on the host. The candidates were GeoClue's NMEA
socket, network NMEA announced through Avahi, the static file and a
host helper started with `flatpak-spawn --host`.

# Decision

- Mirage listens on the Unix socket `/var/lib/mirage/nmea.sock` from
  the moment it claims GeoClue (window open or first Start), before the
  switch, until the app closes and writes GGA and RMC once a second
  to every connected reader while a simulation runs. Stop only stops
  sending.
- The host setup, a file the setup page saves and the user runs with
  `sudo sh ~/mirage-setup.sh` (or one line to paste), creates
  `/var/lib/mirage` owned by the user and writes
  `/etc/geoclue/conf.d/90-mirage.conf` with
  `[network-nmea] nmea-socket=…` and `[modem-gps] enable=false`. The
  page also shows the command that undoes it.
- The manifest gets `--filesystem=/var/lib/mirage` and nothing for
  D-Bus.

# Why

- GeoClue connects to the socket as a client. It retries every 5 s only
  while connecting fails; it does not reconnect after Mirage closes an
  open connection (phone, issue #26). So Mirage keeps the socket and
  the connections up while the app runs and only stops sending on Stop.
  An app that stays open then gets the next Start. Without the
  connection GeoClue would never see it. Likewise a GeoClue restart
  that finds no socket left the apps without the simulation for good
  (phone, issue #40), so the socket exists before the switch.
- Network NMEA would announce the simulated position to every device
  on the Wi-Fi through Avahi, needs the network and Avahi permissions,
  and does not work without Avahi. The static file needs root for every
  change. A host helper gives up the sandbox.
- `/var/lib/mirage` is the place both sides reach: GeoClue's unit hides
  `/home`, Flatpak refuses `/run` as a whole, and `$XDG_RUNTIME_DIR` is
  private. It persists, so no boot-time setup is needed under OpenRC or
  systemd.
- The modem GPS is a priority source like NMEA, so with a GPS fix the
  two would alternate. Turning it off is the price of a stable
  simulation; the setup page says so.

# Consequences

- After Stop, a location app that stays open keeps the last simulated
  position; the real position comes back only once the location apps
  are closed. Mirage says so in the status line.
- The socket exists while Mirage is open, not only while it simulates.
  Mirage sends nothing then; closing the app removes it.

- While the drop-in is in place the phone's own GPS is unused. Amended
  2026-12-06: with systemd the drop-in is there only while Mirage is
  open ([mode switch](geoclue-mode-switch.md)); without systemd it stays
  until the undo command.
- Mirage must be restarted after the setup (Flatpak exports only paths
  that exist at start). GeoClue reads the drop-in at its start; the
  setup restarts it.
- Any local user can connect to the socket and read the simulated
  position. That position is chosen by the user, not their real one.
