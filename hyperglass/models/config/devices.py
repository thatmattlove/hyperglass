"""Validate router configuration variables."""

# Standard Library
import os
import re
import typing as t
import difflib
from pathlib import Path
from ipaddress import IPv4Address, IPv6Address

# Third Party
from pydantic import Field, FilePath, ValidationInfo, field_validator
from netmiko.ssh_dispatcher import CLASS_MAPPER  # type: ignore

# Project
from hyperglass.log import log
from hyperglass.util import get_driver, get_fmt_keys, resolve_hostname
from hyperglass.state import keys, use_state
from hyperglass.settings import Settings
from hyperglass.constants import (
    DRIVER_MAP,
    SCRAPE_HELPERS,
    LINUX_PLATFORMS,
    NETMIKO_DEVICE_TYPES,
    SUPPORTED_STRUCTURED_OUTPUT,
)
from hyperglass.exceptions.private import ConfigError, UnsupportedDevice

# Local
from ..main import MultiModel, HyperglassModel, HyperglassModelWithId
from ..util import check_legacy_fields
from .proxy import Proxy
from ..fields import SupportedDriver
from ..directive import OPTIONAL_SOURCE_ATTRS, Directive, Directives, version_tuple
from .credential import Credential
from .http_client import HttpConfiguration

ALL_DEVICE_TYPES = {*DRIVER_MAP.keys(), *CLASS_MAPPER.keys()}


class APIDevice(t.TypedDict):
    """API Response Model for a device."""

    id: str
    name: str
    group: t.Union[str, None]


class DirectiveOptions(HyperglassModel, extra="ignore"):
    """Per-device directive options."""

    builtins: t.Union[bool, t.List[str]] = True


def directive_attr_keys(
    directives: t.Iterable[Directive], *, vrf: bool, required: bool = False
) -> t.Set[str]:
    """Return the device attributes the device's commands reference.

    A VRF device runs a rule's VRF commands where the rule has them, as `Construct` does,
    so only those commands count (#95). `target`, `mask`, `vrf` and directive variables are
    filled in at query time, not from `attrs`. With `required`, leave out the source
    attributes that built-in commands run without (#518).
    """
    return {
        key
        for directive in directives
        for rule in directive.rules
        for command in (
            rule.vrf_commands
            if vrf and rule.vrf_commands
            else rule.commands + rule.fallback_commands
        )
        for key in get_fmt_keys(command)
        if key not in ("target", "mask", "vrf")
        and key not in directive.variables
        and not (required and directive._hyperglass_builtin and key in OPTIONAL_SOURCE_ATTRS)
    }


def _field_keys(model: t.Type[HyperglassModel]) -> t.List[str]:
    """Return a model's field names and aliases, in declaration order."""
    return list(
        {
            key: None
            for name, field in model.model_fields.items()
            for key in (name, field.alias)
            if key is not None
        }
    )


def _close_matches(key: str, known: t.List[str]) -> t.List[str]:
    """Return up to two known keys close to `key`, the longest shared prefix first."""
    return sorted(
        difflib.get_close_matches(key, known, n=2, cutoff=0.6),
        key=lambda match: -len(os.path.commonprefix((key, match))),
    )


