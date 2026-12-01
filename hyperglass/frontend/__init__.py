"""Utility functions for frontend-related tasks."""

# Standard Library
import os
import re
import json
import math
import shutil
import signal
import typing as t
import asyncio
import hashlib
import contextlib
from pathlib import Path

# Project
from hyperglass.log import log
from hyperglass.util import copyfiles, check_path, move_files, dotenv_to_dict

if t.TYPE_CHECKING:
    # Project
    from hyperglass.models.ui import UIParameters


PACKAGE_UI_DIR = Path(__file__).parent.parent / "ui"
PACKAGE_PNPM_STORE = Path(__file__).parent.parent.parent / ".pnpm-store"
UI_BUILD_DIR_NAME = ".ui"
# Seconds to wait for a timed-out UI command to exit after it is killed.
UI_COMMAND_KILL_WAIT = 5

# Files and directories that the UI toolchain writes into the UI source tree.
# They match by name at any depth. The runtime build workspace, the Python
# distributions (`[tool.hatch.build]` in pyproject.toml) and the container
# build context (.dockerignore) all exclude them. Those two files cannot
# import this tuple, so hyperglass/frontend/tests/test_build_artifacts.py
# fails when either one differs from it.
UI_BUILD_ARTIFACTS = (
    "node_modules",
    ".next",
    "out",
    ".env*",
    "hyperglass.json",
    "*.tsbuildinfo",
)


def _ui_subprocess_env() -> t.Dict[str, str]:
    """Return environment variables for pnpm/Next.js UI subprocesses."""
    env = os.environ.copy()
    env["PNPM_CONFIG_STORE_DIR"] = str(PACKAGE_PNPM_STORE)
    # Every deployment builds the UI at first boot; don't report telemetry to Vercel.
    env["NEXT_TELEMETRY_DISABLED"] = "1"
    return env


def _read_ui_export_version(app_path: Path) -> t.Optional[str]:
    """Read the hyperglass-version meta tag from the exported UI, if present."""
    index_html = app_path / "static" / "ui" / "index.html"
    if not index_html.is_file():
        return None

    contents = index_html.read_text(encoding="utf-8", errors="ignore")
    match = re.search(r'<meta name="hyperglass-version" content="([^"]+)"', contents)
    return match.group(1) if match else None


def _ui_export_matches_version(app_path: Path, expected_version: str) -> bool:
    """Return whether the exported UI matches the running backend version."""
    exported_version = _read_ui_export_version(app_path)
    if exported_version is None:
        log.warning("UI export version is missing; forcing rebuild")
        return False

    if exported_version != expected_version:
        log.warning(
            "UI export version {} does not match backend {}; forcing rebuild",
            exported_version,
            expected_version,
        )
        return False

    return True


