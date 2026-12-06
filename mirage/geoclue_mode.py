"""Which position GeoClue uses: Mirage's socket while the app is open,
the phone's own GPS otherwise (docs/decisions/geoclue-mode-switch.md).
The sandbox cannot change GeoClue's configuration or restart it, so the
app only writes the wanted mode into a file next to its socket; a
systemd path unit installed by the host setup runs a root helper that
writes or removes the GeoClue drop-in and restarts GeoClue when the
drop-in changes. This module writes that file and the text of the
helper and the units. No GTK."""
import os

MIRAGE = "mirage"
GPS = "gps"
MODE_FILE = "mode"

HELPER_PATH = "/usr/local/libexec/mirage-geoclue-mode"
UNIT_DIR = "/etc/systemd/system"
PATH_UNIT = "mirage-geoclue.path"
SERVICE = "mirage-geoclue@.service"
# Run at every boot: a mode left by a crashed app is reset to the GPS.
BOOT_SERVICE = "mirage-geoclue@boot.service"
REQUEST_SERVICE = "mirage-geoclue@request.service"


def mode_path(socket_dir):
    return os.path.join(socket_dir, MODE_FILE)


def request(mode, socket_dir):
    """Asks the host for `mode`. Does nothing without the setup
    directory (setup not run) or if the mode is already asked for, so
    the helper is not woken for nothing. Returns True if written."""
    if not os.path.isdir(socket_dir):
        return False
    path = mode_path(socket_dir)
    try:
        with open(path, encoding="utf-8") as file:
            if file.read().strip() == mode:
                return False
    except OSError:
        pass
    try:
        with open(path, "w", encoding="utf-8") as file:
            file.write(mode + "\n")
    except OSError:
        return False            # e.g. the directory of another user
    return True


def helper_script(conf, conf_path, mode_file, restart):
    """The root helper. Argument `boot` resets the mode to the GPS;
    otherwise only a regular file starting with `mirage` turns the
    simulated position on, anything else (no file, a symlink, a FIFO,
    other text) means the GPS. GeoClue restarts only if the drop-in
    changed, as a restart drops the apps that are open."""
    if "'" in conf:
        raise ValueError("the drop-in must not contain single quotes")
    conf_dir = os.path.dirname(conf_path)
    return f"""\
#!/bin/sh
# Location Simulator: GeoClue takes the simulated position while the app
# is open, the phone's own GPS otherwise. Started by {PATH_UNIT}.
f={mode_file}
mode={GPS}
if [ "$1" = boot ]; then
    rm -f "$f"
elif [ -f "$f" ] && [ ! -L "$f" ] && [ "$(head -c {len(MIRAGE)} "$f")" = {MIRAGE} ]; then
    mode={MIRAGE}
fi
if [ "$mode" = {MIRAGE} ]; then
    new='{conf.rstrip(chr(10))}'
    [ "$(cat {conf_path} 2>/dev/null)" = "$new" ] && exit 0
    mkdir -p {conf_dir}
    printf '%s\\n' "$new" > {conf_path}
else
    [ -e {conf_path} ] || exit 0
    rm -f {conf_path}
fi
{restart}
"""


def path_unit(mode_file):
    return f"""\
[Unit]
Description=Location Simulator: watch which position GeoClue should use

[Path]
PathChanged={mode_file}
Unit={REQUEST_SERVICE}

[Install]
WantedBy=paths.target
"""


def service_unit():
    """No ordering against geoclue.service: the helper restarts GeoClue,
    and with `Before=` that restart would wait for the helper to finish
    while the helper waits for the restart. The timeout covers a mode
    file swapped for a FIFO between the helper's check and its read."""
    return f"""\
[Unit]
Description=Location Simulator: switch GeoClue's position source (%i)

[Service]
Type=oneshot
ExecStart={HELPER_PATH} %i
TimeoutStartSec=30

[Install]
WantedBy=multi-user.target
"""


def install_lines(conf, conf_path, mode_file, restart):
    """Shell lines for the setup script (run as root on systemd)."""
    return f"""\
mkdir -p {os.path.dirname(HELPER_PATH)}
cat > {HELPER_PATH} <<'MIRAGE_HELPER'
{helper_script(conf, conf_path, mode_file, restart)}MIRAGE_HELPER
chmod 0755 {HELPER_PATH}
cat > {UNIT_DIR}/{PATH_UNIT} <<'MIRAGE_UNIT'
{path_unit(mode_file)}MIRAGE_UNIT
cat > {UNIT_DIR}/{SERVICE} <<'MIRAGE_UNIT'
{service_unit()}MIRAGE_UNIT
systemctl daemon-reload
systemctl enable {BOOT_SERVICE}
systemctl enable --now {PATH_UNIT}
{HELPER_PATH} request
"""


def remove_lines():
    """Shell lines for the undo script (run as root on systemd)."""
    return f"""\
systemctl disable --now {PATH_UNIT} {BOOT_SERVICE} 2>/dev/null
rm -f {UNIT_DIR}/{PATH_UNIT} {UNIT_DIR}/{SERVICE} {HELPER_PATH}
systemctl daemon-reload
"""