class Device(HyperglassModelWithId, extra="allow"):
    """Validation model for per-router config in devices.yaml."""

    id: str
    name: str
    description: t.Optional[str] = None
    avatar: t.Optional[FilePath] = None
    address: t.Union[IPv4Address, IPv6Address, str]
    group: t.Optional[str] = None
    credential: Credential
    proxy: t.Optional[Proxy] = None
    display_name: t.Optional[str] = None
    port: int = 22
    http: t.Optional[HttpConfiguration] = None
    platform: str
    # Software version, such as `15.9(3)M6`. Directives use it to pick commands older
    # releases accept.
    os_version: t.Optional[str] = None
    structured_output: t.Optional[bool] = None
    # Run built-in queries in this VRF. Built-ins without a VRF form are not offered.
    vrf: t.Optional[str] = Field(None, pattern=r"^[A-Za-z0-9_.:-]{1,64}$")
    directives: Directives = Directives()
    driver: t.Optional[SupportedDriver] = None
    driver_config: t.Dict[str, t.Any] = {}
    # Set to false when a login policy rejects the driver's paging and terminal
    # width commands. Directives must then disable paging themselves.
    disable_paging: bool = True
    # Retries when the device drops a new SSH session before login, for example a
    # session rate limit. Unset uses the platform default: 3 on cisco_xr, else 0.
    connect_retries: t.Optional[int] = Field(None, ge=0, le=10)
    # Also offer the SHA-1 key exchange and `ssh-rsa` signatures that paramiko 5
    # removed, for SSH devices that offer nothing newer, such as IOS 15 (#418).
    ssh_legacy_algorithms: bool = False
    attrs: t.Dict[str, str] = {}

    def __init__(self, **kw) -> None:
        """Check legacy fields and ensure an `id` is set."""
        kw = check_legacy_fields(model="Device", data=kw)
        if "id" not in kw:
            kw = self._with_id(kw)
        platform = kw.get("platform")
        if platform in SCRAPE_HELPERS:
            platform = SCRAPE_HELPERS[platform]
        if kw.get("http") is None and (
            platform == "http" or kw.get("driver") == "hyperglass_http_client"
        ):
            kw["http"] = HttpConfiguration()
        # Netmiko's generic driver sends no paging command. TNSR CLI has no `terminal length`.
        if platform == "tnsr" and "disable_paging" not in kw:
            kw["disable_paging"] = False
        super().__init__(**kw)
        self._warn_unknown_keys()
        self._validate_directive_attrs()

    def _warn_unknown_keys(self) -> None:
        """Warn about keys the model does not know, which are otherwise silently ignored (#107).

        Unknown `credential` keys are reported too (#517). Only key names are logged, never
        their values, which may be secrets.
        """
        device_keys = _field_keys(type(self))
        for key in self.model_extra or {}:
            suggestion = _close_matches(key, device_keys)
            log.bind(device=self.name, key=key, suggestion=suggestion or None).warning(
                "Device {!r} has unknown key {!r}, which is ignored{}",
                self.name,
                key,
                f"; did you mean {' or '.join(repr(s) for s in suggestion)}?" if suggestion else "",
            )
        credential_keys = _field_keys(type(self.credential))
        for key in self.credential.model_extra or {}:
            if key in device_keys:
                hint = f"; {key!r} is a device key, set it at the device level"
                suggestion = [key]
            else:
                suggestion = _close_matches(key, credential_keys)
                hint = (
                    f"; did you mean {' or '.join(repr(s) for s in suggestion)}?"
                    if suggestion
                    else ""
                )
            log.bind(
                device=self.name, key=f"credential.{key}", suggestion=suggestion or None
            ).warning(
                "Device {!r} has unknown key {!r} under 'credential', which is ignored{}",
                self.name,
                key,
                hint,
            )

    @property
    def _target(self):
        return str(self.address)

    @staticmethod
    def _with_id(values: t.Dict) -> str:
        """Generate device id & handle legacy display_name field."""

        def generate_id(name: str) -> str:
            scrubbed = re.sub(r"[^A-Za-z0-9\_\-\s]", "", name)
            return "_".join(scrubbed.split()).lower()

        name = values.pop("name", None)

        if name is None:
            raise ValueError("name is required.")

        device_id = generate_id(name)
        display_name = name

        return {"id": device_id, "name": display_name, "display_name": None, **values}

    def export_api(self) -> APIDevice:
        """Export API-facing device fields."""
        return {
            "id": self.id,
            "name": self.name,
            "group": self.group,
        }

    @property
    def directive_commands(self) -> t.List[str]:
        """Get all commands associated with the device."""
        return [
            command
            for directive in self.directives
            for rule in directive.rules
            for command in rule.commands
        ]

    @property
    def directive_ids(self) -> t.List[str]:
        """Get all directive IDs associated with the device."""
        return [directive.id for directive in self.directives]

    @property
    def directive_names(self) -> t.List[str]:
        """Get all directive names associated with the device."""
        return list({directive.name for directive in self.directives})

    def has_directives(self, *directive_ids: str) -> bool:
        """Determine if a directive is used on this device."""
        for directive_id in directive_ids:
            if directive_id in self.directive_ids:
                return True
        return False

    def get_device_type(self) -> str:
        """Get the `device_type` field for use by Netmiko.

        In some cases, the platform might be different than the
        device_type. For example, any linux-based platform like FRR,
        BIRD, or OpenBGPD will have directives associated with those
        platforms, but the `device_type` sent to Netmiko needs to be
        `linux_ssh`.
        """
        if self.platform in LINUX_PLATFORMS:
            return "linux_ssh"
        return NETMIKO_DEVICE_TYPES.get(self.platform, self.platform)

    def _validate_directive_attrs(self) -> None:
        keys = directive_attr_keys(
            self.directives, vrf=getattr(self, "vrf", None) is not None, required=True
        )

        attrs = {k: v for k, v in self.attrs.items() if k in keys}

        # Verify all keys in associated commands contain values in device's `attrs`.
        for key in keys:
            if key not in attrs:
                raise ConfigError(
                    "Device '{d}' has a command that references attribute '{a}', but '{a}' is missing from device attributes",
                    d=self.name,
                    a=key,
                )

    @field_validator("address")
    def validate_address(
        cls, value: t.Union[IPv4Address, IPv6Address, str], info: ValidationInfo
    ) -> t.Union[IPv4Address, IPv6Address, str]:
        """Ensure a hostname is resolvable."""

        if not isinstance(value, (IPv4Address, IPv6Address)):
            if not any(resolve_hostname(value)):
                raise ConfigError(
                    "Device '{d}' has an address of '{a}', which is not resolvable.",
                    d=info.data["name"],
                    a=value,
                )
        return value

    @field_validator("avatar")
    def validate_avatar(
        cls, value: t.Union[FilePath, None], info: ValidationInfo
    ) -> t.Union[FilePath, None]:
        """Migrate avatar to static directory."""
        if value is not None:
            # Standard Library
            import shutil

            # Third Party
            from PIL import Image

            target = Settings.static_path / "images" / value.name
            copied = shutil.copy2(value, target)
            log.bind(
                device=info.data["name"],
                source=str(value),
                destination=str(target),
            ).debug("Copied device avatar")

            with Image.open(copied) as src:
                if src.width > 512:
                    src.thumbnail((512, 512 * src.height / src.width))
                    src.save(target)
        return value

    @field_validator("platform", mode="before")
    def validate_platform(cls: "Device", value: t.Any) -> str:
        """Validate & rewrite device platform.

        `__init__` gives an `http` device the default `HttpConfiguration` when it has no
        `http` block (#330).
        """

        if value in SCRAPE_HELPERS.keys():
            # Rewrite platform to helper value if needed.
            value = SCRAPE_HELPERS[value]

        # Verify device platform is supported by hyperglass.
        if value not in ALL_DEVICE_TYPES:
            raise UnsupportedDevice(value)

        return value

    @field_validator("vrf", mode="before")
    def validate_vrf(cls, value: t.Any) -> t.Optional[str]:
        """Normalize numeric VRFs and reject command syntax in routing contexts."""
        if value is None:
            return None
        if type(value) not in (str, int) or not re.fullmatch(r"[A-Za-z0-9_.:-]+", str(value)):
            raise ValueError("vrf must be a non-empty routing-context name or number")
        return str(value)

    @field_validator("structured_output", mode="before")
    def validate_structured_output(cls, value: t.Optional[bool], info: ValidationInfo) -> bool:
        """Enable structured output by default on platforms that have a parser.

        Unset or `null` enables it on supported platforms and leaves other platforms on
        text. `false` always returns text. `true` on an unsupported platform is an error.
        """

        if value is None:
            return info.data.get("platform") in SUPPORTED_STRUCTURED_OUTPUT
        if value is True:
            if info.data.get("platform") not in SUPPORTED_STRUCTURED_OUTPUT:
                raise ConfigError(
                    "The 'structured_output' field is set to 'true' on device '{device}' with "
                    + "platform '{platform}', which does not support structured output",
                    device=info.data.get("name"),
                    platform=info.data.get("platform"),
                )
            return value
        return False

    @field_validator("directives", mode="before")
    def validate_directives(
        cls: "Device", value: t.Optional[t.List[str]], info: ValidationInfo
    ) -> "Directives":
        """Associate directive IDs to loaded directive objects."""
        directives = use_state("directives")

        directive_ids = value or []
        structured_output = info.data.get("structured_output", False)
        platform = info.data.get("platform")

        # Directive options
        directive_options = DirectiveOptions(
            **{
                k: v
                for statement in directive_ids
                if isinstance(statement, t.Dict)
                for k, v in statement.items()
            }
        )

        # String directive IDs, excluding builtins and options.
        directive_ids = [
            statement
            for statement in directive_ids
            if isinstance(statement, str) and not statement.startswith("__")
        ]
        # Directives matching provided IDs.
        device_directives = directives.filter(*directive_ids)
        # Matching built-in directives for this device's platform.
        vrf = info.data.get("vrf") is not None
        # Run the table command only where the query returns structured output: the
        # device's own setting, unless a global `structured.enable_for_*` flag opts the
        # query kind out (#649). `Query.device.structured_output` makes the same decision
        # for the plugins. Params are stored before devices are loaded. Read them off the
        # state rather than `use_state("params")`, which keeps the first value it reads,
        # and straight from the store, so a validator never rebuilds state from disk.
        # Without params (tests that load devices first, or Redis emptied mid-load, which
        # recovery then rebuilds), use the device flag, as default params would.
        state = use_state()
        store = getattr(state, "redis", None)
        params = store.get(keys.PARAMS) if store is not None else state.params
        structured = params.structured if params is not None else None
        builtins = directives.device_builtins(
            platform=platform,
            table_output=lambda kind: (
                bool(structured_output) and (structured is None or structured.enabled_for(kind))
            ),
            vrf=vrf,
        )

        if directive_options.builtins is True:
            # Add all builtins.
            device_directives += builtins
        elif isinstance(directive_options.builtins, t.List):
            # If the user provides a list of builtin directives to include, add only those.
            device_directives += builtins.matching(*directive_options.builtins)

        if vrf and not device_directives:
            raise ConfigError(
                "Device '{device}' has no VRF-capable directives.", device=info.data.get("name")
            )
        return device_directives

    @field_validator("os_version", mode="before")
    def validate_os_version(cls, value: t.Any) -> t.Optional[str]:
        """Accept an unquoted YAML number such as `15.9` and require a leading version number."""
        if value is None:
            return None
        value = str(value)
        try:
            version_tuple(value)
        except ValueError as err:
            raise ValueError(
                f"os_version {value!r} must start with a version number, such as '15.9(3)M6'"
            ) from err
        return value

    @field_validator("driver")
    def validate_driver(cls: "Device", value: t.Optional[str], info: ValidationInfo) -> str:
        """Set the correct driver and override if supported."""
        return get_driver(info.data.get("platform"), value)

    @field_validator("ssh_legacy_algorithms")
    def validate_ssh_legacy_algorithms(cls, value: bool, info: ValidationInfo) -> bool:
        """Allow legacy SSH algorithms only on a device that connects over SSH."""
        platform = info.data.get("platform") or ""
        driver = get_driver(platform, info.data.get("driver"))
        # `driver_config.device_type` overrides the netmiko device type for the platform.
        device_type = str((info.data.get("driver_config") or {}).get("device_type") or platform)
        not_ssh = any(
            "telnet" in name or name.endswith("_serial") for name in (platform, device_type)
        )
        if value and (driver != "netmiko" or not_ssh):
            raise ConfigError(
                "Device '{device}' sets 'ssh_legacy_algorithms', but does not connect over SSH.",
                device=info.data.get("name"),
            )
        return value


