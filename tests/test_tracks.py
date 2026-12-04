"""GPX reading and playback: interpolation, speed and heading at 1 Hz,
real time and set speed, pause, seek, loop, noise and signal loss."""
import math

import pytest

from mirage import gpx
from mirage.playback import Playback, Realism, bearing, distance

GPX = """<?xml version="1.0"?>
<gpx version="1.1" creator="test" xmlns="http://www.topografix.com/GPX/1/1">
  <wpt lat="52.5" lon="13.4"><name>Start</name></wpt>
  <trk><name>Drive</name><trkseg>
    <trkpt lat="52.0" lon="13.0"><ele>30</ele><time>2026-12-04T10:00:00Z</time></trkpt>
    <trkpt lat="52.001" lon="13.0"><ele>40</ele><time>2026-12-04T10:00:10Z</time></trkpt>
  </trkseg><trkseg>
    <trkpt lat="52.001" lon="13.001"><time>2026-12-04T10:00:20Z</time></trkpt>
  </trkseg></trk>
  <rte><rtept lat="1" lon="2"/><rtept lat="1" lon="3"/></rte>
</gpx>"""


def track():
    return gpx.parse(GPX).tracks[0]


def test_parse_tracks_routes_waypoints():
    data = gpx.parse(GPX)
    drive, route = data.tracks
    assert drive.name == "Drive" and len(drive.points) == 3
    assert drive.points[0].elevation == 30
    assert drive.points[1].time - drive.points[0].time == 10
    assert drive.timed
    assert route.name == "Route 1" and not route.timed
    assert data.waypoints[0][0] == "Start"


@pytest.mark.parametrize("text", [
    "not xml", "<kml/>", '<gpx><trk><trkseg><trkpt lat="x" lon="1"/>'
    '</trkseg></trk></gpx>', "<gpx/>"])
def test_bad_files_are_refused(text):
    with pytest.raises(gpx.GpxError):
        gpx.parse(text)


def test_write_reads_back():
    again = gpx.parse(gpx.write(track())).tracks[0]
    assert again.name == "Drive"
    assert [p.time for p in again.points] == [p.time for p in track().points]
    assert again.points[0].latitude == pytest.approx(52.0)


def test_geometry():
    a, b = gpx.Point(52.0, 13.0), gpx.Point(52.001, 13.0)
    assert distance(a, b) == pytest.approx(111.2, abs=0.2)
    assert bearing(a, b) == pytest.approx(0.0)
    assert bearing(b, a) == pytest.approx(180.0)
    assert bearing(gpx.Point(0, 0), gpx.Point(0, 1)) == pytest.approx(90.0)


def test_real_time_interpolates_with_speed_and_heading():
    playback = Playback(track())
    assert playback.duration == 20
    fix = playback.advance(5)
    assert fix.latitude == pytest.approx(52.0005)
    assert fix.altitude == pytest.approx(35)
    assert fix.speed == pytest.approx(11.12, abs=0.05)
    assert fix.heading == pytest.approx(0.0)
    fix = playback.advance(10)            # second segment, heading east
    assert fix.heading == pytest.approx(90.0, abs=0.1)


def test_multiplier_and_end_without_loop():
    playback = Playback(track(), multiplier=10)
    fix = playback.advance(3)
    assert playback.finished
    assert fix.latitude == pytest.approx(52.001)
    assert fix.speed == 0 and fix.heading is None


def test_set_speed_ignores_times_and_loops():
    playback = Playback(track(), speed=50 / 3.6, loop=True)
    assert playback.duration == pytest.approx(playback.length / (50 / 3.6))
    fix = playback.advance(1)
    assert fix.speed == pytest.approx(50 / 3.6)
    playback.advance(playback.duration)
    assert not playback.finished
    assert playback.position == pytest.approx(1.0)


def test_untimed_route_needs_a_speed():
    route = gpx.parse(GPX).tracks[1]
    with pytest.raises(ValueError):
        Playback(route)
    assert Playback(route, speed=10).duration > 0


def test_pause_stands_still_and_seek_jumps():
    playback = Playback(track())
    playback.advance(5)
    playback.paused = True
    fix = playback.advance(5)
    assert playback.position == 5
    assert fix.speed == 0 and fix.heading is None
    playback.seek(0.5)
    assert playback.position == 10
    assert playback.progress == 0.5


def test_signal_loss_stretch_sends_nothing():
    playback = Playback(track(), realism=Realism(loss_start=0.25,
                                                 loss_end=0.5))
    assert playback.advance(2) is not None
    assert playback.advance(4) is None        # at 30 %
    assert playback.advance(5) is not None    # at 55 %


def test_noise_is_reproducible_and_about_its_size():
    def offsets(seed):
        playback = Playback(track(), realism=Realism(noise_m=5, seed=seed))
        clean = Playback(track())
        result = []
        for _ in range(15):
            noisy, exact = playback.advance(1), clean.advance(1)
            result.append(distance(
                gpx.Point(noisy.latitude, noisy.longitude),
                gpx.Point(exact.latitude, exact.longitude)))
        return result
    first = offsets(1)
    assert first == offsets(1)
    assert 1 < sum(first) / len(first) < 15
    assert not math.isclose(first[0], offsets(2)[0])


def test_store_saves_lists_removes_and_restores(tmp_path):
    from mirage.tracks import Store
    store = Store(tmp_path)
    track_id = store.add(track())
    store.add(gpx.Track("Another walk", [gpx.Point(1, 2), gpx.Point(1, 3)]))
    assert [t.name for _, t in store.list()] == ["Another walk", "Drive"]
    assert (tmp_path / f"{track_id}.gpx").stat().st_mode & 0o777 == 0o600
    removed = store.remove(track_id)
    assert [t.name for _, t in store.list()] == ["Another walk"]
    store.add(removed, track_id)
    assert store.load(track_id).timed
    (tmp_path / "broken.gpx").write_text("nope")
    assert len(store.list()) == 2
