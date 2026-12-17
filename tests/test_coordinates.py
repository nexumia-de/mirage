import pytest

from mirage import coordinates


@pytest.mark.parametrize("text, expected", [
    ("52.5163, 13.3777", (52.5163, 13.3777)),
    ("52.5163 13.3777", (52.5163, 13.3777)),
    (" -33.85;151.21 ", (-33.85, 151.21)),
    ("geo:52.5163,13.3777", (52.5163, 13.3777)),
    ("GEO:52.5163,13.3777,34;u=10", (52.5163, 13.3777)),
    ("geo:0,0?z=4", (0.0, 0.0)),
])
def test_accepted_forms(text, expected):
    assert coordinates.parse(text) == pytest.approx(expected)


@pytest.mark.parametrize("text", [
    "", "52.5", "abc, def", "91, 0", "0, 181", "geo:1", "geo:1,2,3,4"])
def test_refused(text):
    with pytest.raises(ValueError):
        coordinates.parse(text)


def test_format_parses_back():
    text = coordinates.format(52.5162746, -13.3777041)
    assert text == "52.516275, -13.377704"
    assert coordinates.parse(text) == pytest.approx((52.516275, -13.377704))


def test_short_has_five_decimals():
    assert coordinates.short(52.51628, 13.37771) == "52.51628, 13.37771"
