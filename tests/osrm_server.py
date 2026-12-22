"""A stand-in for the routing service: OSRM's documented answers over
HTTP on localhost. The way goes straight between the points with one
corner before each, so it has more points than were asked for."""
import json
import threading
import urllib.parse
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def answer(points):
    """OSRM's Ok answer for [(longitude, latitude)]."""
    way = [points[0]]
    for a, b in zip(points, points[1:]):
        way += [(b[0], a[1]), b]
    waypoints = [{"location": list(p), "distance": 0.0, "name": ""}
                 for p in points]
    return {"code": "Ok", "waypoints": waypoints, "routes": [{
        "distance": 4321.0, "duration": 600.0, "weight": 600.0,
        "weight_name": "routability", "legs": [],
        "geometry": {"type": "LineString",
                     "coordinates": [list(p) for p in way]}}]}


class Osrm:
    def __init__(self):
        self.requests = []          # (path with query, User-Agent)
        self.reply = None           # (status, bytes) instead of a route
        self.gate = threading.Event()   # cleared: answers wait
        self.gate.set()
        self.url = None


@contextmanager
def serve():
    osrm = Osrm()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            osrm.requests.append((self.path, self.headers["User-Agent"]))
            osrm.gate.wait(10)
            text = urllib.parse.urlsplit(self.path).path.rsplit("/", 1)[-1]
            points = [tuple(float(v) for v in pair.split(","))
                      for pair in text.split(";")]
            status, body = osrm.reply or (
                200, json.dumps(answer(points)).encode())
            try:
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except OSError:
                pass                # the client cancelled

        def log_message(self, *_):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever,
                     kwargs={"poll_interval": 0.02}, daemon=True).start()
    osrm.url = f"http://127.0.0.1:{server.server_port}"
    try:
        yield osrm
    finally:
        osrm.gate.set()
        server.shutdown()
        server.server_close()
