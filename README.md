# Location Simulator (Mirage)

*Location Simulator* is the name you see in the app grid; the code name
*Mirage* is used for the repository, app id and package.

Adaptive GTK4/libadwaita app for [Phosh](https://phosh.mobi/) phones
and the desktop: give the apps on your device a position you choose, a
fixed place picked on a map or a GPX track played back at the speed you
set, to test maps and turn-by-turn navigation without going outside.

Status: milestone M0. The app is scaffolded but does nothing yet. How
the simulated position reaches the system's location service (GeoClue)
from inside the Flatpak sandbox is being verified first, see
[docs/geoclue.md](docs/geoclue.md), the
[milestones](https://github.com/nexumia-de/mirage/milestones) and
[docs/roadmap.md](docs/roadmap.md).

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
git clone https://github.com/nexumia-de/mirage.git
bash phosh-toolkit/setup.sh
```

Run from the source tree and test:

```sh
cd mirage
PYTHONPATH=../phosh-toolkit/lib python3 -m mirage
xvfb-run -a python3 -m pytest
```

Build and install the Flatpak:

```sh
flatpak-builder --user --install --force-clean build-dir de.nexumia.Mirage.yml
```

## Licence

[AGPL-3.0-or-later](LICENSE); the AppStream metadata is CC0-1.0.
Contributions: [CONTRIBUTING.md](CONTRIBUTING.md).
