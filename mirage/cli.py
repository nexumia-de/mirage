"""Command line control for scripted tests. The options reach the
running instance, which opens its window and acts:

    mirage --position 52.5163,13.3777
    mirage --play drive.gpx --speed 50 --loop
    mirage --play drive.nmea
    mirage --track "Morning drive" --multiplier 5
    mirage --stop

`--play` reads a file path; inside the Flatpak only files the app can
read work (saved tracks with `--track` always do). No GTK."""
import argparse
from dataclasses import dataclass

from mirage import coordinates


class CliError(ValueError):
    pass


@dataclass
class Command:
    position: tuple | None = None    # (latitude, longitude)
    play: str | None = None          # GPX file or NMEA log path
    track: str | None = None         # name of a saved track
    speed: float | None = None       # km/h; None: the file's times
    multiplier: float = 1.0
    loop: bool = False
    stop: bool = False

    @property
    def empty(self):
        return not (self.position or self.play or self.track or self.stop)


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise CliError(message)


def parser():
    p = _Parser(prog="mirage", description="Location Simulator")
    what = p.add_mutually_exclusive_group()
    what.add_argument("--position", metavar="LAT,LON",
                      help="simulate a fixed position (also geo: URIs)")
    what.add_argument("--play", metavar="FILE", help="play a GPX file or NMEA log")
    what.add_argument("--track", metavar="NAME",
                      help="play a saved track by name")
    what.add_argument("--stop", action="store_true",
                      help="stop the simulation")
    p.add_argument("--speed", type=float, metavar="KMH",
                   help="constant speed instead of the file's times")
    p.add_argument("--multiplier", type=float, default=1.0, metavar="N",
                   help="play N times faster")
    p.add_argument("--loop", action="store_true", help="start over at the end")
    return p


def parse(args):
    """`args` without the program name. Raises CliError."""
    ns = parser().parse_args(args)
    position = None
    if ns.position is not None:
        try:
            position = coordinates.parse(ns.position)
        except ValueError as error:
            raise CliError(str(error)) from None
    if ns.speed is not None and ns.speed <= 0:
        raise CliError("--speed must be above 0")
    if ns.multiplier <= 0:
        raise CliError("--multiplier must be above 0")
    if (ns.speed or ns.loop or ns.multiplier != 1.0) and not (
            ns.play or ns.track):
        raise CliError("--speed, --multiplier and --loop need --play or "
                       "--track")
    return Command(position, ns.play, ns.track, ns.speed, ns.multiplier,
                   ns.loop, ns.stop)