FAVICON_FORMATS = (
    {"dimensions": (64, 64), "image_format": "ico", "prefix": "favicon", "rel": None},
    {"dimensions": (16, 16), "image_format": "png", "prefix": "favicon", "rel": "icon"},
    {"dimensions": (32, 32), "image_format": "png", "prefix": "favicon", "rel": "icon"},
    {"dimensions": (64, 64), "image_format": "png", "prefix": "favicon", "rel": "icon"},
    {"dimensions": (96, 96), "image_format": "png", "prefix": "favicon", "rel": "icon"},
    {"dimensions": (180, 180), "image_format": "png", "prefix": "favicon", "rel": "icon"},
    {
        "dimensions": (57, 57),
        "image_format": "png",
        "prefix": "apple-touch-icon",
        "rel": "apple-touch-icon",
    },
    {
        "dimensions": (60, 60),
        "image_format": "png",
        "prefix": "apple-touch-icon",
        "rel": "apple-touch-icon",
    },
    {
        "dimensions": (72, 72),
        "image_format": "png",
        "prefix": "apple-touch-icon",
        "rel": "apple-touch-icon",
    },
    {
        "dimensions": (76, 76),
        "image_format": "png",
        "prefix": "apple-touch-icon",
        "rel": "apple-touch-icon",
    },
    {
        "dimensions": (114, 114),
        "image_format": "png",
        "prefix": "apple-touch-icon",
        "rel": "apple-touch-icon",
    },
    {
        "dimensions": (120, 120),
        "image_format": "png",
        "prefix": "apple-touch-icon",
        "rel": "apple-touch-icon",
    },
    {
        "dimensions": (144, 144),
        "image_format": "png",
        "prefix": "apple-touch-icon",
        "rel": "apple-touch-icon",
    },
    {
        "dimensions": (152, 152),
        "image_format": "png",
        "prefix": "apple-touch-icon",
        "rel": "apple-touch-icon",
    },
    {
        "dimensions": (167, 167),
        "image_format": "png",
        "prefix": "apple-touch-icon",
        "rel": "apple-touch-icon",
    },
    {
        "dimensions": (180, 180),
        "image_format": "png",
        "prefix": "apple-touch-icon",
        "rel": "apple-touch-icon",
    },
    {"dimensions": (70, 70), "image_format": "png", "prefix": "mstile", "rel": None},
    {"dimensions": (270, 270), "image_format": "png", "prefix": "mstile", "rel": None},
    {"dimensions": (310, 310), "image_format": "png", "prefix": "mstile", "rel": None},
    {"dimensions": (310, 150), "image_format": "png", "prefix": "mstile", "rel": None},
    {"dimensions": (196, 196), "image_format": "png", "prefix": "favicon", "rel": "shortcut icon"},
)


def _prepare_ui_build_dir(app_path: Path) -> Path:
    """Copy the packaged UI source into a writable application directory."""
    ui_dir = app_path / UI_BUILD_DIR_NAME
    shutil.copytree(
        PACKAGE_UI_DIR,
        ui_dir,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(*UI_BUILD_ARTIFACTS),
    )
    package_node_modules = PACKAGE_UI_DIR / "node_modules"
    ui_node_modules = ui_dir / "node_modules"
    if package_node_modules.is_dir():
        if ui_node_modules.is_symlink() or ui_node_modules.is_file():
            ui_node_modules.unlink()
        elif ui_node_modules.exists():
            shutil.rmtree(ui_node_modules)
        ui_node_modules.symlink_to(package_node_modules, target_is_directory=True)
    (ui_dir / ".npmrc").write_text(f"store-dir={PACKAGE_PNPM_STORE}\n")
    return ui_dir


# Fonts shipped with the package, keyed by family name. These are the default
# theme fonts, so a default install never contacts Google at build time.
VENDORED_FONTS_DIR = Path(__file__).parent / "fonts"
VENDORED_FONTS = {"Nunito": "nunito.css", "Fira Code": "fira-code.css"}

# Google serves woff2 files only to current browsers.
_FONT_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/130.0.0.0 Safari/537.36"
)


def _font_name(family: str) -> str:
    """Return the first family name from a CSS font-family value, without quotes."""
    return family.split(", ")[0].strip().replace("'", "").replace('"', "")


def google_font_url(family: str, weights: t.Sequence[int] = (300, 400, 700)) -> str:
    """Build the Google Fonts stylesheet URL the UI used to load in the browser."""
    name = _font_name(family)
    return "https://fonts.googleapis.com/css?family={}:{}&display=swap".format(
        "+".join(name.split(" ")), ",".join(str(w) for w in weights)
    )


def _copy_vendored_font(kind: str, stylesheet: str, font_dir: Path) -> None:
    """Copy a packaged font stylesheet and the font files it references."""
    css = (VENDORED_FONTS_DIR / stylesheet).read_text()
    for name in re.findall(r"url\(/fonts/([^)]+)\)", css):
        shutil.copyfile(VENDORED_FONTS_DIR / name, font_dir / name)
    (font_dir / f"{kind}.css").write_text(css)


