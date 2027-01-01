---
type: Playbook
title: Development environment
description: Commands that work in the cloud container, the Python that has PyGObject, what a new page, dialog or widget has to observe when it or the window closes, and the hosts the work needs.
tags: [development, tests, hosts]
generated: { by: claude-code/2.1.358, at: 2027-01-01T15:35:00Z }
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
`.phosh-toolkit/`, validates the metadata and runs the tests. Arguments
go to pytest (`scripts/check.sh tests/test_ui.py`). Shared description:
[check command](../../phosh-toolkit/docs/check-command.md).

The tests run through the pinned toolkit's `scripts/test-session.sh`: a
session bus, a virtual display and an empty `XDG_RUNTIME_DIR` of their
own. Do not call `dbus-run-session` alone inside a desktop or Phosh
session: a document portal started by the tests then works on the user's
own mount, and Flatpak apps stop starting
([why](../../phosh-toolkit/docs/check-command.md#the-session-of-the-tests)).

To try a toolkit change before it is released, leave `PYTHONPATH` unset;
the shared package then comes from the sibling checkout
(`tests/conftest.py`):

```sh
../phosh-toolkit/scripts/test-session.sh /usr/bin/python3.12 -m pytest
```

# Closed pages and dialogs

The window empties each page and dialog of the app once it is closed
(toolkit `closing`), or they would stay in memory until the app quits
([why](../../phosh-toolkit/docs/closed-pages.md)). What answers later
(Undo in a toast, a file chooser, a worker) asks `closing.closed(self)`
before it touches the page's widgets. A new page or dialog gets a line
in `tests/test_closed_pages_ui.py`.

A closed window is emptied the same way (`free_window()`), because the
app runs on without one while it simulates. For that:

- What outlives the window (the simulation, the location watch) lets go
  of the map page in the window's `unrealize` (`MapPage.detach()`), not
  in `destroy`, which never comes while something still holds the window.
- A widget of the app that its own children, gestures or actions call
  (`PlaybackBar`, `DrawBar`, `MapView`) connects them with the toolkit's
  `widgets.weakly()`; otherwise it holds itself, and with it the page and
  the window.
- `Window.toast()` and `Window.refresh_page()` do nothing once the window
  is closed; what an import or Undo saves is saved all the same.

`tests/test_closed_windows_ui.py` closes windows in each state; a new
page or dialog gets a line in its `USES` too.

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
- `download.gnome.org`: libshumate's source, for a full flatpak-builder
  build. Blocked in the cloud container on 2027-01-01; without the
  `toolkit/flatpak/libshumate.yml` line in a copy of the manifest the
  other modules build there.
