import configparser
import shlex

from mirage import host_setup


def test_conf_points_geoclue_at_the_socket():
    conf = configparser.ConfigParser()
    conf.read_string(host_setup.CONF)
    assert conf["network-nmea"]["nmea-socket"] == host_setup.SOCKET_PATH
    assert conf["network-nmea"]["enable"] == "true"
    # The modem GPS is a priority source too and would interleave.
    assert conf["modem-gps"]["enable"] == "false"
    assert host_setup.SOCKET_PATH.startswith(host_setup.SOCKET_DIR + "/")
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
