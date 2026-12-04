"""The version is written once in constants.py, and every remaining copy agrees with it (#745)."""

# The release pins in compose.yaml, docker.mdx and upgrading.mdx are not checked here:
# they name the published release users should pull, not this commit's version.

# Standard Library
import json
import tomllib
import importlib.util
from pathlib import Path

# Project
from hyperglass.constants import __version__

ROOT = Path(__file__).resolve().parents[3]


def version_module():
    spec = importlib.util.spec_from_file_location("version_agreement", ROOT / "version.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_pyproject_reads_the_version_from_constants():
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
    assert "version" not in pyproject["project"]
    assert pyproject["project"]["dynamic"] == ["version"]
    assert pyproject["tool"]["hatch"]["version"]["path"] == "hyperglass/constants.py"


def test_uv_lock_does_not_record_the_project_version():
    lock = tomllib.loads((ROOT / "uv.lock").read_text())
    (project,) = (package for package in lock["package"] if package["name"] == "hyperglass")
    assert "version" not in project


def test_package_json_versions_match_constants():
    expected = version_module().release_form(__version__)
    for relative in ("hyperglass/ui/package.json", "docs/package.json"):
        assert json.loads((ROOT / relative).read_text())["version"] == expected, relative


def test_ui_fixture_matches_constants():
    fixture = json.loads((ROOT / "hyperglass/ui/__tests__/fixtures/config.json").read_text())
    assert fixture["version"] == __version__
    assert f"version {__version__}." in fixture["content"]["credit"]
