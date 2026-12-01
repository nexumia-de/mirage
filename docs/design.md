---
type: Concept
title: Visual design
description: Stock libadwaita with Mirage's desert-amber accent, why amber, the planned screens at 360 px and on the desktop.
tags: [design, accent, adaptive, libadwaita]
resource: ../mirage/style.css
generated: { by: claude-code/2.1.333, at: 2026-12-01T07:30:00Z }
sources:
  - id: accents
    resource: ../../phosh-toolkit/docs/decisions/app-accent-colours.md
    title: phosh-toolkit decision "One accent colour per app"
---

Mirage follows the toolkit's [visual design](../../phosh-toolkit/docs/design.md)
and [adaptive UI](../../phosh-toolkit/docs/adaptive-libadwaita.md) rules.

# Accent

Desert amber `#a94f0b` with white text (contrast 5.5:1), set only
through `--accent-bg-color`/`--accent-fg-color` in `mirage/style.css`
(plus `@define-color` for libadwaita 1.5 hosts)[^accents]. Light and
dark follow the system; Preferences → Appearance → Style offers Follow
System / Light / Dark (`phosh_toolkit.style`). The metainfo branding
colours are `#f6e0cc` (light) and `#4a2306` (dark).

Why amber (chosen 2026-12-01 for the scaffold): a mirage is heat over
sand; and it differs from the other apps' accents: Nauta teal
`#127a8a`, Ephyra blue `#00a4dc`, Pulsus red `#c6345a`, Vestigia
violet `#6741d9` (from Vestigia's design notes, 2026-11-16).

# Screens (planned)

| Screen | Narrow (≤ 600 sp) | Wide |
|---|---|---|
| Map | Full-height map; the simulated point and the reported one as markers; Start/Stop and playback in a bottom bar | Same, with saved places and tracks in a sidebar |
| Setup | Pushed page: what is missing, the command with a copy button, Check Again | Same |
| Places, tracks | Pushed pages with lists; delete with Undo | Sidebar |

The start page of the scaffold is an `AdwStatusPage` in the window's
only `AdwNavigationView`.
