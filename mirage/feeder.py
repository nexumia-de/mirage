"""Serves the simulated position to GeoClue: a Unix socket that GeoClue
connects to as a client (its `nmea-socket` option), GGA and RMC once a
second to every connected reader. The socket opens before GeoClue is
switched to it (`open()`, issue #40) and, with the open connections,
outlives a stop (GeoClue does not reconnect to an app that is still
open); only `close()` ends them. GLib and Gio only, no GTK."""
import logging
import os
import stat

from gi.repository import Gio, GLib, GObject

from mirage import nmea

log = logging.getLogger("mirage.feeder")

INTERVAL_MS = 1000


class Feeder(GObject.Object):
    """`open()` creates the socket without sending; `start(fix)` opens
    it if needed and sends `fix` until `stop()`; `fix` may be replaced at
    any time and goes out with the next second. With `source` set (a
    callable), each second's fix comes from `source()` instead; None
    sends nothing that second (signal lost). `stop()` only stops
    sending: the socket and the connections stay up, so a later
    `start()` reaches apps that stayed open. `close()` ends everything.
    `readers-changed(n)` when GeoClue connects or disconnects: GeoClue
    connects only while an app asks it for the location, retries every
    5 s while connecting fails and never after a closed connection.
    `position(fix)` with each second's fix as it goes out, None for a
    second without one and once on stop (the gpsd server follows it)."""

    __gsignals__ = {
        "readers-changed": (GObject.SignalFlags.RUN_FIRST, None, (int,)),
        "position": (GObject.SignalFlags.RUN_FIRST, None, (object,)),
    }

    def __init__(self, path, interval_ms=INTERVAL_MS):
        super().__init__()
        self.path = path
        self.interval_ms = interval_ms
        self.fix = None
        self.source = None
        self._last = None       # what went out last second
        self._service = None
        self._timer = 0         # ticks while sending
        self._readers = {}      # connection -> write pending
        self._fed = set()       # readers that got a position

    @property
    def running(self):
        """Sending a position."""
        return self._timer != 0

    @property
    def serving(self):
        """The socket is open (sending or not)."""
        return self._service is not None

    @property
    def readers(self):
        return len(self._readers)

    @property
    def fed_readers(self):
        """Readers that got a position since they connected: after a
        stop GeoClue keeps the last one for the apps that are open."""
        return len(self._fed)

    def start(self, fix):
        """Raises GLib.Error or OSError if the socket cannot be created
        (missing host setup: docs/geoclue.md; see open())."""
        self.fix = fix
        if self.running:
            return
        self.open()
        self._timer = GLib.timeout_add(self.interval_ms, self._on_tick)
        # Apps that stayed open get the position now, not a second later.
        self._broadcast(fix)

    def stop(self):
        """Stops sending; the socket and the readers stay."""
        if not self.running:
            return
        GLib.source_remove(self._timer)
        self._timer = 0
        self._last = None
        self.emit("position", None)
        log.debug("stopped sending")

    def open(self):
        """Creates the socket without sending, so GeoClue finds it when
        it restarts with the NMEA source. A no-op while serving. Raises
        GLib.Error if the socket cannot be created (missing host setup:
        docs/geoclue.md), OSError if a stale socket can't be removed (one
        of another user) or the socket can't be opened to GeoClue (#42)."""
        if self.serving:
            return
        self._remove_stale_socket()
        service = Gio.SocketService()
        service.add_address(Gio.UnixSocketAddress.new(self.path),
                            Gio.SocketType.STREAM,
                            Gio.SocketProtocol.DEFAULT, None)
        # GeoClue runs as its own user and needs write access to connect.
        # Readers only receive; Mirage never reads what they send.
        try:
            os.chmod(self.path, 0o666)
        except OSError:
            # Stopped first, as in close(): a closed listener that is
            # still active keeps the main loop busy.
            service.stop()
            service.close()
            self._remove_stale_socket()
            raise
        service.connect("incoming", self._on_incoming)
        service.start()
        self._service = service
        log.debug("serving on %s", self.path)

    def close(self):
        """Stops sending and closes the socket and every connection."""
        self.stop()
        if not self.serving:
            return
        self._service.stop()
        self._service.close()
        self._service = None
        had_readers = bool(self._readers)
        for connection in list(self._readers):
            connection.close_async(GLib.PRIORITY_DEFAULT, None, None)
        self._readers.clear()
        self._fed.clear()
        self._remove_stale_socket()
        if had_readers:
            self.emit("readers-changed", 0)
        log.debug("closed")

    def _remove_stale_socket(self):
        try:
            if stat.S_ISSOCK(os.lstat(self.path).st_mode):
                os.unlink(self.path)
        except FileNotFoundError:
            pass

    def _on_incoming(self, _service, connection, _source):
        self._readers[connection] = False
        log.debug("reader connected (%d)", self.readers)
        self.emit("readers-changed", self.readers)
        self._watch_close(connection)
        # What went out last; nothing while the signal is lost.
        if self.running and self._last is not None:
            self._send(connection, self._last)
        return True

    def _watch_close(self, connection):
        # A read returns 0 bytes when the reader closes the connection.
        connection.get_input_stream().read_bytes_async(
            256, GLib.PRIORITY_DEFAULT, None, self._on_read, connection)

    def _on_read(self, stream, result, connection):
        try:
            data = stream.read_bytes_finish(result)
        except GLib.Error:
            data = None
        if connection not in self._readers:
            return
        if data is None or data.get_size() == 0:
            self._drop(connection)
        else:
            self._watch_close(connection)

    @staticmethod
    def _encode(fix):
        if fix is None:
            return None
        return GLib.Bytes.new(nmea.sentences(fix).encode("ascii"))

    def _on_tick(self):
        self._broadcast(self.source() if self.source is not None
                        else self.fix)
        return GLib.SOURCE_CONTINUE

    def _broadcast(self, fix):
        data = self._last = self._encode(fix)
        self.emit("position", fix)
        if data is not None:
            for connection in list(self._readers):
                self._send(connection, data)

    def _send(self, connection, data):
        if self._readers.get(connection):
            return              # previous second still pending: skip
        self._readers[connection] = True
        self._fed.add(connection)
        connection.get_output_stream().write_bytes_async(
            data, GLib.PRIORITY_DEFAULT, None, self._on_written, connection)

    def _on_written(self, stream, result, connection):
        try:
            stream.write_bytes_finish(result)
        except GLib.Error as error:
            log.debug("reader gone: %s", error.message)
            self._drop(connection)
            return
        if connection in self._readers:
            self._readers[connection] = False

    def _drop(self, connection):
        if self._readers.pop(connection, None) is None:
            return
        self._fed.discard(connection)
        connection.close_async(GLib.PRIORITY_DEFAULT, None, None)
        log.debug("reader disconnected (%d)", self.readers)
        self.emit("readers-changed", self.readers)
