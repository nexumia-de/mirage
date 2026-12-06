"""The version and the toolkit pin stay in step across files."""
import re
from pathlib import Path

from mirage import VERSION

ROOT = Path(__file__).resolve().parents[1]


def test_version_matches_meson():
    meson = (ROOT / "meson.build").read_text()
    assert re.search(r"version: '([^']+)'", meson).group(1) == VERSION


def test_workflows_pin_the_manifest_toolkit():
    manifest = (ROOT / "de.nexumia.Mirage.yml").read_text()
    commit = re.search(r"commit: ([0-9a-f]{40})", manifest).group(1)
    for name in ("flatpak.yml", "release.yml", "update-check.yml"):
        workflow = (ROOT / ".github" / "workflows" / name).read_text()
        assert f"phosh-toolkit/.github/workflows/{name}@{commit}" in workflow
    hooks = (ROOT / ".pre-commit-config.yaml").read_text()
    assert f"rev: {commit}" in hooks


def test_dbus_activatable_with_a_service_file():
    """Phosh reaches the app by its id (notification Stop); the desktop
    file and the installed D-Bus service must agree."""
    import pathlib
    root = pathlib.Path(__file__).resolve().parents[1]
    desktop = (root / "data" / "de.nexumia.Mirage.desktop").read_text()
    assert "DBusActivatable=true\n" in desktop
    service = (root / "data" / "de.nexumia.Mirage.service.in").read_text()
    assert "Name=@APP_ID@\n" in service
    assert "--gapplication-service" in service
