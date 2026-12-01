"""Tests for the packaged UI build workspace."""

# Standard Library
import os
import time
import signal
import asyncio
from pathlib import Path

# Third Party
import pytest
from pydantic import ValidationError

# Project
from hyperglass.frontend import (
    PACKAGE_PNPM_STORE,
    build_ui,
    node_initial,
    build_frontend,
    _run_ui_command,
    generate_favicons,
    _ui_subprocess_env,
    get_ui_build_timeout,
    _prepare_ui_build_dir,
    _read_ui_export_version,
    _ui_export_matches_version,
)
from hyperglass.settings import Settings
from hyperglass.models.system import HyperglassSettings


def test_prepare_ui_build_dir_reuses_packaged_dependencies(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Reuse dependencies bundled in the container rather than copying them."""
    package_ui = tmp_path / "package-ui"
    package_ui.mkdir()
    (package_ui / "package.json").write_text("{}")
    (package_ui / "node_modules").mkdir()
    (package_ui / "node_modules" / "dependency").mkdir()
    monkeypatch.setattr("hyperglass.frontend.PACKAGE_UI_DIR", package_ui)

    ui_dir = _prepare_ui_build_dir(tmp_path / "app")

    assert ui_dir == tmp_path / "app" / ".ui"
    assert (ui_dir / "package.json").exists()
    assert (ui_dir / "node_modules").is_symlink()
    assert (ui_dir / "node_modules").resolve() == package_ui / "node_modules"
    assert not (ui_dir / ".next").exists()
    assert not (ui_dir / "out").exists()
    assert not (ui_dir / "hyperglass.json").exists()
    assert (ui_dir / ".npmrc").read_text() == f"store-dir={PACKAGE_PNPM_STORE}\n"


def test_ui_subprocess_env_pins_pnpm_store() -> None:
    """UI subprocesses must use the packaged pnpm store, not app_path."""
    env = _ui_subprocess_env()
    assert env["PNPM_CONFIG_STORE_DIR"] == str(PACKAGE_PNPM_STORE)


def test_read_ui_export_version_from_index_html(tmp_path: Path) -> None:
    """Read the exported UI version from the hyperglass-version meta tag."""
    ui_dir = tmp_path / "static" / "ui"
    ui_dir.mkdir(parents=True)
    (ui_dir / "index.html").write_text(
        '<meta name="hyperglass-version" content="3.1.0" />',
        encoding="utf-8",
    )

    assert _read_ui_export_version(tmp_path) == "3.1.0"


def test_ui_export_matches_version_rejects_stale_export(tmp_path: Path) -> None:
    """A persisted export from an older release must not suppress rebuilds."""
    ui_dir = tmp_path / "static" / "ui"
    ui_dir.mkdir(parents=True)
    (ui_dir / "index.html").write_text(
        '<meta name="hyperglass-version" content="3.1.0" />',
        encoding="utf-8",
    )

    assert _ui_export_matches_version(tmp_path, "3.2.2") is False
    assert _ui_export_matches_version(tmp_path, "3.1.0") is True


@pytest.mark.parametrize("index_html", (None, "<html></html>"))
def test_ui_export_matches_version_rejects_incomplete_export(
    tmp_path: Path, index_html: str | None
) -> None:
    """An incomplete export must not suppress a required rebuild."""
    ui_dir = tmp_path / "static" / "ui"
    ui_dir.mkdir(parents=True)
    if index_html is not None:
        (ui_dir / "index.html").write_text(index_html, encoding="utf-8")

    assert _ui_export_matches_version(tmp_path, "3.2.2") is False


def test_generate_favicons_from_svg(tmp_path: Path) -> None:
    """Generate the complete favicon set from the built-in SVG icon."""
    pytest.importorskip("cairosvg")
    source = Path(__file__).parents[2] / "images" / "hyperglass-icon.svg"
    output = tmp_path / "favicons"

    formats = generate_favicons(source, output)

    assert len(formats) == 21
    assert (output / "favicon-64x64.ico").exists()
    assert (output / "favicon-196x196.png").exists()


def test_failed_build_does_not_record_build_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A failed build must not make a stale export appear current."""
    package_ui = tmp_path / "package-ui"
    package_ui.mkdir()
    (package_ui / "package.json").write_text("{}")
    (package_ui / "node_modules").mkdir()
    monkeypatch.setattr("hyperglass.frontend.PACKAGE_UI_DIR", package_ui)

    app_path = tmp_path / "app"
    (app_path / "static" / "ui").mkdir(parents=True)
    (app_path / "static" / "images" / "favicons").mkdir(parents=True)
    dot_env_file = app_path / ".ui" / ".env"
    dot_env_file.parent.mkdir()
    dot_env_file.write_text("HYPERGLASS_BUILD_ID=old-build")

    class Logo:
        favicon = package_ui / "favicon.svg"

    class Web:
        logo = Logo()
        custom_javascript = None
        custom_html = None
        opengraph = type("OpenGraph", (), {"image": package_ui / "opengraph.png"})()
        theme = type(
            "Theme",
            (),
            {
                "colors": type("Colors", (), {"black": "#000000"})(),
                "fonts": type(
                    "Fonts", (), {"body": "Nunito", "mono": "Fira Code", "download": False}
                )(),
            },
        )()

    class Params:
        web = Web()

        def export_json(self, by_alias: bool) -> str:
            return "{}"

        def export_dict(self) -> dict:
            return {}

    async def fail_build(*args, **kwargs):
        raise RuntimeError("build failed")

    async def skip_node_initial(*args, **kwargs):
        return ""

    monkeypatch.setattr("hyperglass.frontend.build_ui", fail_build)
    monkeypatch.setattr("hyperglass.frontend.node_initial", skip_node_initial)
    monkeypatch.setattr("hyperglass.frontend.generate_favicons", lambda *args: ())
    monkeypatch.setattr("hyperglass.frontend.self_host_fonts", lambda *args: False)

    with pytest.raises(RuntimeError, match="build failed"):
        asyncio.run(
            build_frontend(
                dev_mode=False,
                dev_url="http://localhost/",
                prod_url="/api/",
                params=Params(),
                app_path=app_path,
            )
        )

    assert "HYPERGLASS_BUILD_ID" not in dot_env_file.read_text()


def test_node_initial_returns_command_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Return the `pnpm install` output unchanged, not one character per line."""

    class Proc:
        returncode = 0

        async def communicate(self):
            return b"Lockfile is up to date\nDone in 1s\n", b""

        async def wait(self):
            return 0

    async def create_subprocess_shell(*args, **kwargs):
        return Proc()

    monkeypatch.setattr(asyncio, "create_subprocess_shell", create_subprocess_shell)

    result = asyncio.run(node_initial(ui_path=tmp_path))

    assert result == "Lockfile is up to date\nDone in 1s"


def _custom_files_params(custom_javascript: Path):
    """Build a minimal UIParameters stand-in with a custom JavaScript file."""

    class Web:
        logo = type("Logo", (), {"favicon": custom_javascript})()
        opengraph = type("OpenGraph", (), {"image": custom_javascript})()
        theme = type(
            "Theme",
            (),
            {
                "colors": type("Colors", (), {"black": "#000000"})(),
                "fonts": type(
                    "Fonts", (), {"body": "Nunito", "mono": "Fira Code", "download": False}
                )(),
            },
        )()
        custom_html = None

    Web.custom_javascript = custom_javascript

    class Params:
        web = Web()

        def export_json(self, by_alias: bool) -> str:
            return "{}"

        def export_dict(self) -> dict:
            return {"web": {"custom_javascript": str(custom_javascript)}}

    return Params()


def test_custom_files_written_before_build_and_change_build_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Custom files must exist for the first build, and editing them must rebuild (#440)."""
    # Project
    from hyperglass.constants import __version__

    package_ui = tmp_path / "package-ui"
    package_ui.mkdir()
    (package_ui / "package.json").write_text("{}")
    (package_ui / "node_modules").mkdir()
    monkeypatch.setattr("hyperglass.frontend.PACKAGE_UI_DIR", package_ui)

    app_path = tmp_path / "app"
    (app_path / "static" / "images" / "favicons").mkdir(parents=True)
    custom_js = tmp_path / "custom.js"
    custom_js.write_text("console.log('first');")

    seen = []

    async def fake_build_ui(app_path: Path, ui_path: Path) -> str:
        seen.append((ui_path / "custom.js").read_text())
        export = app_path / "static" / "ui"
        export.mkdir(parents=True, exist_ok=True)
        (export / "index.html").write_text(
            f'<meta name="hyperglass-version" content="{__version__}" />'
        )
        return "built"

    monkeypatch.setattr("hyperglass.frontend.build_ui", fake_build_ui)
    monkeypatch.setattr("hyperglass.frontend.generate_favicons", lambda *args: ())
    monkeypatch.setattr("hyperglass.frontend.self_host_fonts", lambda *args: True)
    monkeypatch.setattr("hyperglass.frontend.migrate_images", lambda *args: True)
    monkeypatch.setattr("hyperglass.frontend.generate_opengraph", lambda *args: True)

    def run() -> None:
        asyncio.run(
            build_frontend(
                dev_mode=False,
                dev_url="http://localhost/",
                prod_url="/api/",
                params=_custom_files_params(custom_js),
                app_path=app_path,
            )
        )

    run()
    assert seen == ["console.log('first');"]

    # Unchanged contents: the recorded build ID matches, so no rebuild.
    run()
    assert len(seen) == 1

    # Changed contents at the same path: the build ID changes, so rebuild.
    custom_js.write_text("console.log('second');")
    run()
    assert seen == ["console.log('first');", "console.log('second');"]


def test_build_ui_disables_next_telemetry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """`next build` must run with Next.js telemetry disabled (#433)."""
    ui_dir = tmp_path / "ui"
    (ui_dir / "out").mkdir(parents=True)
    calls = []

    class Proc:
        returncode = 0

        async def communicate(self):
            return b"built", b""

        async def wait(self):
            return 0

    async def create_subprocess_shell(*args, **kwargs):
        calls.append(kwargs)
        return Proc()

    monkeypatch.setattr(asyncio, "create_subprocess_shell", create_subprocess_shell)

    asyncio.run(build_ui(app_path=tmp_path / "app", ui_path=ui_dir))

    assert calls[0]["cmd"] == "node_modules/.bin/next build"
    assert calls[0]["env"]["NEXT_TELEMETRY_DISABLED"] == "1"


@pytest.mark.parametrize("download", (False, True))
def test_build_frontend_passes_font_download_setting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, download: bool
) -> None:
    """Only web.theme.fonts.download may let the build download fonts (#434)."""
    package_ui = tmp_path / "package-ui"
    package_ui.mkdir()
    (package_ui / "package.json").write_text("{}")
    (package_ui / "node_modules").mkdir()
    monkeypatch.setattr("hyperglass.frontend.PACKAGE_UI_DIR", package_ui)
    (tmp_path / "app" / "static" / "images" / "favicons").mkdir(parents=True)
    custom_js = tmp_path / "custom.js"
    custom_js.write_text("")
    params = _custom_files_params(custom_js)
    params.web.theme.fonts.download = download
    calls = []

    async def fake_build_ui(*args, **kwargs) -> str:
        return "built"

    monkeypatch.setattr("hyperglass.frontend.build_ui", fake_build_ui)
    monkeypatch.setattr("hyperglass.frontend.generate_favicons", lambda *args: ())
    monkeypatch.setattr("hyperglass.frontend.self_host_fonts", lambda *args: calls.append(args))
    monkeypatch.setattr("hyperglass.frontend.migrate_images", lambda *args: True)
    monkeypatch.setattr("hyperglass.frontend.generate_opengraph", lambda *args: True)

    asyncio.run(
        build_frontend(
            dev_mode=False,
            dev_url="http://localhost/",
            prod_url="/api/",
            params=params,
            app_path=tmp_path / "app",
        )
    )

    assert calls[0][0] == {"body": "Nunito", "mono": "Fira Code"}
    assert calls[0][2] is download


