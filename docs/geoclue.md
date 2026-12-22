---
type: Concept
title: GeoClue as the way in
description: How a simulated position reaches the apps on Phosh. Verified in GeoClue's source - the NMEA socket (GeoClue connects as a client), which sentences and fields it reads, how HDOP becomes accuracy, how the locator picks between Mirage and the real GPS. Also where the socket lives so the Flatpak and GeoClue both reach it, and what only the phone can confirm.
tags: [geoclue, nmea, flatpak, sandbox, location]
generated: { by: claude-code/2.1.336, at: 2026-12-04T18:40:00Z }
sources:
  - id: conf
    resource: https://gitlab.freedesktop.org/geoclue/geoclue/-/blob/d76cf140b13c372adf148d0e9d562b94ad4e5910/data/geoclue.conf.in
    title: GeoClue data/geoclue.conf.in at d76cf14 (2.8.2+6), read 2026-12-04
  - id: nmea
    resource: https://gitlab.freedesktop.org/geoclue/geoclue/-/blob/d76cf140b13c372adf148d0e9d562b94ad4e5910/src/gclue-nmea-source.c
    title: GeoClue src/gclue-nmea-source.c at d76cf14
  - id: location
    resource: https://gitlab.freedesktop.org/geoclue/geoclue/-/blob/d76cf140b13c372adf148d0e9d562b94ad4e5910/src/gclue-location.c
    title: GeoClue src/gclue-location.c and gclue-nmea-utils.c at d76cf14
  - id: locator
    resource: https://gitlab.freedesktop.org/geoclue/geoclue/-/blob/d76cf140b13c372adf148d0e9d562b94ad4e5910/src/gclue-locator.c
    title: GeoClue src/gclue-locator.c at d76cf14
  - id: config
    resource: https://gitlab.freedesktop.org/geoclue/geoclue/-/blob/d76cf140b13c372adf148d0e9d562b94ad4e5910/src/gclue-config.c
    title: GeoClue src/gclue-config.c and NEWS at d76cf14
  - id: unit
    resource: https://gitlab.freedesktop.org/geoclue/geoclue/-/blob/d76cf140b13c372adf148d0e9d562b94ad4e5910/data/geoclue.service.in
    title: GeoClue data/geoclue.service.in at d76cf14
  - id: flatpak
    resource: https://github.com/flatpak/flatpak/blob/7f83d9ed987b3bc00aeff005cca4ff7df09f635a/common/flatpak-exports.c
    title: Flatpak common/flatpak-exports.c (dont_export_in) at 7f83d9e, read 2026-12-04
---

# Why GeoClue

On Phosh, apps get the position from GeoClue: directly over D-Bus, or
from inside a Flatpak through the location portal, which asks GeoClue.
A position GeoClue reports is therefore seen by GNOME Maps, Pure Maps,
the weather apps and the nexumia apps (`phosh_toolkit.location`)
alike. Mirage feeds GeoClue instead of each app.

Apps that read a modem directly, and Android apps in Waydroid, do not
see it. Apps that read gpsd get the same stream from Mirage's own gpsd
stand-in ([gpsd emulation](gpsd.md)).

# Ways in that GeoClue offers

| Source | How it is fed | Config |
|---|---|---|
| Network NMEA | NMEA over TCP from services announced through Avahi as `_nmea-0183._tcp` | `[network-nmea] enable=true` (the default)[^conf] |
| NMEA socket | NMEA from a Unix socket | `[network-nmea] nmea-socket=<path>` (since 2.6.0)[^config] |
| Static | The file `/etc/geolocation` | `[static-source] enable=true` |

Mirage uses the **NMEA socket**:
[decision](decisions/geoclue-nmea-socket.md).

# The NMEA socket, verified in the source

At GeoClue d76cf14 (2.8.2 plus 6 commits, 2026-11-22):

- **GeoClue is the client.** It reads `nmea-socket` at start and adds it
  as a service with accuracy level EXACT; when an app asks for the
  location it connects with `g_socket_client_connect_async` to a
  `GUnixSocketAddress` (a path, not abstract)[^nmea]. Mirage creates and
  listens on the socket.