class Devices(MultiModel, model=Device, unique_by="id"):
    """Container for all devices."""

    def __init__(self: "Devices", *items: t.Dict[str, t.Any]) -> None:
        """Generate IDs prior to validation."""
        with_id = (Device._with_id(item) for item in items)
        super().__init__(*with_id)

    def export_api(self: "Devices") -> t.List[APIDevice]:
        """Export API-facing device fields."""
        return [d.export_api() for d in self]

    def valid_id_or_name(self: "Devices", value: str) -> bool:
        """Determine if a value is a valid device name or ID."""
        for device in self:
            if value == device.id or value == device.name:
                return True
        return False

    def directive_plugins(self: "Devices") -> t.Dict[Path, t.Tuple[str]]:
        """Get a mapping of plugin paths to associated directive IDs."""
        result: t.Dict[Path, t.Set[str]] = {}
        # Unique set of all directives.
        directives = {directive for device in self for directive in device.directives}
        # Unique set of all plugin file names.
        plugin_names = {plugin for directive in directives for plugin in directive.plugins}

        for directive in directives:
            # Convert each plugin file name to a `Path` object.
            for plugin in (Path(p) for p in directive.plugins if p in plugin_names):
                if plugin not in result:
                    result[plugin] = set()
                result[plugin].add(directive.id)
        # Convert the directive set to a tuple.
        return {k: tuple(v) for k, v in result.items()}

    def directive_names(self) -> t.List[str]:
        """Get all directive names for all devices, in first-seen order."""
        # A dict keeps first-seen order; a set's order changes with the hash seed (#492).
        return list(
            dict.fromkeys(directive.name for device in self for directive in device.directives)
        )

    def frontend(self: "Devices") -> t.List[t.Dict[str, t.Any]]:
        """Export grouped devices for UIParameters.

        Groups keep the order in which they first appear in the devices file. With a set,
        the order changed with the process hash seed, so the UI build ID changed on every
        restart and the location menu could reorder (#492).
        """
        groups = dict.fromkeys(device.group for device in self)
        return [
            {
                "group": group,
                "locations": [
                    {
                        "group": group,
                        "id": device.id,
                        "name": device.name,
                        "avatar": (
                            f"/images/{device.avatar.name}" if device.avatar is not None else None
                        ),
                        "description": device.description,
                        "directives": [d.frontend() for d in device.directives],
                    }
                    for device in self
                    if device.group == group
                ],
            }
            for group in groups
        ]
