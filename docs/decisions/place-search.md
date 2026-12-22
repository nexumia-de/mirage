---
type: Decision Record
title: Search places with Nominatim, switchable from the repository
description: Accepted - the place search asks the public Nominatim server through the toolkit's shared geocoder; data/services.json on main moves or pauses it without a release, as in Cirro.
tags: [decision, places, nominatim, policy, privacy]
generated: { by: claude-code/2.1.355, at: 2026-12-22T13:04:00Z }
sources:
  - id: issue-20
    resource: https://github.com/nexumia-de/mirage/issues/20
    title: "mirage #20: Place search"
  - id: cirro-switch
    resource: https://github.com/nexumia-de/cirro/blob/main/docs/decisions/service-switch.md
    title: "Cirro decision: Switch the Nominatim endpoint from a file in the repository"
---

# Status

Accepted (2026-12-22), issue #20.[^issue-20]

# Context

The issue asks for a search by name through Nominatim. The public
server's usage policy wants apps to be able to switch the service
without a software update, which Cirro solved with a file in its
repository.[^cirro-switch] Mirage is the second app with a place search.

# Decision

- The geocoder, the switch and the dialog are shared: they moved from
  Cirro into phosh-toolkit, Mirage has no copy.
- Mirage reads its own `data/services.json` on `main`, not Cirro's: the
  policy speaks of each application, and one app can then be paused
  alone.
- A result becomes the simulated position, as with a saved place. While
  a track is shown or a route is drawn it only moves the map, because
  setting a position would close them.
- The button floats on the map instead of joining the bottom bar, so it
  is there in all three modes.

# Consequences

- To move or pause the search, change `data/services.json` on `main`;
  installed copies follow within a day of their next search.
- A new recipient of what the user types; the README's privacy section
  names it. No request without a search.
- Easy to undo: remove the button and `mirage/map_search.py`,
  `mirage/geocoder.py`.

[^issue-20]: <https://github.com/nexumia-de/mirage/issues/20>
[^cirro-switch]: <https://github.com/nexumia-de/cirro/blob/main/docs/decisions/service-switch.md>
