"""Release updates keep deployable image pins and package versions aligned."""

# Standard Library
import os
import sys
import subprocess
import importlib.util
from pathlib import Path

# Third Party
import typer
import pytest

ROOT = Path(__file__).resolve().parents[3]


def version_module():
    spec = importlib.util.spec_from_file_location("release_version", ROOT / "version.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "requested,python_version,release_version",
    [
        ("3.0.0rc3", "3.0.0rc3", "3.0.0-rc.3"),
        ("3.0.0-rc.3", "3.0.0rc3", "3.0.0-rc.3"),
        ("3.0.0", "3.0.0", "3.0.0"),
    ],
)
def test_version_update_includes_all_deployment_pins(
    tmp_path,
    requested,
    python_version,
    release_version,
):
    version = version_module()
    upgrades = []
    for name, source, pattern in version.UPGRADES:
        target = tmp_path / source.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(source.read_text())
        upgrades.append((name, target, pattern))
    version.CONSTANTS = tmp_path / "hyperglass/constants.py"
    version.UPGRADES = upgrades
    version.update_versions(requested)

    # pyproject.toml reads the version from constants.py, so it is not a target.
    assert "pyproject.toml" not in {name for name, _, _ in upgrades}
    assert f'__version__ = "{python_version}"' in version.CONSTANTS.read_text()
    for relative in ("hyperglass/ui/package.json", "docs/package.json"):
        assert f'"version": "{release_version}"' in (tmp_path / relative).read_text()
    compose = (tmp_path / "compose.yaml").read_text()
    guide = (tmp_path / "docs/content/installation/docker.mdx").read_text()
    assert f"ghcr.io/hyperglass-community/hyperglass:{release_version}" in compose
    assert guide.count(f"/hyperglass/v{release_version}/") == 2
    assert f"`v{release_version}`" in guide
    assert f"ghcr.io/hyperglass-community/hyperglass:{release_version}" in guide
    upgrade = (tmp_path / "docs/content/installation/upgrading.mdx").read_text()
    assert f"`v{release_version}`" in upgrade
    # Every release pin moves, including any the previous version left behind.
    pins = version.RELEASE_PIN_PATTERN.findall(compose + guide + upgrade)
    assert pins and set(pins) == {release_version}
    # Reapplying the same version must leave every file unchanged.
    contents = {path: path.read_bytes() for _, path, _ in upgrades}
    version.update_versions(requested)
    assert all(path.read_bytes() == content for path, content in contents.items())


def test_version_bump_regenerates_the_ui_fixture_after_the_versions(monkeypatch):
    version = version_module()
    calls = []
    monkeypatch.setattr(version, "update_versions", lambda new: calls.append(("update", new)))
    monkeypatch.setattr(version, "regenerate_ui_fixture", lambda: calls.append(("fixture",)))
    version.main("3.0.0")
    assert calls == [("update", "3.0.0"), ("fixture",)]


def test_ui_fixture_runs_the_generator_with_this_interpreter(monkeypatch):
    version = version_module()
    commands = []
    paths = []

    def run(command, **kwargs):
        commands.append(command)
        paths.append(kwargs["env"]["PYTHONPATH"].split(os.pathsep)[0])
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(version.subprocess, "run", run)
    version.regenerate_ui_fixture()
    assert commands == [[sys.executable, str(ROOT / ".tests/ui-fixture/generate.py")]]
    # The generator imports hyperglass from this checkout first.
    assert paths == [str(ROOT)]
    assert version.UI_FIXTURE_SCRIPT.is_file()


def test_ui_fixture_failure_names_the_command_to_run(monkeypatch, capsys):
    version = version_module()
    monkeypatch.setattr(
        version.subprocess,
        "run",
        lambda command, **kwargs: subprocess.CompletedProcess(command, 1),
    )
    with pytest.raises(typer.Exit) as exc_info:
        version.regenerate_ui_fixture()
    assert exc_info.value.exit_code == 1
    assert "uv run python .tests/ui-fixture/generate.py" in capsys.readouterr().err
