---
type: Decision Record
title: Follow roads with the FOSSGIS OSRM server
description: Drawn routes follow roads through routing.openstreetmap.de (car, bike, foot), only when the user taps Follow Roads; no key, no setting for another server.
tags: [decision, routing, osrm, privacy]
generated: { by: claude-code/2.1.355, at: 2026-12-22T12:55:00Z }
sources:
  - id: routing
    resource: ../routing.md
    title: Routes along roads
---

# Status

Accepted (2026-12-22), issue #19. The choice was put to the owner on the
issue and got no answer, so the recommendation made there was taken; it
is easy to undo.

# Context

Straight lines between tapped points cross houses and rivers, which a
navigation app under test takes for leaving the route. The way along
roads needs a routing service, and that service sees the points.

# Decision

- The service is FOSSGIS's OSRM server, `routing.openstreetmap.de`:
  car, bike and foot, worldwide, no key, from the community whose tiles
  Mirage already shows[^routing].
- It is asked only when the user taps **Follow Roads** and a way of
  travelling, never by itself, also not when the points change later.
- No setting for another server until someone needs one.

# Alternatives

- `router.project-osrm.org`: car only, a demo server without guarantees.
- GraphHopper: every user would need a key of their own.
- A server address in Preferences: one more setting that few would use;
  `routing.Router(server=…)` leaves room for it.
- Routing on the phone: needs map data of the whole area.

# Consequences

- Follow Roads needs a connection; drawing straight lines does not.
- No new Flatpak permission (`--share=network` exists for the tiles).
- If the service goes away or changes its policy, only
  `mirage/routing.py` changes.

[^routing]: Routes along roads
