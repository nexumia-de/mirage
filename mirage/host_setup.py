"""The one-time setup on the host that lets GeoClue read Mirage's
socket: a directory both can reach and a GeoClue drop-in pointing at
the socket in it. Mirage cannot do this from the sandbox; it shows the
commands and checks the directory. Why this way: docs/decisions/
geoclue-nmea-socket.md. No GTK."""
import os
from enum import Enum

# Outside /home (GeoClue's systemd unit has ProtectHome=true) and not
# reserved by Flatpak; persistent, so no boot-time setup is needed.
SOCKET_DIR = "/var/lib/mirage"
SOCKET_PATH = f"{SOCKET_DIR}/nmea.sock"
# conf.d files are read in name order after geoclue.conf (GeoClue
# 2.7.0+); 90- wins over a distribution's own nmea-socket setting.
CONF_PATH = "/etc/geoclue/conf.d/90-mirage.conf"

CONF = f"""\
[network-nmea]
enable=true
nmea-socket={SOCKET_PATH}
[modem-gps]
enable=false
"""


class State(Enum):
    READY = "ready"
    MISSING = "missing"          # no directory: setup not run
    NOT_WRITABLE = "not-writable"  # directory of another user


def state(directory=None):
    directory = directory or SOCKET_DIR
    if not os.path.isdir(directory):
        return State.MISSING
    if not os.access(directory, os.W_OK | os.X_OK):
        return State.NOT_WRITABLE
    return State.READY


def install_command():
    """One shell line for a terminal on the phone. `$USER` is expanded
    by the user's shell before sudo, so the directory is theirs."""
    conf = CONF.replace("\n", "\\n")
    return (f'sudo sh -c "install -d -m 0755 -o $USER {SOCKET_DIR}'
            f' && mkdir -p {os.path.dirname(CONF_PATH)}'
            f" && printf '{conf}' > {CONF_PATH}\"")


def remove_command():
    return (f'sudo sh -c "rm -f {CONF_PATH} {SOCKET_PATH}'
            f' && rmdir {SOCKET_DIR}"')
