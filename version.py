#!/usr/bin/env python3
"""Manage hyperglass version across multiple files."""

# Standard Library
import os
import re
import sys
import subprocess
from typing import Tuple, Union, Pattern
from pathlib import Path

# Third Party
import typer

PACKAGE_JSON = Path(__file__).parent / "hyperglass" / "ui" / "package.json"
PACKAGE_JSON_PATTERN = re.compile(r"\s+\"version\"\:\s\"(.+)\"\,$")
DOCS_PACKAGE_JSON = Path(__file__).parent / "docs" / "package.json"

# The one place the Python version is written. pyproject.toml reads it through
# [tool.hatch.version], and uv.lock does not record it (#745).
CONSTANTS = Path(__file__).parent / "hyperglass" / "constants.py"
CONSTANT_PATTERN = re.compile(r"^__version__\s\=\s\"(.+)\"$")

COMPOSE = Path(__file__).parent / "compose.yaml"
DOCKER_GUIDE = Path(__file__).parent / "docs/content/installation/docker.mdx"
UPGRADE_GUIDE = Path(__file__).parent / "docs/content/installation/upgrading.mdx"
# The version forms here must match the exclude-tags pattern in
# .github/workflows/image-cleanup.yml, which keeps released images.
RELEASE_PIN_PATTERN = re.compile(
    r"(?:ghcr\.io/hyperglass-community/hyperglass:|"
    r"githubusercontent\.com/hyperglass-community/hyperglass/v|`v)"
    r"(\d+\.\d+\.\d+(?:-(?:alpha|beta|rc)\.\d+)?)"
)

# The UI test fixture embeds the version, so a bump must regenerate it.
UI_FIXTURE_SCRIPT = Path(__file__).parent / ".tests" / "ui-fixture" / "generate.py"

UPGRADES = (
    ("package.json", PACKAGE_JSON, PACKAGE_JSON_PATTERN),
    ("docs/package.json", DOCS_PACKAGE_JSON, PACKAGE_JSON_PATTERN),
    ("constants.py", CONSTANTS, CONSTANT_PATTERN),
    ("compose.yaml", COMPOSE, RELEASE_PIN_PATTERN),
    ("docker.mdx", DOCKER_GUIDE, RELEASE_PIN_PATTERN),
    ("upgrading.mdx", UPGRADE_GUIDE, RELEASE_PIN_PATTERN),
)

cli = typer.Typer(name="version", no_args_is_help=True)


class Version:
    """Upgrade a file's version from one version to another."""

    new_version: Union[str, int]
    file: Path
    line_pattern: Pattern[str]
    old_version: Union[None, str, int] = None
    _did_check: bool = False
    _did_update: bool = False

    def __init__(
        self,
        *,
        name: str,
        new_version: Union[str, int],
        line_pattern: Union[Pattern, str],
        file: Union[Path, str],
    ) -> None:
        """Initialize version manager."""

        self.name = name
        self.new_version = new_version

        if isinstance(file, Path):
            self.file = file
        elif isinstance(file, str):
            self.file = Path(file)
        else:
            raise TypeError(f"'{repr(file)}' must be a string or Path object")

        if isinstance(line_pattern, Pattern):
            self.line_pattern = line_pattern
        elif isinstance(line_pattern, str):
            self.line_pattern = re.compile(line_pattern)
        else:
            raise TypeError(f"'{repr(line_pattern)}' is not a supported pattern")

    def __enter__(self) -> "Version":
        """Exit context manager for 0.01% better DX."""
        return self

    def __exit__(self, *args, **kwargs) -> None:
        """Exit context manager for 0.01% better DX."""
        pass

    def __str__(self) -> str:
        """Represent the state and/or action taken."""
        if self._did_update:
            old, new = self.upgrade_path
            return f"Upgraded {self.name} from {old} → {new}"
        if self._did_check:
            return f"No update required for {self.name} from version {self.old_version}"

        return f"{self.name} has not been checked"

    def upgrade(self) -> None:
        """Find a matching current version and upgrade it to the new version."""
        with self.file.open("r+") as file:
            found_match = False
            lines = file.readlines()
            self._did_check = True

            for idx, line in enumerate(lines):
                for match in reversed(list(self.line_pattern.finditer(line))):
                    old_version = match.group(1).strip()
                    try:
                        old_version = int(old_version)
                    except ValueError:
                        # Old version can't be converted to an integer, which is fine.
                        pass
                    self.old_version = old_version

                    if self.old_version != self.new_version:
                        start, end = match.span(1)
                        lines[idx] = lines[idx][:start] + str(self.new_version) + lines[idx][end:]
                        found_match = True

            if self.old_version is None:
                raise ValueError(f"Version pattern did not match {self.name}")

            if found_match:
                file.seek(0)
                file.writelines(lines)
                file.truncate()
                self._did_update = True

    @property
    def upgrade_path(self) -> Tuple[Union[str, int], Union[str, int]]:
        """Get the old and new versions."""
        return (self.old_version, self.new_version)


def release_form(version: str) -> str:
    """Convert a version to the SemVer form that npm, container tags and releases use."""
    # Python uses PEP 440; npm versions and container tags use SemVer.
    # Third Party
    from packaging.version import Version as PackageVersion

    parsed = PackageVersion(version)
    release_version = parsed.base_version
    if parsed.pre is not None:
        label, number = parsed.pre
        labels = {"a": "alpha", "b": "beta", "rc": "rc"}
        release_version += f"-{labels[label]}.{number}"
    return release_version


def update_versions(new_version: str) -> None:
    """Update hyperglass version in all package files."""
    # Third Party
    from packaging.version import Version as PackageVersion

    parsed = PackageVersion(new_version)
    release_version = release_form(new_version)
    for name, file, pattern in UPGRADES:
        with Version(
            name=name,
            file=file,
            line_pattern=pattern,
            new_version=str(parsed) if file == CONSTANTS else release_version,
        ) as version:
            version.upgrade()
            typer.echo(str(version))


def regenerate_ui_fixture() -> None:
    """Regenerate the UI test fixture, which embeds the version, with this interpreter."""
    root = Path(__file__).parent
    script = UI_FIXTURE_SCRIPT.relative_to(root)
    # Import hyperglass from this checkout, even when the interpreter's environment
    # has another checkout installed, so the fixture gets this checkout's version.
    env = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join(filter(None, (str(root), os.environ.get("PYTHONPATH")))),
    }
    # The command is this interpreter and a fixed script in the repository.
    result = subprocess.run([sys.executable, str(UI_FIXTURE_SCRIPT)], check=False, env=env)  # noqa: S603
    if result.returncode != 0:
        # The script imports hyperglass, so it needs the project's environment.
        typer.echo(
            f"The versions were updated, but {script} failed, so the UI test fixture "
            "still has the old version. Install the project's development dependencies "
            f"with 'uv sync' and run 'uv run python {script}'.",
            err=True,
        )
        raise typer.Exit(result.returncode)


def main(new_version: str) -> None:
    """Update hyperglass version in all package files and regenerate the UI test fixture."""
    update_versions(new_version)
    regenerate_ui_fixture()


if __name__ == "__main__":
    typer.run(main)
