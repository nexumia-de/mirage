---
type: Concept
title: Owner checks
description: What only the owner can do for Mirage - repository settings, secrets, the phone, other repositories - as one checklist.
tags: [owner, checklist, device]
generated: { by: claude-code/2.1.333, at: 2026-12-01T07:30:00Z }
---

Tick an item off by deleting it; results go into the concept file
named in the item.

# Repository

- [ ] Import `.github/rulesets/main.json` (Settings → Rules → Rulesets
  → Import) once the first pull request has run the checks
  ([branch protection](../../phosh-toolkit/docs/branch-protection.md)).
- [ ] Add the secrets `PUBLISH_TOKEN` (release and nightly publishing)
  and `UPDATE_TOKEN` (update check), as in the other app repositories.
- [ ] Create the labels and milestones if an agent could not.

# Phone

- [ ] M0/M1 (#2): install the nightly, open Menu → Host Setup, run the
  command (with `doas` if there is no `sudo`), restart the phone. Then
  pick a point, Start, and check: GNOME Maps shows the point; Mirage's
  status says "apps get" the same coordinates; Stop removes the
  notification and after about 30 s Maps falls back. Report the GeoClue
  version (`apk info geoclue` or the package manager's equivalent).
  Results go into "Still to confirm on the phone" in
  [GeoClue](geoclue.md).
- [ ] #26: keep a location app open (`where-am-i` or GNOME Maps), Start
  a point, Stop, Start another point: the open app follows the new
  point and the status line says, after Stop, that open apps keep the
  last position. Close the app: a newly opened one shows the real
  position again.
- [ ] #40: open Mirage, wait a minute, open `where-am-i -a 8`, then
  Start a point: `where-am-i` shows the point within a few seconds,
  without a GeoClue restart.
- [ ] #30: Start a point, close the window: the notification stays and
  apps keep the simulated position. Tap Stop in the notification: the
  notification goes, Mirage quits and `/etc/geoclue/conf.d/90-mirage.conf`
  is gone. Start again, close, reopen Mirage from the app grid: it shows
  the running point (or track) with Stop.
- [ ] #75: after the second update from now that brings a feature (the
  first one only records the version), open the app: a toast "Updated to
  …" with What's New shows once, and not on the next start.

# Other repositories

- [ ] After the first release: add `nexumia-de/mirage` to
  phosh-apps' `apps.txt`.

# Required check "flatpak / Flatpak OK" (repository settings)

- [ ] Re-import `.github/rulesets/main.json` (Settings → Rules → Rulesets → Import a ruleset, then delete the older ruleset for `main`), so `flatpak / Flatpak OK` replaces the three Flatpak job checks. (owner only: repository settings)