def _download_font(kind: str, family: str, font_dir: Path) -> None:
    """Download a font from Google Fonts. Raises httpx.HTTPError on failure."""
    # Third Party
    import httpx

    written = []
    try:
        with httpx.Client(timeout=10, headers={"user-agent": _FONT_USER_AGENT}) as client:
            stylesheet = client.get(google_font_url(family))
            stylesheet.raise_for_status()

            def download(match: re.Match) -> str:
                url = match.group(1)
                name = hashlib.sha256(url.encode()).hexdigest()[:16] + Path(url).suffix
                response = client.get(url)
                response.raise_for_status()
                (font_dir / name).write_bytes(response.content)
                written.append(font_dir / name)
                return f"url(/fonts/{name})"

            css = re.sub(r"url\((https://fonts\.gstatic\.com/[^)]+)\)", download, stylesheet.text)
            (font_dir / f"{kind}.css").write_text(css)
    except httpx.HTTPError:
        for file in written:
            file.unlink(missing_ok=True)
        raise


def self_host_fonts(fonts: t.Dict[str, str], ui_dir: Path, download: bool = False) -> bool:
    """Serve the theme fonts from the UI so browsers never contact Google.

    Writes `public/fonts/<kind>.css` and the font files it references. The default fonts
    ship with the package and need no network access. Other fonts are downloaded from
    Google Fonts only if `download` is True. Returns False if any font is not self-hosted;
    the UI then links Google Fonts for that font.
    """
    # Third Party
    import httpx

    font_dir = ui_dir / "public" / "fonts"
    shutil.rmtree(font_dir, ignore_errors=True)
    font_dir.mkdir(parents=True)

    self_hosted = True
    for kind, family in fonts.items():
        name = _font_name(family)
        if name in VENDORED_FONTS:
            _copy_vendored_font(kind, VENDORED_FONTS[name], font_dir)
            continue

        if not download:
            log.bind(font=name).info(
                "Font is not packaged and web.theme.fonts.download is off, "
                "the UI will use Google Fonts"
            )
            self_hosted = False
            continue

        try:
            _download_font(kind, family, font_dir)
        except httpx.HTTPError as err:
            log.bind(font=name, error=str(err)).warning(
                "Unable to self-host font, the UI will use Google Fonts"
            )
            self_hosted = False

    if self_hosted:
        log.bind(path=str(font_dir)).debug("Self-hosted UI fonts")
    return self_hosted


def get_ui_build_timeout(default: t.Optional[int] = None) -> t.Optional[int]:
    """Return the timeout in seconds for one UI build command.

    `HYPERGLASS_UI_BUILD_TIMEOUT`, read through Settings, overrides the
    caller's default. `None` means no limit.
    """
    # Project
    from hyperglass.settings import Settings

    if Settings.ui_build_timeout is not None:
        log.bind(timeout=Settings.ui_build_timeout).debug("Using HYPERGLASS_UI_BUILD_TIMEOUT")
        return Settings.ui_build_timeout

    return default


async def _run_ui_command(command: str, cwd: Path, timeout: t.Optional[int]) -> str:
    """Run one UI toolchain command in `cwd` and return its output.

    ### Raises
        RuntimeError: Raised if the command exits non-zero.
        RuntimeError: Raised if the command exceeds the timeout. The
            command is killed first.
    """
    timeout = get_ui_build_timeout(timeout)

    proc = await asyncio.create_subprocess_shell(
        cmd=command,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=cwd,
        env=_ui_subprocess_env(),
        # Own process group, so a timeout can stop the shell and every
        # pnpm or Next.js worker it started.
        start_new_session=True,
    )

    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError as err:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGKILL)
        # On Python 3.11 to 3.13, wait() also waits for every process that
        # holds the output pipes. Do not let one that survived block here.
        with contextlib.suppress(asyncio.TimeoutError):
            await asyncio.wait_for(proc.wait(), timeout=UI_COMMAND_KILL_WAIT)
        raise RuntimeError(f"{timeout} second timeout exceeded while running `{command}`") from err

    messages = stdout.decode("utf-8").strip()
    errors = stderr.decode("utf-8").strip()

    if proc.returncode != 0:
        raise RuntimeError(
            f"`{command}` exited with code {proc.returncode}"
            f"\nMessages:\n{messages}\nErrors:\n{errors}"
        )

    return messages


