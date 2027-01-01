---
type: Reference
title: Bundled dependencies
description: Every module the Flatpak bundles (phosh-toolkit's package, libshumate, protobuf-c) with pinned version, licence and licence files; everything else comes from the GNOME runtime.
tags: [dependencies, licensing, flatpak]
generated: { by: claude-code/2.1.358, at: 2027-01-01T15:25:00Z }
sources:
  - id: toolkit
    resource: https://github.com/nexumia-de/phosh-toolkit/tree/v0.32.0
    title: phosh-toolkit v0.32.0 (LICENSE)
  - id: shumate
    resource: https://github.com/nexumia-de/phosh-toolkit/blob/v0.32.0/flatpak/libshumate.yml
    title: phosh-toolkit v0.32.0 flatpak/libshumate.yml (licences named there)
---

# Rules

The shared rules are in
[../../phosh-toolkit/docs/licensing.md](../../phosh-toolkit/docs/licensing.md).
CI fails if a module of `de.nexumia.Mirage.yml` is missing here or
installs no licence files.

# Modules

| Module | Version | Licence | Licence files | Updates |
|---|---|---|---|---|
| `phosh-toolkit` | 0.32.0 (`f6b4e2d`) | GPL-3.0-or-later[^toolkit] | `LICENSE` → `/app/share/licenses/<app id>/phosh-toolkit/` | update check (git tags) |
| `libshumate` | 1.7.1 (from `toolkit/flatpak/libshumate.yml` at v0.32.0) | LGPL-2.1-or-later[^shumate] | `COPYING` → `/app/share/licenses/<app id>/libshumate/` | toolkit's update check |
| `protobuf-c` | 1.5.2 (nested in libshumate) | BSD-2-Clause[^shumate] | `LICENSE` → `/app/share/licenses/<app id>/protobuf-c/` | toolkit's update check |
| `mirage` | this repository | AGPL-3.0-or-later | installed by the Flatpak workflow | – |

GPL-3.0-or-later, LGPL-2.1-or-later and BSD-2-Clause are compatible
with Mirage's AGPL-3.0-or-later. The libshumate module comes from the
toolkit as the git submodule `toolkit/`, at the tag the `phosh-toolkit`
module pins; move both together.

Only the toolkit's `lib/phosh_toolkit/` is installed, by its own
`scripts/install-lib.sh`, which knows the files of the package
([toolkit usage](../../phosh-toolkit/docs/toolkit-usage.md#3c-shared-python-package)).
The script exists from `v0.29.0` on, so never pin an older tag.

The tiles come from `tile.openstreetmap.org` under the OSM tile usage
policy: Mirage sends `User-Agent: Mirage/<version> (+repository URL)`,
and the map shows the attribution (libshumate's licence overlay).

The place search asks `nominatim.openstreetmap.org` (OpenStreetMap data
under the ODbL) when the user searches; its usage policy and how Mirage
keeps it: [place search](place-search.md).

Routes along roads come from `routing.openstreetmap.de` (FOSSGIS's OSRM
server, OpenStreetMap data under the ODbL) when the user asks for them;
its usage policy and how Mirage keeps it:
[routes along roads](routing.md#usage-policy).
