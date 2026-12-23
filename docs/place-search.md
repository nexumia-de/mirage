---
type: Concept
title: Place search
description: Searching a place by name or address through Nominatim - what a result does in each mode of the map, the usage policy, the switch file, privacy and what the tests cover.
tags: [places, search, nominatim, openstreetmap, privacy]
resource: ../mirage/map_search.py
generated: { by: claude-code/2.1.355, at: 2026-12-22T13:04:00Z }
sources:
  - id: toolkit
    resource: ../../phosh-toolkit/docs/place-search.md
    title: phosh-toolkit, Place search and switchable services
---

The Search button on the map (Ctrl+F, or the action `app.show-search`)
opens the toolkit's `SearchDialog`. It asks Nominatim, OpenStreetMap's
search service, when the user presses Enter.

# What a result does

| Bottom bar | Result |
|---|---|
| Point | becomes the chosen position and the map goes there, like a saved place or entered coordinates; a running simulation moves there too, like a tap on the map |
| Track, drawing a route | only the map moves; the track, its playback and the drawn points stay |

# Service, policy, switch

- The rules of the public server and how the shared modules keep them
  (one request a second, no search as you type, results cached,
  attribution) are in the toolkit[^toolkit]. `mirage/geocoder.py` only
  sets Mirage's `User-Agent` and addresses.
- `data/services.json` on `main` names the server or pauses the search
  in every installed copy
  ([decision](decisions/place-search.md)); `tests/test_place_search.py`
  keeps it equal to the built-in address, so a change to it is
  deliberate and changes the test with it.
- `MIRAGE_NOMINATIM_URL` overrides it for tests: a base URL, or `off`.

# Privacy

The search text goes to the Nominatim server, nothing else: no position,
no saved place. The switch file is a plain download from GitHub, right
before a search, once a day or an hour after a failed try. Without
a search neither is contacted. A failed search logs a warning with its
cause, error types and HTTP status only; the log never contains the text.

# Tests

`tests/test_place_search.py` drives the real window and dialog against a
stand-in for the geocoder: each mode above, a search from another page,
the button, the zoom saved with a found place, and the warning of a
failed search without the text. `tests/test_geocoder.py`
needs no display: the switch file, its address and the `off` override.
The requests, the switch and the error texts are tested in the toolkit. Not covered: the on-screen keyboard's Enter
on a phone.

[^toolkit]: [phosh-toolkit, Place search](../../phosh-toolkit/docs/place-search.md)
