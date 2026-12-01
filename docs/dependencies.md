---
type: Reference
title: Bundled dependencies
description: Every module the Flatpak bundles (phosh-toolkit's package) with pinned version, licence and licence files; everything else comes from the GNOME runtime.
tags: [dependencies, licensing, flatpak]
generated: { by: claude-code/2.1.333, at: 2026-12-01T07:30:00Z }
sources:
  - id: toolkit
    resource: https://github.com/nexumia-de/phosh-toolkit/tree/v0.9.1
    title: phosh-toolkit v0.9.1 (LICENSE)
---

# Rules

The shared rules are in
[../../phosh-toolkit/docs/licensing.md](../../phosh-toolkit/docs/licensing.md).
CI fails if a module of `de.nexumia.Mirage.yml` is missing here or
installs no licence files.

# Modules

| Module | Version | Licence | Licence files | Updates |
|---|---|---|---|---|
| `phosh-toolkit` | 0.9.1 (`7dc3748`) | GPL-3.0-or-later[^toolkit] | `LICENSE` → `/app/share/licenses/<app id>/phosh-toolkit/` | update check (git tags) |
| `mirage` | this repository | AGPL-3.0-or-later | installed by the Flatpak workflow | – |

GPL-3.0-or-later is compatible with Mirage's AGPL-3.0-or-later.
