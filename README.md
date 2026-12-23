# Location Simulator (Mirage)

*Location Simulator* is the name you see in the app grid; the code name
*Mirage* is used for the repository, app id and package.

Adaptive GTK4/libadwaita app for [Phosh](https://phosh.mobi/) phones
and the desktop: give the apps on your device a position you choose, a
fixed place picked on a map or a GPX track played back at the speed you
set, to test maps and turn-by-turn navigation without going outside.

Status: a fixed position and tracks work (GPX and NMEA log import, drawn routes
that can follow roads, playback at a set speed or in real time, noise and signal loss, command
line control); confirmed on the phone step by step. Plan:
[milestones](https://github.com/nexumia-de/mirage/milestones),
[docs/roadmap.md](docs/roadmap.md).

Scripted tests:

```sh
mirage --play drive.gpx --speed 50 --loop
```

```sh
mirage --stop
```

## Setup on the phone

Apps get their position from GeoClue, and a Flatpak cannot change
GeoClue's settings. Once, the app shows a command under
Menu → Host Setup that points GeoClue at Location Simulator; run it in
a terminal and restart the phone. While this setting is in place the
phone's own GPS is not used; the same page shows the command that
undoes it. Why it works this way: [docs/geoclue.md](docs/geoclue.md).

## Privacy

Positions and saved places stay on the device. The map loads tiles
from OpenStreetMap, which sees the area you look at. When you search for
a place, the text you typed is sent to OpenStreetMap's search service
(`nominatim.openstreetmap.org`). Right before a search, once a day (or
an hour after a failed try), the app also reads a small file from this
repository on GitHub that says which server to ask. If you tap Follow
Roads while drawing a route, the points you tapped are sent to
`routing.openstreetmap.de`, the routing server of the OpenStreetMap
association FOSSGIS; without that tap they are not. Nothing else is
sent anywhere. For apps that read gpsd, the simulated position is
served on this device only (localhost port 2947), which Preferences
can turn off.

## Support

Mirage is free for everyone. If you want to support its development
and more free apps, you can do so on
[Liberapay](https://liberapay.com/suitably). What the money pays for
and which fees each platform takes:
[support](https://github.com/nexumia-de/phosh-toolkit/blob/main/docs/support.md).

## Development

This repository uses
[phosh-toolkit](https://github.com/nexumia-de/phosh-toolkit), checked out
next to it:

```sh
git clone https://github.com/nexumia-de/phosh-toolkit.git
git clone --recurse-submodules https://github.com/nexumia-de/mirage.git
bash phosh-toolkit/setup.sh
```

Run from the source tree and test (`scripts/check.sh` is the command CI
runs, [details](docs/dev-environment.md#check)):

```sh
cd mirage
PYTHONPATH=../phosh-toolkit/lib python3 -m mirage
scripts/check.sh
```

Build and install the Flatpak:

```sh
flatpak-builder --user --install --force-clean build-dir de.nexumia.Mirage.yml
```

## Licence

[AGPL-3.0-or-later](LICENSE); the AppStream metadata is CC0-1.0.
Contributions: [CONTRIBUTING.md](CONTRIBUTING.md).