async def check_node_modules(ui_path: t.Optional[Path] = None) -> bool:
    """Check if node_modules exists and has contents."""

    ui_path = ui_path or PACKAGE_UI_DIR
    node_modules = ui_path / "node_modules"

    exists = node_modules.exists()
    valid = exists

    if exists and not tuple(node_modules.iterdir()):
        valid = False

    return valid


async def read_package_json(ui_path: t.Optional[Path] = None) -> t.Dict[str, t.Any]:
    """Import package.json as a python dict."""

    package_json_file = (ui_path or PACKAGE_UI_DIR) / "package.json"

    try:
        with package_json_file.open("r") as file:
            package_json = json.load(file)

    except Exception as err:
        raise RuntimeError(f"Error reading package.json: {str(err)}") from err

    return package_json


async def node_initial(
    timeout: int = 600, dev_mode: bool = False, ui_path: t.Optional[Path] = None
) -> str:
    """Initialize node_modules."""

    return await _run_ui_command("pnpm install", ui_path or PACKAGE_UI_DIR, timeout)


async def build_ui(app_path: Path, ui_path: t.Optional[Path] = None):
    """Execute `next build` & `next export` from UI directory.

    ### Raises
        RuntimeError: Raised if exit code is not 0.
        RuntimeError: Raised if `HYPERGLASS_UI_BUILD_TIMEOUT` is exceeded.
    """
    ui_dir = ui_path or PACKAGE_UI_DIR
    build_dir = app_path / "static" / "ui"
    out_dir = ui_dir / "out"

    messages = await _run_ui_command("node_modules/.bin/next build", ui_dir, None)

    if build_dir.exists():
        shutil.rmtree(build_dir)
    shutil.copytree(src=out_dir, dst=build_dir, dirs_exist_ok=False)
    log.bind(src=out_dir, dst=build_dir).debug("Migrated Next.JS build output")

    return messages


def generate_opengraph(
    image_path: Path,
    max_width: int,
    max_height: int,
    target_path: Path,
    background_color: str,
):
    """Generate an OpenGraph compliant image."""
    # Third Party
    from PIL import Image

    def center_point(background: Image, foreground: Image):
        """Generate a tuple of center points for PIL."""
        bg_x, bg_y = background.size[0:2]
        fg_x, fg_y = foreground.size[0:2]
        x1 = math.floor((bg_x / 2) - (fg_x / 2))
        y1 = math.floor((bg_y / 2) - (fg_y / 2))
        x2 = math.floor((bg_x / 2) + (fg_x / 2))
        y2 = math.floor((bg_y / 2) + (fg_y / 2))
        return (x1, y1, x2, y2)

    # Convert image to JPEG format with static name "opengraph.jpg"
    dst_path = target_path / "opengraph.jpg"

    # Copy the original image to the target path
    copied = shutil.copy2(image_path, target_path)
    log.bind(source=str(image_path), destination=str(target_path)).debug("Copied OpenGraph image")

    with Image.open(copied) as src:
        # Only resize the image if it needs to be resized
        if src.size[0] != max_width or src.size[1] != max_height:
            # Resize image while maintaining aspect ratio
            log.debug("Opengraph image is not 1200x630, resizing...")
            src.thumbnail((max_width, max_height))

        # Only impose a background image if the original image has
        # alpha/transparency channels
        if src.mode in ("RGBA", "LA"):
            log.debug("Opengraph image has transparency, converting...")
            background = Image.new("RGB", (max_width, max_height), background_color)
            background.paste(src, box=center_point(background, src))
            dst = background
        else:
            dst = src

        # Save new image to derived target path
        dst.save(dst_path)

        # Delete the copied image
        Path(copied).unlink()

        if not dst_path.exists():
            raise RuntimeError(f"Unable to save resized image to {str(dst_path)}")
        log.bind(path=str(dst_path)).debug("OpenGraph image ready")

    return True


