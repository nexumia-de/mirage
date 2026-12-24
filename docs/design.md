---
type: Concept
title: Visual design
description: Stock libadwaita with Mirage's desert-amber accent, why amber, the screens at 360 px and on the desktop, the map markers.
tags: [design, accent, adaptive, libadwaita]
resource: ../mirage/style.css
generated: { by: claude-code/2.1.358, at: 2026-12-24T05:00:00Z }
sources:
  - id: accents
    resource: ../../phosh-toolkit/docs/decisions/app-accent-colours.md
    title: phosh-toolkit decision "One accent colour per app"
  - id: toolbarview
    resource: https://github.com/GNOME/libadwaita/blob/1.7.0/src/adw-toolbar-view.c
    title: libadwaita, adw-toolbar-view.c at 1.5.0, 1.6.0, 1.7.0 and 1.9.2 (read 2026-12-22)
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

# Screens

| Screen | Narrow (≤ 600 sp) | Wide |
|---|---|---|
| Map (root) | Full-height map; a banner with Set Up while the host setup is missing; bottom bar with the status line, Enter Coordinates, Save Place and a wide Start/Stop button | Same, the bottom bar clamped to 600 px |
| Setup | Pushed page led by the state as a headline (icon, `title-1` "Ready" / "Not Set Up" / "Folder Belongs to Another User", one dimmed line: the toolkit's `Headline`) with Check Again; then why, the "Only the Simulated Position" switch in a group of its own, "Set Up Once" (save the file, the commands with Copy), the undo file and command. Once ready, why, the switch and the steps fold behind a "Set Up Again" row (issue #51) | Same |
| Saved places | Pushed page; tap to go there, delete with Undo | Same |
| Tracks | Pushed page: Import Track File… (GPX or NMEA log), Draw a Route, saved tracks (length, duration); tap to select, delete with Undo | Same |
| Map with a track | The track as an accent line, fitted; the playback bar replaces the point bar: name and Close, progress (seek) with time, speed drop-down, Loop toggle, a wide Play/Pause/Resume button, Stop | Same, clamped to 600 px |
| Drawing a route | Taps add points to the line; bar with Remove Last Point and Follow Roads over Cancel and Save Route. Follow Roads is a menu (By Car, By Bike, On Foot; Straight Lines; Fix the Map…), its first section titled "Points go to FOSSGIS", the last "OpenStreetMap Data"; the status line then says length, way of travelling and attribution | Same, clamped to 600 px |
| Place search | Bottom sheet with the entry on top, results as a boxed list, attribution below them | Floating dialog, 420 px wide |
| Coordinates, place name | `AdwAlertDialog` with one entry, the button enabled only for valid input | Same |

Search Places floats over the lower right end of the map, above the
attribution (`osd`, 48 px): within thumb reach, and there in every mode
of the bottom bar, which has no room for a fourth button beside a wide
Start. The search is the toolkit's dialog, a bottom sheet on the phone
([place search](place-search.md)).

Header bar: Saved Places and Tracks (start), main menu with Host Setup (end).

After an update that brought a feature, the first start shows the toast
"Updated to 1.2" with the button What's New for 10 seconds. It opens the
notes of the missed releases, as does What's New in the main menu above
About, which lists the last five when none is new. The rules are the
toolkit's (`whats_new` in phosh-toolkit's `docs/shared-connection.md`,
"After an update"); the last version seen is in `whats-new.json` in the
folder `de.nexumia.Mirage` of the data directory. `mirage --stop` opens
no window and leaves the toast for the next start with one.

Rows and toasts that show a name the user or a file gave (place, track,
file) are plain text, `use_markup=False`: libadwaita reads their titles
as markup otherwise and shows `Café & Bar` blank (issue #81).

Zoom by pinch or scroll; the zoom buttons are hidden because they would
sit under the banner.

Bottom bar buttons are plain buttons, not `pill` (adaptive rule 10 of
phosh-toolkit's `docs/adaptive-libadwaita.md`), 48 px high through the
`.mirage-bar-button` class in `style.css` like the icon buttons beside
them. Secondary text uses `dimmed`; single-sentence texts end without a
period (page composition P8 of phosh-toolkit's `docs/design.md`).

A limit at 360 px, found with GTK 4.14 and libadwaita 1.5
(2026-12-22): a menu wider than the screen closes at once, so section
titles stay short (`tests/test_ui.py` checks Follow Roads; the same
menu measured 296 px here and 343 px on CI's Ubuntu 24.04 fonts, so
leave room: bold section titles of about 20 characters).

The status line may wrap. `AdwToolbarView` of libadwaita 1.5 and 1.6
allocates its bottom bar the height it has without a width limit
(`adw_toolbar_view_size_allocate` measures with -1), which cut the
buttons off under a wrapped line (issue #58); from 1.7 on it passes the
width[^toolbarview]. `mirage/bottom_bar.py` makes up for it on the older
hosts (Ubuntu 24.04, CI) and does nothing on newer ones such as the
Flatpak's GNOME 51 runtime. A bottom bar goes through its
`bottom_bar()`. Not checked on the runtime or the phone, only in
libadwaita's source.

# Map markers

The simulated point is a filled accent dot with a light border
(`.mirage-point`); the position GeoClue reports to apps is a larger
accent ring (`.mirage-reported`), so both stay visible when they
match. The status line carries the same information as text, in
words without service names (issue #50): "Not simulated · 52.51628,
13.37771", "Simulating … · waiting for an app to ask for the
position", "… · apps receive this position", "… · apps receive
52.51628, 13.37771 (±3 m)"; five decimals (about 1 m), where pasted
text keeps six. A failed check of what apps receive is a toast and a
log line, never text in the status line. GeoClue is named only on the
Host Setup page, in the log and in the problem report.