- **Reconnects.** A failed connect or a closed stream marks the service
  broken; after `SERVICE_UNBREAK_TIME` (5 s) it is tried again[^nmea].
  So Mirage may start before or after GeoClue. On the phone (issue #26,
  2026-12-05) the retry runs only while connecting fails (no socket
  yet). After Mirage closed an open connection, an app that stayed open
  got no new position and GeoClue made no more connect attempts (journal),
  neither for a later Start nor as a fall-back to the real position
  within 60 s. Only when every location app had closed did a new app
  get the new simulation, or after Stop the real position (GeoIP).
  Mirage therefore keeps the socket and the connections for the whole
  app session: Stop only stops sending, closing the app ends them
  ([decision](decisions/geoclue-nmea-socket.md)). An app that stays open
  keeps the last simulated position after Stop until it is closed; the
  status line says so. On the phone (issue #40, 2026-12-07) the retry
  did not help either: the window switched GeoClue to the socket at
  00:31:22, the first Start created it at 00:31:56, and GeoClue never
  connected in the 7 minutes after, with three clients open; a GeoClue
  restart while the socket existed fixed it. So Mirage creates the
  socket before it asks for the switch (`Simulation.claim`), and asks
  for none if the socket cannot be created. Creating it fails with
  `GLib.Error` (no socket directory: the host setup is missing) or with
  `OSError` (a stale socket of another user that Mirage may not remove
  from `/var/lib/mirage`, or `chmod` failing; the half-made socket is
  removed again). Start and Play show both as a toast,
  `host_setup.explain`: "Can't create the location socket: Permission
  denied" (#42).
- **Avahi is independent.** The socket service is added whether or not
  Avahi runs, and survives Avahi going away[^nmea].
- **Reading.** Lines end at `\r` or `\n`. After each line GeoClue keeps
  reading while its buffer holds another complete line and keeps the
  last GGA and RMC; then it builds one location from both. Sentences
  written in one go are therefore combined[^nmea].
- **Sentence type** is matched at `msg+3` after `$`, so any talker ID
  (`GP`, `GN`, …) works. The checksum is not checked[^location].
- **GGA** needs at least 11 fields; quality `0` is ignored. Used: time,
  latitude, longitude, HDOP, altitude in `M`[^location].
- **RMC** needs at least 12 fields and status `A`. Used: time,
  latitude, longitude, speed in knots, course. `0.0,0.0` for speed and
  course means both unknown. Alone, it gets accuracy 5 m, or the
  previous fix's accuracy and altitude if that is under 5 s old; an RMC
  older than the previous fix is dropped[^location].
- **Time.** The NMEA time of day on today's UTC date; a time more than
  the threshold in the future is taken as yesterday's; no or bad time
  means now[^location].
- **Accuracy from HDOP** in steps: ≤ 1 → 0 m, ≤ 2 → 1 m, ≤ 5 → 3 m,
  ≤ 10 → 50 m, ≤ 20 → 100 m, else 300 m[^location]. Mirage offers
  exactly these steps (1, 3, 50, 100, 300 m; `mirage/nmea.py`).

# How GeoClue chooses between Mirage and the real GPS

`set_location` in the locator[^locator]:

- A location with unknown accuracy, or older than the current one, is
  dropped.
- The NMEA source and the modem GPS are both **priority sources**. A
  priority source's fix better than 20 m takes a lock; while the lock is
  younger than 30 s, fixes from other sources are ignored.
- Both are priority sources, so **Mirage and a modem GPS with a fix
  would alternate**. Hence the host setup also sets
  `[modem-gps] enable=false`.
- On devices whose GPS comes through `gnss-share` on GeoClue's
  `nmea-socket`, Mirage's drop-in replaces that path (only one socket
  per config). Either way, while the drop-in is in place the phone's own
  GPS is not used.
- With systemd the drop-in is in place only while Mirage is open: the
  app writes `mirage` or `gps` into `/var/lib/mirage/mode`, and a path
  unit from the setup runs a root helper that writes or removes the
  drop-in and restarts GeoClue
  ([decision](decisions/geoclue-mode-switch.md)). Without systemd the
  drop-in stays until the undo command.
- After Mirage stops, Wi-Fi and cell locations (not priority sources)
  are accepted again once the lock is 30 s old.

# Configuration

- Files `*.conf` in `/etc/geoclue/conf.d/` are read after
  `geoclue.conf`, in name order, later keys winning (since 2.7.0)[^config].
  Mirage's file is `90-mirage.conf`.