def migrate_images(app_path: Path, params: "UIParameters"):
    """Migrate images from source code to install directory."""
    images_dir = app_path / "static" / "images"
    favicon_dir = images_dir / "favicons"
    check_path(favicon_dir, create=True)
    src_files = ()
    dst_files = ()

    for image in ("light", "dark", "favicon"):
        src: Path = getattr(params.web.logo, image)
        dst = images_dir / f"{image + src.suffix}"
        src_files += (src,)
        dst_files += (dst,)
    return copyfiles(src_files, dst_files)


def write_favicon_formats(
    formats: t.Tuple[t.Dict[str, t.Any]], ui_path: t.Optional[Path] = None
) -> None:
    """Create a TypeScript file in the `ui` directory containing favicon formats.

    This file should stay the same, unless the favicons library updates
    supported formats.
    """
    # Standard Library
    from collections import OrderedDict

    file = (ui_path or PACKAGE_UI_DIR) / "favicon-formats.ts"

    # Sort each favicon definition to ensure the result stays the same
    # time the UI build runs.
    ordered = json.dumps([OrderedDict(sorted(fmt.items())) for fmt in formats])
    data = "import type {{ Favicon }} from '~/types';export default {} as Favicon[];".format(
        ordered
    )
    file.write_text(data)


def generate_favicons(source: Path, output_directory: Path) -> t.Tuple[t.Dict[str, t.Any], ...]:
    """Generate the favicon files used by the frontend."""
    # Third Party
    from PIL import Image

    output_directory.mkdir(parents=True, exist_ok=True)
    source_is_svg = source.suffix.lower() == ".svg"
    source_image = None

    if source_is_svg:
        # Standard Library
        from io import BytesIO

        # Third Party
        import cairosvg
    else:
        source_image = Image.open(source).convert("RGBA")

    try:
        for favicon in FAVICON_FORMATS:
            width, height = favicon["dimensions"]
            target = output_directory / (
                f"{favicon['prefix']}-{width}x{height}.{favicon['image_format']}"
            )

            if source_is_svg:
                rendered = cairosvg.svg2png(
                    url=str(source), output_width=width, output_height=height
                )
                resized = Image.open(BytesIO(rendered)).convert("RGBA")
            else:
                resized = source_image.resize((width, height), Image.Resampling.LANCZOS)

            if favicon["image_format"] == "ico":
                resized.save(target, format="ICO", sizes=[(width, height)])
            else:
                resized.save(target, format="PNG")

            resized.close()
    finally:
        if source_image is not None:
            source_image.close()

    return FAVICON_FORMATS


def write_custom_files(params: "UIParameters", ui_path: t.Optional[Path] = None) -> None:
    """Write custom files to the `ui` directory so they can be imported and rendered."""
    ui_path = ui_path or PACKAGE_UI_DIR
    js = ui_path / "custom.js"
    html = ui_path / "custom.html"

    # Handle Custom JS.
    if params.web.custom_javascript is not None:
        copyfiles((params.web.custom_javascript,), (js,))
    else:
        with js.open("w") as f:
            f.write("")
    # Handle Custom HTML.
    if params.web.custom_html is not None:
        copyfiles((params.web.custom_html,), (html,))
    else:
        with html.open("w") as f:
            f.write("")


def custom_files_digest(ui_path: t.Optional[Path] = None) -> t.Dict[str, str]:
    """Hash the custom files written to the `ui` directory.

    The build ID must change when the contents of these files change, because
    they are read during `next build`.
    """
    ui_path = ui_path or PACKAGE_UI_DIR
    digest = {}
    for name in ("custom.js", "custom.html"):
        file = ui_path / name
        contents = file.read_bytes() if file.is_file() else b""
        digest[name] = hashlib.sha256(contents).hexdigest()
    return digest


