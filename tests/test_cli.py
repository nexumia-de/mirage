import pytest

from mirage import cli


def test_position_and_geo_uri():
    assert cli.parse(["--position", "52.5,13.4"]).position == (52.5, 13.4)
    assert cli.parse(["--position", "geo:1,2"]).position == (1.0, 2.0)


def test_play_with_options():
    command = cli.parse(["--play", "a.gpx", "--speed", "50", "--loop",
                         "--multiplier", "2"])
    assert (command.play, command.speed, command.loop,
            command.multiplier) == ("a.gpx", 50.0, True, 2.0)


def test_nothing_given_is_empty():
    assert cli.parse([]).empty


@pytest.mark.parametrize("args", [
    ["--position", "x"], ["--speed", "50"], ["--play", "a", "--speed", "0"],
    ["--play", "a", "--track", "b"], ["--bogus"]])
def test_refused(args):
    with pytest.raises(cli.CliError):
        cli.parse(args)
