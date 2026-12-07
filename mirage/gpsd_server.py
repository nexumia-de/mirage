"""A gpsd stand-in on localhost: apps that read gpsd connect to TCP
port 2947 and get the position Mirage sends GeoClue, once a second
(docs/gpsd.md). The protocol is in `gpsd`; this file only serves it.
Loopback only, never another host. GLib and Gio only, no GTK."""
import logging

from gi.repository import Gio, GLib, GObject

from mirage import gpsd

log = logging.getLogger("mirage.gpsd")

# Replies queued for a client that does not read; then it is dropped.
MAX_PENDING = 64


class _Client:
    def __init__(self, connection):
        self.connection = connection
        self.session = gpsd.Session()
        self.pending = []       # GLib.Bytes not yet written
        self.report = None      # latest report waiting for a write
        self.writing = False


class GpsdServer(GObject.Object):
    """`open()` listens on 127.0.0.1 and ::1 (if the host has IPv6);
    `report(fix)` sends each watching client this second's position,
    None for none (stopped or signal lost); `close()` ends everything.
    `clients-changed(n)` when an app connects or leaves."""

    __gsignals__ = {
        "clients-changed": (GObject.SignalFlags.RUN_FIRST, None, (int,)),
    }

    def __init__(self, port=gpsd.PORT):
        super().__init__()
        self.port = port        # 0: any free port (tests); set by open()
        self.fix = None
        self._services = []     # one per address family
        self._clients = {}      # connection -> _Client

    @property
    def serving(self):
        return bool(self._services)

    @property
    def clients(self):
        return len(self._clients)

    def open(self):
        """A no-op while serving. Raises GLib.Error if the IPv4 port is
        taken (a real gpsd, or another Mirage)."""
        if self.serving:
            return
        self.port = self._listen(Gio.SocketFamily.IPV4, self.port)
        try:
            self._listen(Gio.SocketFamily.IPV6, self.port)
        except GLib.Error as error:
            # No IPv6 on the host: clients fall back to 127.0.0.1.
            log.debug("no IPv6 loopback: %s", error.message)
        log.debug("gpsd on port %d", self.port)

    def _listen(self, family, port):
        # One service per family: with 127.0.0.1 and ::1 in one
        # GSocketService, IPv4 clients were never accepted (GLib 2.84).
        service = Gio.SocketService()
        address = Gio.InetSocketAddress.new(
            Gio.InetAddress.new_loopback(family), port)
        try:
            _ok, effective = service.add_address(
                address, Gio.SocketType.STREAM, Gio.SocketProtocol.TCP, None)
        except GLib.Error:
            service.close()
            raise
        service.connect("incoming", self._on_incoming)
        service.start()
        self._services.append(service)
        return effective.get_port()

    def close(self):
        if not self.serving:
            return
        for service in self._services:
            service.stop()
            service.close()
        self._services = []
        self.fix = None
        had_clients = bool(self._clients)
        for connection in list(self._clients):
            connection.close_async(GLib.PRIORITY_DEFAULT, None, None)
        self._clients.clear()
        if had_clients:
            self.emit("clients-changed", 0)
        log.debug("gpsd closed")

    def report(self, fix):
        self.fix = fix
        for client in list(self._clients.values()):
            text = client.session.report(fix)
            if not text:
                continue
            if client.writing:
                # Still writing: only the latest second goes out next,
                # so the "no fix" of a stop is never lost.
                client.report = text
            else:
                self._queue(client, text)

    def _on_incoming(self, _service, connection, _source):
        client = self._clients[connection] = _Client(connection)
        log.debug("gpsd client connected (%d)", self.clients)
        self.emit("clients-changed", self.clients)
        self._queue(client, client.session.greeting())
        self._read(client)
        return True

    def _read(self, client):
        client.connection.get_input_stream().read_bytes_async(
            1024, GLib.PRIORITY_DEFAULT, None, self._on_read, client)

    def _on_read(self, stream, result, client):
        try:
            data = stream.read_bytes_finish(result)
        except GLib.Error:
            data = None
        if client.connection not in self._clients:
            return
        if data is None or data.get_size() == 0:
            self._drop(client)
            return
        text = data.get_data().decode("utf-8", errors="replace")
        replies = client.session.feed(text, self.fix)
        if replies:
            self._queue(client, replies)
        if client.connection in self._clients:
            self._read(client)

    def _queue(self, client, text):
        if len(client.pending) >= MAX_PENDING:
            log.debug("gpsd client does not read")
            self._drop(client)
            return
        client.pending.append(GLib.Bytes.new(text.encode("utf-8")))
        if not client.writing:
            self._write_next(client)

    def _write_next(self, client):
        if not client.pending and client.report is not None:
            client.pending.append(GLib.Bytes.new(client.report.encode()))
            client.report = None
        if not client.pending:
            client.writing = False
            return
        client.writing = True
        client.connection.get_output_stream().write_bytes_async(
            client.pending[0], GLib.PRIORITY_DEFAULT, None,
            self._on_written, client)

    def _on_written(self, stream, result, client):
        try:
            written = stream.write_bytes_finish(result)
        except GLib.Error as error:
            log.debug("gpsd client gone: %s", error.message)
            self._drop(client)
            return
        if client.connection not in self._clients:
            return
        data = client.pending[0]
        if written < data.get_size():
            # A short write: the rest goes first next time.
            client.pending[0] = GLib.Bytes.new(data.get_data()[written:])
        else:
            client.pending.pop(0)
        self._write_next(client)

    def _drop(self, client):
        if self._clients.pop(client.connection, None) is None:
            return
        client.pending.clear()
        client.connection.close_async(GLib.PRIORITY_DEFAULT, None, None)
        log.debug("gpsd client disconnected (%d)", self.clients)
        self.emit("clients-changed", self.clients)
