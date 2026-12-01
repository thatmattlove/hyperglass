"""Check that every UI build-artifact exclude list matches UI_BUILD_ARTIFACTS.

pyproject.toml and .dockerignore cannot import the tuple, so these tests
fail when either file drifts from it.
"""

# Standard Library
import tomllib
from pathlib import Path

# Third Party
import pytest

# Project
from hyperglass.frontend import UI_BUILD_ARTIFACTS, _prepare_ui_build_dir

ROOT = Path(__file__).resolve().parents[3]
DOCKERIGNORE_MARKER = "# UI build artifacts"


def test_hatch_exclude_matches_ui_build_artifacts() -> None:
    """The wheel and the sdist exclude exactly the UI build artifacts."""
    hatch = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["hatch"]["build"]

    assert hatch["exclude"] == list(UI_BUILD_ARTIFACTS)
    for name, target in hatch.get("targets", {}).items():
        assert "exclude" not in target, f"the {name} target overrides the shared exclude list"


def test_dockerignore_matches_ui_build_artifacts() -> None:
    """The container build context excludes the UI build artifacts at any depth."""
    lines = (ROOT / ".dockerignore").read_text().splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(DOCKERIGNORE_MARKER))
    block = []
    for line in lines[start + 1 :]:
        if not line.strip():
            break
        if not line.startswith("#"):
            block.append(line)

    assert block == [f"**/{pattern}" for pattern in UI_BUILD_ARTIFACTS]


def test_prepare_ui_build_dir_ignores_ui_build_artifacts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The runtime copy skips every artifact name, at the top level and nested."""
    names = {
        "node_modules": "node_modules",
        ".next": ".next",
        "out": "out",
        ".env*": ".env.local",
        "hyperglass.json": "hyperglass.json",
        "*.tsbuildinfo": "tsconfig.tsbuildinfo",
    }
    assert set(names) == set(UI_BUILD_ARTIFACTS)

    source = tmp_path / "ui"
    (source / "components").mkdir(parents=True)
    (source / "package.json").write_text("{}")
    for parent in (source, source / "components"):
        for name in names.values():
            (parent / name).write_text("")

    monkeypatch.setattr("hyperglass.frontend.PACKAGE_UI_DIR", source)

    target = _prepare_ui_build_dir(tmp_path / "app")

    copied = sorted(p.relative_to(target).as_posix() for p in target.rglob("*"))
    assert copied == [".npmrc", "components", "package.json"]
