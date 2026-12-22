---
type: Concept
title: gpsd emulation
description: How apps that read gpsd instead of GeoClue get the simulated position - a gpsd stand-in on localhost port 2947 that serves the stream GeoClue gets, which requests and reports it speaks (checked in gpsd 3.25 and libgps 3.22 source), what happens on stop, signal loss and a taken port, and how it was tested with gpsd's own clients.
tags: [gpsd, nmea, location, tcp]
generated: { by: claude-code/2.1.336, at: 2026-12-07T05:30:00Z }
sources:
  - id: gpsd
    resource: https://gitlab.com/gpsd/gpsd/-/blob/release-3.25/gpsd/gpsd.c
    title: gpsd gpsd/gpsd.c (handle_request) at release-3.25, read 2026-12-07
  - id: dump
    resource: https://gitlab.com/gpsd/gpsd/-/blob/release-3.25/gpsd/gpsd_json.c
    title: gpsd gpsd/gpsd_json.c (VERSION, DEVICE, WATCH, TPV, SKY dumps) at release-3.25
  - id: libgps
    resource: https://gitlab.com/gpsd/gpsd/-/blob/release-3.22/libgps/libgps_json.c
    title: gpsd libgps/libgps_json.c at release-3.22 and release-3.25 (what clients parse)
  - id: watch
    resource: https://gitlab.com/gpsd/gpsd/-/blob/release-3.25/libgps/shared_json.c
    title: gpsd libgps/shared_json.c (?WATCH defaults) at release-3.25
---

# Why

Most apps on Phosh get the position from GeoClue ([GeoClue](geoclue.md)),
but some read gpsd directly over TCP (issue #22). Those would not see
the simulation. Mirage therefore also acts as gpsd on the loopback:
[decision](decisions/gpsd-emulation.md).

# What Mirage serves

- **Where**: TCP port 2947 (gpsd's port) on `127.0.0.1` and, if the host
  has IPv6, `::1`; never on another address. The Flatpak already has
  `--share=network` (map tiles), so host apps reach the port.
- **When**: from the moment Mirage claims GeoClue (a window opens or a
  simulation starts) until it quits, like the NMEA socket; the
  Preferences switch **Serve gpsd Clients** (on by default) closes or
  opens it at once.
- **What**: each second the fix that goes to GeoClue (`Feeder`'s
  `position` signal), so point, track, noise and signal loss are the
  same in both. Code: `mirage/gpsd.py` (protocol, no GLib) and
  `mirage/gpsd_server.py` (the port).

# The protocol, checked in gpsd's source

At gpsd release-3.25 (`handle_request`)[^gpsd] and its dumps[^dump]:

- On connect the server sends `VERSION` (Mirage: release `3.25`,
  rev `mirage`, protocol 3.15).
- Requests end at `;` or a newline. `?WATCH={…}` replies `DEVICES`
  then `WATCH`. `enable` defaults to true; `json`, `nmea` and `raw` keep
  their earlier value when left out[^watch]. With `json` the client gets
  `TPV` and `SKY` once a second, with `nmea` or `raw` 1 or 2 the GGA and
  RMC sentences GeoClue gets (gpsd copies an NMEA device's sentences to
  both, `raw_report`[^gpsd]; the `gps` client sends `raw` 2 for
  `WATCH_RAW`). `?WATCH;` only reports the policy.
- `?POLL;` replies `POLL` with `active`, `tpv`, `gst` (empty) and
  `sky`. `?VERSION;`, `?DEVICES;`, `?DEVICE;` as named; anything else gets
  `ERROR` "Unrecognized request".
- libgps finds the class by the text `"class":"TPV"`, so JSON is written
  without spaces. Unknown keys are ignored since at least 3.22
  (`t_ignore`)[^libgps]; Mirage still sends only keys that 3.22 knows.
- **TPV**: mode 2 (3 with an altitude), time with milliseconds in UTC,
  `lat`, `lon`, `epx`, `epy`, `eph` = the chosen or recorded accuracy, `speed` in
  m/s and `track` in degrees when known; with an altitude `alt`,
  `altMSL` and `altHAE` (the same: GGA sends geoid separation 0).
- **SKY**: the HDOP of the NMEA stream and the 8 satellites GGA claims,
  all used, so clients that count used satellites accept the fix.
- **No fix**: in a second without a position (signal loss) and once on
  Stop, a TPV with mode 1, so clients show "no fix" instead of keeping a
  stale position. GeoClue keeps the last one ([GeoClue](geoclue.md),
  Reconnects); gpsd clients do not.

# Limits

- A real gpsd that holds port 2947 (socket-activated, or started
  first) wins: Mirage serves no gpsd clients and Preferences says the
  port is in use. Mirage tries again at the next Start or Play and
  whenever Preferences opens. Started after Mirage, gpsd cannot bind the port while
  Mirage is open; this matches the GeoClue side, where the phone's GPS is
  not used while Mirage is open either.
- Old protocol requests (single letters, gpsd 2) and device control
  (`?DEVICE={…}` settings) are not supported.
- A client that does not read gets only the latest second when it reads
  again; one that sends requests without reading the replies is dropped.

# Tested

- `tests/test_gpsd.py`: requests and reports; `tests/test_gpsd_server.py`:
  real TCP, stop, a taken port, and gpsd's own clients where installed
  (`gps` from `python3-gps`, which CI installs; `gpspipe` from
  `gpsd-clients`).
- 2026-12-07, Debian 13 with gpsd-clients 3.25: the app in demo mode
  playing a track; `gpspipe -w` and `gpspipe -r`, `?POLL;` and `cgps`
  showed the moving position (2D fix, 8/8 satellites, speed, track).
  Review the same day: the `gps` client with `WATCH_RAW` got the GGA and
  RMC sentences (before, Mirage ignored `raw` and sent nothing).
- Not yet on the phone: an app there that reads gpsd.

# Pitfall

One `GSocketService` with both `127.0.0.1` and `::1` never accepted
IPv4 clients (GLib 2.84, the kernel completed the connect); Mirage uses
one service per address family.
