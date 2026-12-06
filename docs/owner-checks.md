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
- [ ] #28: run the new setup file once (`sudo sh ~/mirage-setup.sh`).
  With Mirage closed, `cat /etc/geoclue/conf.d/90-mirage.conf` fails
  (GPS in use); open Mirage: the file exists; quit: gone again. Keep a
  location app open across opening Mirage and note whether it still
  gets positions (result into [GeoClue](geoclue.md), Still to confirm).

# Other repositories

- [ ] After the first release: add `nexumia-de/mirage` to
  phosh-apps' `apps.txt`.
