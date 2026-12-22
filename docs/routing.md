---
type: Concept
title: Routes along roads
description: How a drawn route follows roads - the FOSSGIS OSRM server, the request and the parts of the answer Mirage reads, its usage policy and how Mirage keeps it, the errors, what was tested and what was not.
tags: [routing, osrm, tracks, privacy]
generated: { by: claude-code/2.1.355, at: 2026-12-22T15:00:00Z }
sources:
  - id: osrm
    resource: https://github.com/Project-OSRM/osrm-backend/blob/v5.27.1/docs/http.md
    title: OSRM docs/http.md at v5.27.1 (general options, route service, Route object), read 2026-12-22
  - id: frontend
    resource: https://github.com/fossgis-routing-server/osrm-frontend/blob/master/src/leaflet_options.js
    title: FOSSGIS osrm-frontend src/leaflet_options.js (paths of the three profiles), master as read 2026-12-22
  - id: policy
    resource: https://routing.openstreetmap.de/about.html
    title: FOSSGIS routing server, About (usage policy), as summed up in a comment on issue #19
---

# What the user gets

While a route is drawn, **Follow Roads** offers By Car, By Bike and On
Foot. The line then follows the roads between the tapped points, and
Save Route saves that way as an ordinary track. Straight Lines goes
back. Adding or removing a point also goes back to straight lines:
every request sends the points away, so none is made without a tap on
Follow Roads. Why this service: [decision](decisions/routing-service.md).

Code: `mirage/routing.py` (request, answer, no GTK), `mirage/draw_bar.py`
(the bar, the menu, the worker).

# Request

`GET https://routing.openstreetmap.de/routed-<car|bike|foot>/route/v1/driving/<lon>,<lat>;…?overview=full&geometries=geojson`

- The profile is in the first part of the path[^frontend]; OSRM ignores
  the word after `v1`, since a server is prepared for one
  profile[^osrm].
- Longitude comes before latitude[^osrm]; six decimals.
- Read from the answer: `code`, `routes[0].distance` (metres),
  `routes[0].geometry.coordinates` and `waypoints[].distance`, how far
  OSRM moved each point to reach a road[^osrm]. OSRM moves a point
  onto the nearest road however far away it is (a point in the
  Atlantic went to a road 98 km away), so more than 1 km is refused. The travel time is not used:
  like every drawn route, the track has no times and plays at a set
  speed.
- With an error OSRM answers HTTP 400 and says why in `code`[^osrm], so
  the body of an HTTP 400 is read as well.

| Answer | Toast |
|---|---|
| `NoRoute`, `NoSegment`, or all points at the same spot | Found no way along roads between these points |
| a point moved more than 1 km onto a road (`waypoints[].distance`) | A point is more than 1 km from the nearest road |
| `TooBig`, HTTP 413 or 414, or more than 16 MB | This route is too long for the routing service |
| HTTP 429 or 5xx | The routing service is busy, try again later |
| no connection | Cannot reach the routing service |
| anything else, also a hotspot's sign-in page | The routing service gave no usable answer |

What the map showed stays in each case: the straight lines, or the
way along roads found before. A new point, Straight Lines (in the menu
while Mirage waits), Cancel or closing the window cancels a request,
and a late answer is dropped.

# Usage policy

As recorded on issue #19[^policy]:

| Asked for | In Mirage |
|---|---|
| Attribution | "Routes by FOSSGIS from OpenStreetMap data" in the status line while the way is shown |
| A link to fix the map | Follow Roads → Fix the Map… |
| A valid User-Agent | `Mirage/<version> (+repository URL)` |
| At most one request per second | `Router` waits; one request at a time; all windows share one `Router` (`routing.shared()`) |
| No heavy use | one request per tap in the menu, no retries |

# Privacy

The points and the phone's address reach the server; the menu says so
above the choices and the README names the host. The points are in the
address of the request, so neither the address nor an error text that
may hold it is logged, only the kind of the error.

# Tests

`tests/test_routing.py` and `tests/test_ui.py` run against
`tests/osrm_server.py`, a local HTTP server with answers in the form
OSRM documents.

The real server, tried on 2026-12-22 with `Router` (review of
pull request #59): car, bike and foot each gave a way between two
points in Berlin (3.6 to 4.0 km, 235 to 324 points); Berlin to Sydney
by car gave `NoRoute`; two points in the Atlantic gave `Ok` with the
points moved 98 and 143 km, which Mirage now refuses. Its About page
says it runs OSRM v5.27.1, the version of the documentation read.

[^osrm]: OSRM docs/http.md at v5.27.1
[^frontend]: FOSSGIS osrm-frontend, src/leaflet_options.js
[^policy]: FOSSGIS routing server, About, as summed up on issue #19
