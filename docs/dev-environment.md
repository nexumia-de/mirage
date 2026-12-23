---
type: Playbook
title: Development environment
description: Commands that work in the cloud container, the Python that has PyGObject, and the hosts the work needs.
tags: [development, tests, hosts]
generated: { by: claude-code/2.1.333, at: 2026-12-01T07:30:00Z }
---

# Setup

`scripts/check.sh` installs what the tests need: among others
`gir1.2-soup-3.0` and `gir1.2-secret-1` (the feedback dialog),
`gir1.2-shumate-1.0` (the map), `gir1.2-xdp-1.0` with
`gir1.2-xdpgtk4-1.0` (the location portal) and `python3-gps`, one of
gpsd's own clients. The test with `gpspipe` runs only where
`gpsd-clients` is installed ([gpsd emulation](gpsd.md)).
`bash ../phosh-toolkit/setup.sh` from the workspace adds the screenshot
and build tools; screenshots need `libgtk-4-bin` (Broadway).

On Ubuntu 24.04 `python3` may be newer than the Python PyGObject is
built for; use `/usr/bin/python3.12`.

# Check

```sh
scripts/check.sh
```

The test job's command, to run before every push: installs missing
packages, fetches phosh-toolkit at the commit the manifest pins into
`.phosh-toolkit/`, validates the metadata and runs the tests in a D-Bus
session of their own. Arguments go to pytest
(`scripts/check.sh tests/test_ui.py`). Shared description:
[check command](../../phosh-toolkit/docs/check-command.md).

A plain `xvfb-run -a /usr/bin/python3.12 -m pytest` takes the shared
package from the sibling checkout instead (`tests/conftest.py`), to try
a toolkit change before it is released.

# Hosts

- `gitlab.freedesktop.org`: GeoClue's source, to verify facts in
  [GeoClue](geoclue.md). Allowed in the personal cloud environment
  `mirage`.
- `gitlab.com`: gpsd's source, to verify facts in
  [gpsd emulation](gpsd.md).
- `tile.openstreetmap.org`: map tiles at run time. Reachable from the
  cloud container on 2026-12-22; where it is blocked, local screenshots
  show an empty map.
- `nominatim.openstreetmap.org` and `raw.githubusercontent.com`: the
  [place search](place-search.md) and its switch file at run time.
  Both reachable on 2026-12-22; the tests need neither.
- `routing.openstreetmap.de`: routes along roads at run time and its
  usage policy ([routes along roads](routing.md)). Reachable from the
  cloud container on 2026-12-22 (it was blocked earlier that day); the
  tests use a local stand-in either way.
- `www.topografix.com`: the GPX 1.1 schema, to check
  [recorded signal](recorded-signal.md) against it. Blocked in the cloud
  container on 2026-12-22.