def test_ui_build_timeout_is_read_through_settings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """HYPERGLASS_UI_BUILD_TIMEOUT is a validated setting, not a raw variable."""
    assert HyperglassSettings(app_path=tmp_path).ui_build_timeout is None

    monkeypatch.setenv("HYPERGLASS_UI_BUILD_TIMEOUT", "300")
    assert HyperglassSettings(app_path=tmp_path).ui_build_timeout == 300

    monkeypatch.setenv("HYPERGLASS_UI_BUILD_TIMEOUT", "0")
    with pytest.raises(ValidationError):
        HyperglassSettings(app_path=tmp_path)


def test_ui_build_timeout_setting_overrides_the_default(monkeypatch: pytest.MonkeyPatch) -> None:
    """The setting wins over the caller's timeout; unset, the caller's value is used."""
    monkeypatch.setattr(Settings, "ui_build_timeout", None)
    assert get_ui_build_timeout(600) == 600
    assert get_ui_build_timeout() is None

    monkeypatch.setattr(Settings, "ui_build_timeout", 30)
    assert get_ui_build_timeout(600) == 30
    assert get_ui_build_timeout() == 30


def _hanging_subprocess(monkeypatch: pytest.MonkeyPatch, calls: list) -> None:
    """Replace the UI subprocess with one that never finishes on its own."""

    class Proc:
        pid = 4242
        returncode = None

        async def communicate(self):
            await asyncio.sleep(60)

        async def wait(self):
            return self.returncode

    def killpg(pid, sig):
        assert (pid, sig) == (Proc.pid, signal.SIGKILL)
        calls.append("kill")
        Proc.returncode = -9

    async def create_subprocess_shell(*args, **kwargs):
        assert kwargs["start_new_session"] is True
        calls.append(kwargs["cmd"])
        return Proc()

    monkeypatch.setattr(asyncio, "create_subprocess_shell", create_subprocess_shell)
    monkeypatch.setattr(os, "killpg", killpg)