async def build_frontend(  # noqa: C901
    dev_mode: bool,
    dev_url: str,
    prod_url: str,
    params: "UIParameters",
    app_path: Path,
    force: bool = False,
    timeout: int = 180,
    full: bool = False,
) -> bool:
    """Perform full frontend UI build process."""
    # Project
    from hyperglass.constants import __version__

    # Create temporary file. json file extension is added for easy
    # webpack JSON parsing.
    ui_dir = _prepare_ui_build_dir(app_path)
    dot_env_file = ui_dir / ".env"
    env_config = {}

    ui_config_file = ui_dir / "hyperglass.json"

    ui_config_file.write_text(params.export_json(by_alias=True))

    package_json = await read_package_json(ui_dir)

    # Set NextJS production/development mode and base URL based on
    # developer_mode setting.
    if dev_mode:
        env_config.update({"HYPERGLASS_URL": dev_url, "NODE_ENV": "development"})

    else:
        env_config.update({"HYPERGLASS_URL": prod_url, "NODE_ENV": "production"})

    # Development mode does not run the production build below, so initialize
    # its dependencies here when needed.
    initialized = await check_node_modules(ui_dir)
    if dev_mode and not initialized:
        log.debug("node_modules has not been initialized. Starting initialization...")
        node_setup = await node_initial(timeout, dev_mode, ui_dir)
        if node_setup == "":
            log.debug("Re-initialized node_modules")

    images_dir = app_path / "static" / "images"
    favicon_dir = images_dir / "favicons"

    if not favicon_dir.exists():
        favicon_dir.mkdir()

    favicon_formats = generate_favicons(params.web.logo.favicon, favicon_dir)
    log.bind(count=len(favicon_formats)).debug("Generated favicons")
    write_favicon_formats(favicon_formats, ui_dir)

    # `next build` reads the custom files, so write them before the build and
    # include their contents in the build ID.
    write_custom_files(params, ui_dir)

    build_data = {
        "params": params.export_dict(),
        "version": __version__,
        "package_json": package_json,
        "custom_files": custom_files_digest(ui_dir),
    }

    build_json = json.dumps(build_data, default=str)

    # Create SHA256 hash from all parameters passed to UI, use as
    # build identifier.
    build_id = hashlib.sha256(build_json.encode()).hexdigest()

    # Read hard-coded environment file from last build. If build ID
    # matches this build's ID, don't run a new build.
    if dot_env_file.exists() and not force:
        env_data = dotenv_to_dict(dot_env_file)
        env_build_id = env_data.get("HYPERGLASS_BUILD_ID", "None")
        log.bind(id=env_build_id).debug("Previous build detected")

        if (
            env_build_id == build_id
            and (app_path / "static" / "ui").is_dir()
            and _ui_export_matches_version(app_path, __version__)
        ):
            log.debug("UI parameters unchanged since last build, skipping UI build...")
            return True

    dot_env_file.write_text("\n".join(f"{k}={v}" for k, v in env_config.items()))
    log.bind(path=str(dot_env_file)).debug("Wrote UI environment file")

    # Initiate Next.JS export process.
    if any((not dev_mode, force, full)):
        log.info("Starting UI build")
        initialize_result = ""
        try:
            if not (ui_dir / "node_modules").is_symlink():
                initialize_result = await node_initial(timeout, dev_mode, ui_dir)
            fonts = params.web.theme.fonts
            self_host_fonts({"body": fonts.body, "mono": fonts.mono}, ui_dir, fonts.download)
            build_result = await build_ui(app_path=app_path, ui_path=ui_dir)
        except Exception as err:
            dot_env_file.write_text("\n".join(f"{k}={v}" for k, v in env_config.items()))
            log.error(
                "UI build failed; HYPERGLASS_BUILD_ID was not updated and the next start will retry"
            )
            raise err

        if initialize_result:
            log.debug(initialize_result)
        elif initialize_result == "":
            log.debug("Re-initialized node_modules")

        if build_result:
            log.info("Completed UI build")
    elif dev_mode and not force:
        log.debug("Running in developer mode, did not build new UI files")

    migrate_images(app_path, params)

    generate_opengraph(
        params.web.opengraph.image,
        1200,
        630,
        images_dir,
        params.web.theme.colors.black,
    )

    env_config.update({"HYPERGLASS_BUILD_ID": build_id})
    dot_env_file.write_text("\n".join(f"{k}={v}" for k, v in env_config.items()))
    log.bind(path=str(dot_env_file)).debug("Recorded successful UI build")

    return True
