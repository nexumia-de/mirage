import configparser
import shlex

from mirage import host_setup


def test_conf_points_geoclue_at_the_socket():
    conf = configparser.ConfigParser()
    conf.read_string(host_setup.CONF)
    # Not SOCKET_PATH: the fixture `app` moves it for the whole session.
    assert conf["network-nmea"]["nmea-socket"] \
        == f"{host_setup.SOCKET_DIR}/nmea.sock"
    assert conf["network-nmea"]["enable"] == "true"
    # The modem GPS is a priority source too and would interleave.
    assert conf["modem-gps"]["enable"] == "false"
    assert not host_setup.SOCKET_DIR.startswith(("/home", "/run", "/tmp"))


def test_install_command_is_one_shell_line_writing_the_conf():
    command = host_setup.install_command()
    assert "\n" not in command
    words = shlex.split(command)
    assert words[:2] == ["sudo", "sh"]
    script = words[3]
    assert "-o $USER" in script
    printf = shlex.split(script.split("&&")[2])
    assert printf[0] == "printf"
    assert printf[1].replace("\\n", "\n") == host_setup.CONF
    assert printf[-1] == host_setup.CONF_PATH


def test_state(tmp_path):
    assert host_setup.state(str(tmp_path / "nope")) is host_setup.State.MISSING
    assert host_setup.state(str(tmp_path)) is host_setup.State.READY


def test_scripts_are_valid_shell_and_restart_geoclue(tmp_path):
    import subprocess
    for name, text in (("install", host_setup.install_script("some user")),
                       ("remove", host_setup.remove_script())):
        path = tmp_path / name
        path.write_text(text)
        subprocess.run(["sh", "-n", str(path)], check=True)
        assert host_setup.RESTART in text
    install = host_setup.install_script("some user")
    assert "-o 'some user' /var/lib/mirage" in install
    assert f"<<'EOF'\n{host_setup.CONF}EOF\n" in install
    assert host_setup.CONF_PATH in host_setup.remove_script()


def test_default_owner_is_the_running_user():
    import getpass
    assert f"-o {getpass.getuser()} " in host_setup.install_script()


def test_explain_points_at_the_setup(monkeypatch, tmp_path):
    monkeypatch.setattr(host_setup, "SOCKET_DIR", str(tmp_path / "none"))
    assert "Host Setup" in host_setup.explain(OSError("x"))
    monkeypatch.setattr(host_setup, "SOCKET_DIR", str(tmp_path))
    assert host_setup.explain(OSError("disk full")) == "disk full"
    # #42: a stale socket of another user, as os.unlink raises it.
    error = PermissionError(13, "Permission denied", str(tmp_path / "nmea.sock"))
    assert host_setup.explain(error) == \
        "Can't create the location socket: Permission denied"


def test_exclusive_turns_off_the_other_sources():
    conf = configparser.ConfigParser()
    conf.read_string(host_setup.conf(exclusive=True))
    for section in ("ip", "wifi", "3g", "cdma", "static-source",
                    "modem-gps"):
        assert conf[section]["enable"] == "false"
    assert conf["network-nmea"]["enable"] == "true"
    assert "[ip]" not in host_setup.install_script("u")
    assert "[ip]" in host_setup.install_script("u", exclusive=True)
    assert "[ip]" in host_setup.install_command(exclusive=True)
