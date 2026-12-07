---
type: Decision Record
title: Serve gpsd clients on localhost port 2947
description: Mirage acts as gpsd on the loopback (port 2947, gpsd's JSON protocol and raw NMEA) with the same per-second stream GeoClue gets, while the app is open and on by default, with a Preferences switch; a taken port is reported, not fought over.
tags: [decision, gpsd, location, tcp]
generated: { by: claude-code/2.1.336, at: 2026-12-07T05:30:00Z }
sources:
  - id: gpsd
    resource: ../gpsd.md
    title: gpsd emulation
---

# Status

Accepted (2026-12-07), issue #22.

# Context

Some apps read gpsd over TCP instead of asking GeoClue, so they do not
see the simulated position. gpsd clients connect to `localhost:2947`
and speak gpsd's JSON protocol[^gpsd]. Feeding a real gpsd instead
would need a gpsd on the phone plus a host setup that points it at
Mirage; many phones have no gpsd at all.

# Decision

- Mirage itself listens on port 2947 of `127.0.0.1` and `::1` and
  answers like gpsd 3.25: `VERSION`, `?WATCH` with JSON (`TPV`, `SKY`)
  or NMEA, `?POLL`, `?VERSION`, `?DEVICES`, `?DEVICE`.
- The data is the same per-second fix that goes to GeoClue; a second
  without one, and Stop, send a TPV with mode 1 (no fix).
- Open for the same time as the NMEA socket: from the claim (window or
  Start) until quit. On by default, since Mirage's job is that every
  location app sees the simulation; **Serve gpsd Clients** in
  Preferences turns it off, for a real gpsd that should keep the port.
- If the port is taken, Mirage leaves it alone and says so in
  Preferences; the GeoClue side runs as before.

# Consequences

- No host setup and no new Flatpak permission (`--share=network`
  exists for the map tiles); loopback only, so nothing leaves the device.
- Any local process can read the simulated position while Mirage is
  open, as with a real gpsd.
- While Mirage is open, a gpsd started later cannot take the port; with
  the switch off it can.
