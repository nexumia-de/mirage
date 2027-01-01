---
okf_version: "0.2"
---

# Mirage knowledge bundle

[Open Knowledge Format](https://github.com/GoogleCloudPlatform/knowledge-catalog/blob/main/okf/SPEC.md)
(OKF v0.2) bundle of this app. Shared Phosh knowledge lives in
[../../phosh-toolkit/docs/index.md](../../phosh-toolkit/docs/index.md).
Change history: one file per entry in [log.d/](log.d/), entries until
2026-12-22 in [log.md](log.md).

# Plan

* [Roadmap](roadmap.md) - Goals and exit criteria of the milestones M0–M3; the work items are GitHub issues in those milestones.
* [Feature inventory](features.md) - What the app will do, by milestone, and what stays in the backlog.

# Design

* [GeoClue as the way in](geoclue.md) - How a simulated position reaches apps, verified in GeoClue's source: the NMEA socket, the sentences and fields read, accuracy from HDOP, source priority, where the socket lives, what the phone must confirm.
* [gpsd emulation](gpsd.md) - A gpsd stand-in on localhost port 2947 for apps that read gpsd: the requests and reports checked in gpsd's source, stop and signal loss, a taken port, tests with gpsd's own clients.
* [NMEA logs](nmea-logs.md) - What Mirage reads of an imported NMEA log: GGA and RMC with a fix, merged per second, at the recorded times; dates, midnight, and what is skipped.
* [Place search](place-search.md) - Searching a place by name or address through Nominatim: what a result does, usage policy, the switch file, privacy, tests.
* [Recorded signal](recorded-signal.md) - Signal loss and accuracy of a recorded drive: how GPX segments and HDOP keep them, how they play, the preference that turns it off.
* [Routes along roads](routing.md) - How a drawn route follows roads through the FOSSGIS OSRM server: request, answer, errors, usage policy, privacy, what is not tested.
* [Visual design](design.md) - Stock libadwaita with the desert-amber accent, the screens and thumb reach.

# Development

* [Development environment](dev-environment.md) - The check command, the tests in the shipped runtime, commands that work in the cloud container, Python version, what a new page, dialog or widget has to observe when it or the window closes, hosts.
* [Bundled dependencies](dependencies.md) - phosh-toolkit's package, libshumate and protobuf-c in the Flatpak, with licences and licence files.
* [Owner checks](owner-checks.md) - What only the owner can do (phone, secrets, other repositories).

# Decision records

* [Decisions](decisions/index.md) - Name, language, licence, the way into GeoClue, gpsd clients, the place search and routing services.
