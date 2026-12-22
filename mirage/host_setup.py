"""The one-time setup on the host that lets GeoClue read Mirage's
socket: a directory both can reach and a GeoClue drop-in pointing at
the socket in it. Mirage cannot do this from the sandbox; it shows the
commands and checks the directory. Why this way: docs/decisions/
geoclue-nmea-socket.md. No GTK."""
import getpass
import os
import shlex
from enum import Enum

from mirage import geoclue_mode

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
# Optional: also turn off the sources that would report the real area
# before the first simulated fix. Seen on the owner's phone: GeoClue
# first handed out a cached IP location (25 km) before Mirage's fix.
EXCLUSIVE = """\
[ip]
enable=false
[wifi]
enable=false
[3g]
enable=false
[cdma]
enable=false
[static-source]
enable=false
"""


def conf(exclusive=False):
    return CONF + (EXCLUSIVE if exclusive else "")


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


# GeoClue reads its configuration only at start. systemd restarts it
# (verified on the FP6 with Nura, 2026-12-04); elsewhere it is D-Bus
# activated and starts again with the next app that asks.
RESTART = "systemctl try-restart geoclue 2>/dev/null || pkill -x geoclue || true"
# The mode helper runs inside a systemd job: it only queues the restart
# (waiting for it from inside a job can block on job ordering).
HELPER_RESTART = ("systemctl --no-block try-restart geoclue 2>/dev/null"
                  " || pkill -x geoclue || true")

# Typing a long line on a phone keyboard is hard: the setup page saves
# these scripts, and the user types only `sudo sh <file>`.
INSTALL_FILE = "mirage-setup.sh"
REMOVE_FILE = "mirage-undo.sh"


def user_name():
    return getpass.getuser()


def install_script(user=None, exclusive=False):
    """With systemd, GeoClue takes the simulated position only while the
    app is open (geoclue_mode); without, the drop-in stays until undone."""
    user = user or user_name()
    mode_file = geoclue_mode.mode_path(SOCKET_DIR)
    switch = geoclue_mode.install_lines(conf(exclusive), CONF_PATH,
                                        mode_file, HELPER_RESTART)
    return f"""\
#!/bin/sh
# Location Simulator: let GeoClue read the simulated position.
# Run once as root: sudo sh {INSTALL_FILE}
set -e
install -d -m 0755 -o {shlex.quote(user)} {SOCKET_DIR}
if [ -d /run/systemd/system ]; then
{switch}else
mkdir -p {os.path.dirname(CONF_PATH)}
cat > {CONF_PATH} <<'EOF'
{conf(exclusive)}EOF
{RESTART}
fi
echo "Done. Restart Location Simulator."
"""


def remove_script():
    return f"""\
#!/bin/sh
# Location Simulator: give GeoClue the phone's own GPS back.
# Run as root: sudo sh {REMOVE_FILE}
if [ -d /run/systemd/system ]; then
{geoclue_mode.remove_lines()}fi
rm -f {CONF_PATH} {SOCKET_PATH} {geoclue_mode.mode_path(SOCKET_DIR)}
rmdir {SOCKET_DIR} 2>/dev/null || true
{RESTART}
echo "Done."
"""


def explain(error):
    """A message for a failed start (a GLib.Error or an OSError): the
    setup if that is the cause, else why the socket failed (#42)."""
    if state() is not State.READY:
        return ("The host setup is missing; open Host Setup in the main "
                "menu")
    if isinstance(error, OSError) and error.strerror:
        return f"Can't create the location socket: {error.strerror}"
    return getattr(error, "message", None) or str(error)


def install_command(exclusive=False):
    """A shorter setup as one shell line, for a terminal with a
    clipboard: the drop-in only, so the phone's GPS stays off until
    undone (no switching back while the app is closed)."""
    text = conf(exclusive).replace("\n", "\\n")
    return (f'sudo sh -c "install -d -m 0755 -o $USER {SOCKET_DIR}'
            f' && mkdir -p {os.path.dirname(CONF_PATH)}'
            f" && printf '{text}' > {CONF_PATH}"
            f' && ({RESTART})"')


def remove_command():
    return (f'sudo sh -c "rm -f {CONF_PATH} {SOCKET_PATH}'
            f' {geoclue_mode.mode_path(SOCKET_DIR)}'
            f' && rmdir {SOCKET_DIR}; {RESTART}"')