- The configuration is read once when the daemon starts[^config]. GeoClue
  exits after 60 s without clients (`--timeout`). The setup restarts it:
  `systemctl try-restart geoclue`, else `pkill -x geoclue` (D-Bus starts
  it again on the next request).

# On the owner's phone (2026-12-04)

Fairphone 6 with Nura edge (postmarketOS-based, musl, systemd,
aarch64): GeoClue 2.8.2-r0 from apk, built with the NMEA socket source,
`geoclue.service` as user `geoclue`. The modem GPS fails there (QMI
error), so turning it off costs nothing. `sudo-rs` asks for the root
password; no `doas`. The journal showed GeoClue retrying a missing
socket every 5 s, as the source says. `/etc/geoclue/conf.d` is
`root:root` with setgid. Typing a long command on the phone's keyboard
did not work, hence the saved setup file.

# Where the socket lives

- GeoClue's systemd unit has `ProtectSystem=strict` (read-only `/usr`,
  `/etc`, …) and `ProtectHome=true` (no `/home`)[^unit]. Connecting to a
  socket on a read-only mount works (the read-only check covers regular
  files, directories and links); `/home` is out.
- Flatpak refuses to export `/.flatpak-info`, `/app`, `/dev`, `/etc`,
  `/proc`, `/run/flatpak`, `/run/host`, `/usr`, the merged `/bin`,
  `/lib`, `/sbin` and their parents (so not `/run` as a whole)[^flatpak].
  `/var/lib/mirage` is allowed; a path that does not exist at start is
  skipped, so Mirage must be restarted after the setup.
- `$XDG_RUNTIME_DIR` is mode 700, so GeoClue's user cannot reach it.

So the socket is `/var/lib/mirage/nmea.sock`: a directory the setup
creates once, owned by the user, persistent (no boot-time setup on
OpenRC or systemd), exported with `--filesystem=/var/lib/mirage`. Mirage
sets the socket to mode 666 so GeoClue's user can connect; it never
reads what a client sends.

# The real area before the first simulated fix

On the phone, GeoClue first handed `where-am-i` a cached IP location
(about 25 km, the owner's real area) and only then Mirage's fix. A new
client gets the locator's last location at once, before the NMEA source
has connected (`start_source` sets a source's existing location
first)[^locator]. An app that takes only the first fix sees the real
area. The setup page therefore offers **Only the Simulated Position**,
which also sets `enable=false` for `[ip]`, `[wifi]`, `[3g]`, `[cdma]`
and `[static-source]`; the phone then has no position while Mirage does
not simulate.

# Still to confirm on the phone

These need postmarketOS on the phone ([owner checks](owner-checks.md)):

- Done (#28, phone, 2026-12-06): the mode switch works end to end
  (Mirage.Devel be67c66: open → `mode` = `mirage`, drop-in written,
  GeoClue restarted; quit → `gps`, drop-in removed; no failed unit). A
  client that stays open across the restart (`where-am-i`) gets no
  positions afterwards, so location apps open while Mirage opens or
  quits have to be reopened.

1. Done: GeoClue 2.8.2 with the NMEA source; the setup ran with `sudo`.
2. Done for GeoClue itself (2026-12-04, test feeder from
   `mirage.feeder`): `where-am-i` got 52.516275, 13.377704, accuracy 3 m,
   description "GPS GGA+RMC", about once a second, with no permission
   prompt; GeoClue logged no NMEA errors; the socket was removed on stop.
   Open: GNOME Maps showing the point, the app's own "apps get" line.
3. Observed 2026-12-05 (issue #26): with an app open the whole time, Stop
   does not bring back the real position, and a closed connection is not
   reopened by GeoClue; see Reconnects. The real position (GeoIP) returns
   only after all location apps are closed. Open: that Start → Stop →
   Start with the socket kept up reaches the open app (fix of #26, to be
   confirmed on the phone), and Wi-Fi or cell positions after the 30 s
   lock once the apps are closed.
   Observed 2026-12-07 (issue #40): a GeoClue restart before the socket
   existed left the apps on GeoIP for good; see Reconnects. Open: that
   opening Mirage, waiting and then Start reaches `where-am-i` (fix of
   #40, to be confirmed on the phone).
4. After the undo command and a restart the GPS works again.