@pytest.mark.parametrize(
    ("command", "run"),
    (
        ("pnpm install", lambda tmp_path: node_initial(ui_path=tmp_path)),
        (
            "node_modules/.bin/next build",
            lambda tmp_path: build_ui(app_path=tmp_path / "app", ui_path=tmp_path),
        ),
    ),
)
def test_ui_commands_share_timeout_handling(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, command: str, run
) -> None:
    """Both UI commands time out the same way: the process is killed and RuntimeError raised."""
    calls = []
    _hanging_subprocess(monkeypatch, calls)
    monkeypatch.setattr(Settings, "ui_build_timeout", 0.01)

    with pytest.raises(
        RuntimeError, match=f"0.01 second timeout exceeded while running `{command}`"
    ):
        asyncio.run(run(tmp_path))

    assert calls == [command, "kill"]


def test_node_initial_timeout_applies_without_the_setting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without the setting, `pnpm install` keeps the caller's timeout."""
    calls = []
    _hanging_subprocess(monkeypatch, calls)
    monkeypatch.setattr(Settings, "ui_build_timeout", None)

    with pytest.raises(RuntimeError, match="0.01 second timeout exceeded"):
        asyncio.run(node_initial(timeout=0.01, ui_path=tmp_path))

    assert calls == ["pnpm install", "kill"]


def test_ui_command_failure_raises_with_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A non-zero exit raises RuntimeError carrying stdout and stderr."""

    class Proc:
        returncode = 1

        async def communicate(self):
            return b"partial", b"boom"

    async def create_subprocess_shell(*args, **kwargs):
        return Proc()

    monkeypatch.setattr(asyncio, "create_subprocess_shell", create_subprocess_shell)

    with pytest.raises(
        RuntimeError, match="(?s)`node_modules/.bin/next build` exited with code 1.*partial.*boom"
    ):
        asyncio.run(build_ui(app_path=tmp_path / "app", ui_path=tmp_path))


def test_ui_command_timeout_kills_children_holding_the_pipes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A background child that keeps the output pipes open must not block the timeout."""
    monkeypatch.setattr(Settings, "ui_build_timeout", None)
    started = time.monotonic()

    with pytest.raises(RuntimeError, match="1 second timeout exceeded"):
        asyncio.run(_run_ui_command("sh -c 'sleep 30 & sleep 60'", tmp_path, 1))

    assert time.monotonic() - started < 5
