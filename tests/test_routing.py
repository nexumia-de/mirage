"""The routing client against a stand-in that gives OSRM's documented
answers (tests/osrm_server.py); it does not prove what the real server
says today."""
import json
import logging
import threading
import time

import pytest
from gi.repository import Gio

import osrm_server
from mirage import USER_AGENT, routing

POINTS = [(52.517037, 13.38886), (52.529407, 13.397634)]


@pytest.fixture
def osrm():
    with osrm_server.serve() as server:
        yield server


def ok(coordinates, distance=90.0, snapped=(3.5, 0.0)):
    return json.dumps({"code": "Ok", "waypoints": [
        {"location": [13.0, 52.0], "distance": d} for d in snapped],
        "routes": [{"distance": distance, "geometry": {
            "type": "LineString", "coordinates": coordinates}}]})


def test_url_has_longitude_first_and_the_profile_in_the_path():
    assert routing.url(routing.SERVER, "bike", POINTS) == (
        "https://routing.openstreetmap.de/routed-bike/route/v1/driving/"
        "13.388860,52.517037;13.397634,52.529407"
        "?overview=full&geometries=geojson")
    with pytest.raises(ValueError):
        routing.url(routing.SERVER, "../x", POINTS)


@pytest.mark.parametrize("profile", [p[0] for p in routing.PROFILES])
def test_route_over_http(osrm, profile):
    route = routing.Router(server=osrm.url).route(profile, POINTS)
    assert route.distance == 4321.0
    assert route.points == (POINTS[0], (POINTS[0][0], POINTS[1][1]), POINTS[1])
    (path, agent), = osrm.requests
    assert path.startswith(f"/routed-{profile}/route/v1/driving/13.388860,")
    assert agent == USER_AGENT and "github.com/nexumia-de/mirage" in agent


@pytest.mark.parametrize("status, body, kind", [
    (400, '{"code": "NoRoute", "message": "x"}', routing.NO_ROUTE),
    (400, '{"code": "NoSegment"}', routing.NO_ROUTE),
    (400, '{"code": "TooBig"}', routing.TOO_BIG),
    (400, '{"code": "InvalidQuery"}', routing.BAD_ANSWER),
    (429, "slow down", routing.BUSY),
    (503, "<html>", routing.BUSY),
    (414, "<html>URI too long</html>", routing.TOO_BIG),
    (200, "<html>a hotel's sign-in page</html>", routing.BAD_ANSWER),
    (200, "[]", routing.BAD_ANSWER),
    (200, '{"code": "Ok", "routes": []}', routing.BAD_ANSWER),
    (200, ok([[13.0, 52.0], [13.0]]), routing.BAD_ANSWER),
    (200, ok([[13.0, 52.0], [13.0, 95.0]]), routing.BAD_ANSWER),
    (200, ok([[13.0, 52.0], [float("nan"), 52.0]]), routing.BAD_ANSWER),
    (200, ok([[13.0, 52.0], [13.0, 52.0]], 0), routing.NO_ROUTE),
    (200, ok([[13.0, 52.0], [13.1, 52.0]], -5), routing.BAD_ANSWER),
    (200, ok([[13.0, 52.0], [13.1, 52.0]], snapped=(0, "x")),
     routing.BAD_ANSWER),
    # A point in the sea, moved onto a road 98 km away by the real server.
    (200, ok([[13.0, 52.0], [13.1, 52.0]], snapped=(98491.8, 2.0)),
     routing.FAR),
])
def test_answers_without_a_route(osrm, status, body, kind):
    osrm.reply = status, body.encode()
    with pytest.raises(routing.RoutingError) as error:
        routing.Router(server=osrm.url).route("car", POINTS)
    assert error.value.kind == kind
    assert str(error.value) and "52.5" not in str(error.value)


def test_a_huge_answer_is_not_read_to_the_end(osrm, monkeypatch):
    monkeypatch.setattr(routing, "MAX_ANSWER_BYTES", 1000)
    osrm.reply = 200, b" " * 5000
    with pytest.raises(routing.RoutingError) as error:
        routing.Router(server=osrm.url).route("car", POINTS)
    assert error.value.kind == routing.TOO_BIG


def test_unreachable_server_and_no_points_in_the_log(caplog):
    with osrm_server.serve() as gone:
        pass
    with caplog.at_level(logging.DEBUG):
        with pytest.raises(routing.RoutingError) as error:
            routing.Router(server=gone.url).route("car", POINTS)
    assert error.value.kind == routing.NETWORK
    assert "network" in caplog.text
    assert "52.5" not in caplog.text and "13.3" not in caplog.text


def test_at_most_one_request_per_second(osrm, monkeypatch):
    now, slept = [100.0], []

    def sleep(seconds):
        slept.append(seconds)
        now[0] += seconds
    monkeypatch.setattr(routing.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(routing.time, "sleep", sleep)
    router = routing.Router(server=osrm.url)
    router.route("car", POINTS)
    now[0] += 0.25
    router.route("foot", POINTS)
    now[0] += 5
    router.route("bike", POINTS)
    assert slept == [0, 0.75, 0]


def test_cancel_ends_a_waiting_request(osrm):
    osrm.gate.clear()
    cancellable = Gio.Cancellable()
    result = []

    def work():
        try:
            routing.Router(server=osrm.url).route("car", POINTS, cancellable)
        except routing.RoutingError as error:
            result.append(error.kind)
    worker = threading.Thread(target=work)
    worker.start()
    deadline = time.monotonic() + 5
    while not osrm.requests and time.monotonic() < deadline:
        time.sleep(0.01)
    cancellable.cancel()
    worker.join(5)
    assert result == [routing.CANCELLED]


def test_cancelled_before_it_is_sent(osrm):
    cancellable = Gio.Cancellable()
    cancellable.cancel()
    with pytest.raises(routing.RoutingError) as error:
        routing.Router(server=osrm.url).route("car", POINTS, cancellable)
    assert error.value.kind == routing.CANCELLED and not osrm.requests


def test_all_windows_share_one_router():
    """The limit of one request per second holds across windows."""
    assert routing.shared() is routing.shared()
