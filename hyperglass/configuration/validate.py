"""Import configuration files and run validation."""

# Standard Library
import typing as t

# Third Party
from pydantic import ValidationError

# Project
from hyperglass.log import log
from hyperglass.settings import Settings
from hyperglass.models.ui import UIParameters
from hyperglass.models.directive import Directive, Directives
from hyperglass.exceptions.private import ConfigError, ConfigInvalid
from hyperglass.defaults.directives import init_builtin_directives
from hyperglass.models.config.params import Params
from hyperglass.models.config.devices import Devices

# Local
from .load import load_config
from .markdown import get_markdown

__all__ = (
    "assemble_directives",
    "check_directive_ids",
    "init_devices",
    "init_directives",
    "init_files",
    "init_params",
    "init_ui_params",
)


def init_files() -> None:
    """Check if required directories exist and if not, create them."""
    for directory in ("plugins", "static/images"):
        path = Settings.app_path / directory
        if not path.exists():
            path.mkdir(parents=True)
            log.debug("Created directory", path=path)


def init_params() -> "Params":
    """Validate & initialize configuration parameters."""
    user_config = load_config("config", required=False)
    # Map imported user configuration to expected schema.
    params = Params(**user_config)

    # # Set up file logging once configuration parameters are initialized.
    # enable_file_logging(
    #     log_directory=params.logging.directory,
    #     log_format=params.logging.format,
    #     log_max_size=params.logging.max_size,
    #     debug=Settings.debug,
    # )

    # Set up syslog logging if enabled.
    # if params.logging.syslog is not None and params.logging.syslog.enable:
    #     enable_syslog_logging(
    #         syslog_host=params.logging.syslog.host,
    #         syslog_port=params.logging.syslog.port,
    #     )

    if params.logging.http is not None and params.logging.http.enable:
        log.debug("HTTP logging is enabled")

    # Perform post-config initialization string formatting or other
    # functions that require access to other config levels. E.g.,
    # something in 'params.web.text' needs to be formatted with a value
    # from params.
    try:
        params.web.text.subtitle = params.web.text.subtitle.format(
            **params.model_dump(exclude={"web", "queries", "messages"})
        )
    except KeyError:
        pass

    return params


def init_directives() -> "Directives":
    """Validate & initialize directives."""
    # Map imported user directives to expected schema.
    user_directives = load_config("directives", required=False)
    try:
        directives = [
            Directive(id=name, **directive) for name, directive in user_directives.items()
        ]

    except ValidationError as err:
        raise ConfigInvalid(errors=err.errors()) from err

    return Directives(*directives)


def check_directive_ids(*, builtins: "Directives", custom: "Directives") -> None:
    """Reject custom directives that use a built-in directive's id (#516).

    Directives are merged by id, so such a directive would replace the built-in, and
    devices that use built-ins would lose that query type without any message.
    """
    builtin_ids = {directive.id for directive in builtins}
    conflicts = [directive.id for directive in custom if directive.id in builtin_ids]
    if conflicts:
        names = ", ".join(f"'{directive_id}'" for directive_id in conflicts)
        raise ConfigError(
            f"These directive ids in the directives file belong to built-in directives: {names}. "
            "A custom directive can't replace a built-in one: give it a new id that doesn't "
            "start with `__` (devices ignore such ids), add it to the device's `directives`, "
            "and leave the built-in out there with `builtins: false` or a list of built-ins."
        )


def assemble_directives(custom: t.Optional["Directives"] = None) -> "Directives":
    """Combine the built-in directives with the custom ones.

    `custom` defaults to the directives file. The result holds the shared built-in
    directive objects, not copies: a caller that keeps it in process and runs queries
    against it must copy it first. Startup only writes it to Redis, which stores a copy.
    """
    builtins = init_builtin_directives()
    custom = custom or init_directives()
    check_directive_ids(builtins=builtins, custom=custom)
    return builtins + custom


def init_devices() -> "Devices":
    """Validate & initialize devices."""
    devices_config = load_config("devices", required=True)
    items = []

    # Support first matching main key name.
    for key in ("main", "devices", "routers"):
        if key in devices_config:
            items = devices_config[key]
            break

    if len(items) < 1:
        raise ConfigError("No devices are defined in devices file")

    devices = Devices(*items)
    log.debug("Initialized devices", devices=devices)

    return devices


def init_ui_params(*, params: "Params", devices: "Devices") -> "UIParameters":
    """Validate & initialize UI parameters."""

    # Project
    from hyperglass.defaults import CREDIT
    from hyperglass.constants import (
        ASN_LINK_URL,
        PARSED_RESPONSE_FIELDS,
        TRACEROUTE_LOSS_THRESHOLD,
        TRACEROUTE_RTT_THRESHOLDS,
        AS_PATH_ENRICHMENT_MAX_ASNS,
        __version__,
        __upstream_url__,
        __upstream_version__,
    )

    content_greeting = get_markdown(
        config=params.web.greeting,
        default="",
        params={"title": params.web.greeting.title},
    )
    content_credit = CREDIT.format(
        version=__version__,
        upstream_version=__upstream_version__,
        upstream_url=__upstream_url__,
    )

    _ui_params = params.frontend()
    _ui_params["web"]["logo"]["light_format"] = params.web.logo.light.suffix
    _ui_params["web"]["logo"]["dark_format"] = params.web.logo.dark.suffix

    return UIParameters(
        **_ui_params,
        version=__version__,
        devices=devices.frontend(),
        developer_mode=Settings.dev_mode,
        parsed_data_fields=tuple(
            # A hidden column (`align` is `None`) keeps its plain, never rendered label.
            (header if align is None else getattr(params.web.text, header), accessor, align)
            for header, accessor, align in PARSED_RESPONSE_FIELDS
        ),
        content={"credit": content_credit, "greeting": content_greeting},
        constants={
            "as_path_enrichment_max_asns": AS_PATH_ENRICHMENT_MAX_ASNS,
            "asn_link_url": ASN_LINK_URL,
            "traceroute_rtt_thresholds": TRACEROUTE_RTT_THRESHOLDS,
            "traceroute_loss_threshold": TRACEROUTE_LOSS_THRESHOLD,
        },
    )
