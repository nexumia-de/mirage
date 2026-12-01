---
type: Decision Record
title: Python and PyGObject
description: Mirage is written in Python with PyGObject, the same stack as the other nexumia apps.
tags: [decision, language, python]
generated: { by: claude-code/2.1.333, at: 2026-12-01T07:30:00Z }
---

# Status

Accepted (2026-12-01).

# Context

The app is UI, a once-a-second NMEA writer and GPX parsing; nothing is
compute-heavy. The other apps and the shared package in phosh-toolkit
are Python ([code reuse](../../../phosh-toolkit/docs/decisions/code-reuse.md)).

# Decision

Python 3 with PyGObject (GTK 4, libadwaita; libshumate for the map
from M1), standard library for NMEA, sockets and GPX
(`xml.etree`). Build with meson, tests with pytest.

# Consequences

- Map setup shared with Cirro and Vestigia moves into phosh-toolkit
  instead of being copied when Mirage gets its map.
