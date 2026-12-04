"""CI tests the Python version the Docker image runs (#457)."""

# Standard Library
import re
from pathlib import Path

# Third Party
import yaml

ROOT = Path(__file__).resolve().parents[3]


def image_python_version():
    versions = re.findall(
        r"^FROM python:(\d+\.\d+)\S*", (ROOT / "Dockerfile").read_text(), re.MULTILINE
    )
    assert len(versions) == 1, (
        f"Expected one FROM python:<version> in the Dockerfile, found {versions}"
    )
    return versions[0]


def backend_python_versions():
    workflow = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())
    matrix = workflow["jobs"]["backend"]["strategy"]["matrix"]["include"]
    return [entry["python-version"] for entry in matrix]


def test_backend_tests_run_the_image_python_version():
    assert image_python_version() in backend_python_versions()
