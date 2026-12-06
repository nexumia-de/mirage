import os
import subprocess

import pytest

from mirage import geoclue_mode, host_setup


def test_request_writes_the_mode_once(tmp_path):
    assert geoclue_mode.request(geoclue_mode.MIRAGE, str(tmp_path))
    path = tmp_path / geoclue_mode.MODE_FILE
    assert path.read_text() == "mirage\n"
    # The same mode again does not wake the helper.
    mtime = path.stat().st_mtime_ns
    assert not geoclue_mode.request(geoclue_mode.MIRAGE, str(tmp_path))
    assert path.stat().st_mtime_ns == mtime
    assert geoclue_mode.request(geoclue_mode.GPS, str(tmp_path))
    assert path.read_text() == "gps\n"


def test_request_without_setup_does_nothing(tmp_path):
    missing = tmp_path / "none"
    assert not geoclue_mode.request(geoclue_mode.MIRAGE, str(missing))
    assert not missing.exists()


class Host:
    """The helper run with sh on paths in tmp_path; `restarts` counts
    GeoClue restarts."""

    def __init__(self, tmp_path):
        self.tmp = tmp_path
        self.conf = tmp_path / "conf.d" / "90-mirage.conf"
        self.mode = tmp_path / "mode"
        self.log = tmp_path / "restarts"
        self.script = tmp_path / "helper"
        self.script.write_text(geoclue_mode.helper_script(
            host_setup.conf(), str(self.conf), str(self.mode),
            f"echo x >> {self.log}"))

    def run(self, mode=None, arg="request"):
        if mode is not None:
            self.mode.write_text(mode)
        subprocess.run(["sh", str(self.script), arg], check=True)

    @property
    def restarts(self):
        return len(self.log.read_text().split()) if self.log.exists() else 0


def test_helper_switches_and_restarts_only_on_change(tmp_path):
    host = Host(tmp_path)
    host.run()                          # no mode file: GPS, nothing to do
    assert not host.conf.exists() and host.restarts == 0
    host.run("mirage\n")
    assert host.conf.read_text() == host_setup.conf()
    assert host.restarts == 1
    host.run("mirage\n")                # unchanged: apps keep GeoClue
    assert host.restarts == 1
    host.run("gps\n")
    assert not host.conf.exists() and host.restarts == 2
    host.run("gps\n")
    assert host.restarts == 2


def test_helper_resets_to_gps_at_boot(tmp_path):
    host = Host(tmp_path)
    host.run("mirage\n")
    host.run(arg="boot")
    assert not host.conf.exists() and not host.mode.exists()
    assert host.restarts == 2


@pytest.mark.parametrize("make", ["symlink", "fifo", "text"])
def test_helper_trusts_only_a_regular_file(tmp_path, make):
    host = Host(tmp_path)
    if make == "symlink":
        target = tmp_path / "target"
        target.write_text("mirage\n")
        host.mode.symlink_to(target)
    elif make == "fifo":
        os.mkfifo(host.mode)
    else:
        host.mode.write_text("something else")
    host.run()
    assert not host.conf.exists() and host.restarts == 0


def test_helper_keeps_the_exclusive_option(tmp_path):
    host = Host(tmp_path)
    host.script.write_text(geoclue_mode.helper_script(
        host_setup.conf(exclusive=True), str(host.conf), str(host.mode),
        "true"))
    host.run("mirage\n")
    assert host.conf.read_text() == host_setup.conf(exclusive=True)


def test_units_watch_the_mode_file_and_run_the_helper():
    mode = geoclue_mode.mode_path(host_setup.SOCKET_DIR)
    assert f"PathChanged={mode}\n" in geoclue_mode.path_unit(mode)
    assert f"Unit={geoclue_mode.REQUEST_SERVICE}" in geoclue_mode.path_unit(mode)
    service = geoclue_mode.service_unit()
    assert f"ExecStart={geoclue_mode.HELPER_PATH} %i" in service
    assert "Type=oneshot" in service
    # Before=geoclue.service plus a waiting restart would deadlock.
    assert "Before=" not in service and "After=" not in service
    assert "TimeoutStartSec=" in service
    assert "--no-block try-restart" in host_setup.install_script("u")
    # Root runs the helper: it must not live where the user can write.
    assert not geoclue_mode.HELPER_PATH.startswith(host_setup.SOCKET_DIR)


def test_every_module_is_installed():
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[1]
    meson = (root / "meson.build").read_text()
    for module in sorted((root / "mirage").glob("*.py")):
        assert f"'mirage/{module.name}'" in meson, module.name


def test_setup_installs_the_switch_only_with_systemd(tmp_path):
    install = host_setup.install_script("u")
    systemd, fallback = install.rsplit("\nelse\n", 1)
    assert "if [ -d /run/systemd/system ]; then" in systemd
    assert f"systemctl enable --now {geoclue_mode.PATH_UNIT}" in systemd
    assert f"systemctl enable {geoclue_mode.BOOT_SERVICE}" in systemd
    assert f"cat > {host_setup.CONF_PATH}" in fallback
    remove = host_setup.remove_script()
    assert f"disable --now {geoclue_mode.PATH_UNIT}" in remove
    assert geoclue_mode.HELPER_PATH in remove
    for text in (install, remove):
        path = tmp_path / "s"
        path.write_text(text)
        subprocess.run(["sh", "-n", str(path)], check=True)


def test_setup_writes_the_files_it_installs(tmp_path):
    """Runs the heredocs of the systemd branch with the paths moved into
    tmp_path and systemctl stubbed, then compares the written files."""
    script = geoclue_mode.install_lines(
        host_setup.conf(), host_setup.CONF_PATH,
        geoclue_mode.mode_path(host_setup.SOCKET_DIR),
        host_setup.HELPER_RESTART)
    for path in (os.path.dirname(geoclue_mode.HELPER_PATH),
                 geoclue_mode.UNIT_DIR):
        script = script.replace(path, str(tmp_path) + path)
    (tmp_path / geoclue_mode.UNIT_DIR.lstrip("/")).mkdir(parents=True)
    script = script.replace(f"{tmp_path}{geoclue_mode.HELPER_PATH} request",
                            "true")
    stub = tmp_path / "bin"
    stub.mkdir()
    (stub / "systemctl").write_text("#!/bin/sh\nexit 0\n")
    (stub / "systemctl").chmod(0o755)
    env = dict(os.environ, PATH=f"{stub}:{os.environ['PATH']}")
    subprocess.run(["sh", "-e", "-c", script], check=True, env=env)
    helper = tmp_path / geoclue_mode.HELPER_PATH.lstrip("/")
    assert helper.read_text() == geoclue_mode.helper_script(
        host_setup.conf(), host_setup.CONF_PATH,
        geoclue_mode.mode_path(host_setup.SOCKET_DIR),
        host_setup.HELPER_RESTART)
    assert os.access(helper, os.X_OK)
    units = tmp_path / geoclue_mode.UNIT_DIR.lstrip("/")
    assert (units / geoclue_mode.SERVICE).read_text() == \
        geoclue_mode.service_unit().replace(geoclue_mode.HELPER_PATH,
                                            f"{tmp_path}{geoclue_mode.HELPER_PATH}")
    assert (units / geoclue_mode.PATH_UNIT).exists()
