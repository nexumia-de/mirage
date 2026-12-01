---
type: Concept
title: GeoClue as the way in
description: How a simulated position reaches the apps on Phosh (GeoClue's NMEA socket, network NMEA through Avahi, the static file), what the Flatpak sandbox allows for each, and the open questions M0 answers on the phone.
tags: [geoclue, nmea, flatpak, sandbox, location]
generated: { by: claude-code/2.1.333, at: 2026-12-01T07:30:00Z }
sources:
  - id: conf
    resource: https://gitlab.freedesktop.org/geoclue/geoclue/-/blob/master/data/geoclue.conf.in
    title: GeoClue data/geoclue.conf.in on master, read 2026-12-01
---

# Why GeoClue

On Phosh, apps get the position from GeoClue: directly over D-Bus, or
from inside a Flatpak through the location portal, which asks GeoClue.
A position GeoClue reports is therefore seen by GNOME Maps, Pure Maps,
the weather apps and the nexumia apps (`phosh_toolkit.location`)
alike. Mirage feeds GeoClue instead of each app.

Apps that read gpsd or a modem directly, and Android apps in Waydroid,
do not see it (backlog).

# Ways in that GeoClue offers

Verified in `geoclue.conf.in`[^conf]:

| Source | How it is fed | Config |
|---|---|---|
| Network NMEA | NMEA over TCP from services announced through Avahi as `_nmea-0183._tcp` | `[network-nmea] enable=true` (the default) |
| NMEA socket | NMEA from a Unix socket | `[network-nmea] nmea-socket=<path>` (commented out by default, example `/var/run/gps-share.sock`) |
| Static | The file `/etc/geolocation` (format in `geoclue(5)`) | `[static-source] enable=true`; the file says to disable the other sources so they do not override it |

Only the two NMEA ways can move the position at 1 Hz from an app; the
static file needs root for every change and suits a fixed position at
most.

# What the Flatpak sandbox allows

- Mirage cannot change `/etc` or GeoClue's configuration. Every way in
  needs a **one-time setup on the host** by the user (a GeoClue
  drop-in, at least), which the app explains (M1).
- **NMEA socket**: GeoClue opens the socket path as a client
  (unverified: read the source); Mirage would create and serve it.
  Open: a path that both Mirage's sandbox and the GeoClue daemon's user
  can reach (`--filesystem=` cannot expose every host path, and
  `$XDG_RUNTIME_DIR` is private to the user).
- **Network NMEA**: Mirage listens on TCP and announces the service
  through Avahi (`--share=network`, `--system-talk-name=org.freedesktop.Avahi`).
  Open: Avahi announces on the network interfaces, so other devices on
  the same network would see the simulated position; whether a
  service on loopback only is resolvable; whether it works on mobile
  data without Wi-Fi.
- `flatpak-spawn --host` (a host helper started from the sandbox) is
  ruled out: it gives up the sandbox.

# Open questions for M0

1. Which way works on the phone (postmarketOS, GeoClue version there)
   and which permissions and host setup it needs.
2. Which NMEA sentences GeoClue reads (expected `GGA` and `RMC`,
   unverified) and how it derives accuracy (HDOP?).
3. How GeoClue chooses between Mirage and the real GPS while both
   deliver: by accuracy, by time? Do the real sources have to be
   disabled during a simulation, and can that be done without root
   each time?
4. What GeoClue reports when Mirage stops: back to the real sources
   without a restart?

Answers go here and into a decision record; the M0 issue closes with
them.
