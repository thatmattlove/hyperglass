"""Construct SSH command/API parameters from validated query data.

Accepts filtered & validated input from execute.py, constructs SSH
command for Netmiko library or API call parameters for supported
hyperglass API modules.
"""

# Standard Library
import re
import json as _json
import typing as t
import ipaddress

# Project
from hyperglass.log import log
from hyperglass.util import get_fmt_keys
from hyperglass.constants import (
    TRANSPORT_REST,
    SHELL_PLATFORMS,
    JUNIPER_PLATFORMS,
    MIKROTIK_PLATFORMS,
    TARGET_FORMAT_SPACE,
)
from hyperglass.models.directive import omit_source, version_matches, unset_source_attrs
from hyperglass.exceptions.public import InputInvalid
from hyperglass.exceptions.private import ConfigError

# Local
from ._shell import format_shell

if t.TYPE_CHECKING:
    # Third Party
    from loguru import Logger

    # Project
    from hyperglass.models.api.query import Query
    from hyperglass.models.directive import Directive
    from hyperglass.models.config.devices import Device

FormatterCallback = t.Callable[[str], t.Union[t.List[str], str]]


class Construct:
    """Construct SSH commands/REST API parameters from validated query data."""

    directive: "Directive"
    device: "Device"
    query: "Query"
    transport: str
    target: str
    _log: "Logger"

    def __init__(self, device: "Device", query: "Query"):
        """Initialize command construction."""
        self._log = log.bind(type=query.query_type, target=query.query_target)
        self._log.debug("Constructing query")
        self.query = query
        self.device = device
        self.target = self.query.query_target
        self.directive = query.directive

        # Recheck built-ins at the execution boundary. Rules apply to the target as the
        # user sent it, because input plugins may rewrite it into a vendor form that the
        # rules reject (Huawei `a/b` to `a b`). The syntax check also applies to the
        # transformed target, so a plugin cannot introduce command syntax.
        if self.directive._hyperglass_builtin:
            validated = getattr(self.query, "_validated_target", None)
            if validated is None:
                validated = self.query.query_target
            self.directive.validate_target(validated)
            if self.query.query_target != validated:
                self.directive.validate_target_syntax(self.query.query_target)

        # Set transport method based on NOS type
        self.transport = "scrape"
        if self.device.platform in TRANSPORT_REST:
            self.transport = "rest"

        # Remove slashes from target for required platforms
        if self.device.platform in TARGET_FORMAT_SPACE:
            self.target = re.sub(r"\/", r" ", str(self.query.query_target))

        with Formatter(self.query) as formatter:
            self.target = formatter(self.prepare_target())

    def prepare_target(self) -> t.Union[t.List[str], str]:
        """Format the query target based on directive parameters."""
        if isinstance(self.query.query_target, t.List):
            # Directive can accept multiple values in a single command.
            if self.directive.multiple:
                return self.directive.multiple_separator.join(self.query.query_target)
            # Target is an array of one, return single item.
            if len(self.query.query_target) == 1:
                return self.query.query_target[0]
            # Directive commands should be run once for each item in the target.

        return self.query.query_target

    def json(self, afi):
        """Return JSON version of validated query for REST devices."""
        self._log.debug("Building JSON query")
        return _json.dumps(
            {
                "query_type": self.query.query_type,
                "vrf": self.query.query_vrf.name,
                "afi": afi.protocol,
                "source": str(afi.source_address),
                "target": str(self.target),
            }
        )

    def format(self, command: str) -> t.Optional[str]:
        """Return formatted command for 'Scrape' endpoints (SSH).

        Return `None` for a built-in command that only sets a source address the device
        does not have.
        """
        if self.directive._hyperglass_builtin:
            # Built-ins run without a source clause when the device sets no source (#518).
            command = omit_source(command, unset_source_attrs(self.device.attrs))
            if command is None:
                return None
        keys = get_fmt_keys(command)
        attrs = {
            k: v for k, v in self.device.attrs.items() if k in keys and k not in ("target", "mask")
        }
        variables = self.directive.variables
        for key in [k for k in keys if k not in ("target", "mask") and k not in variables]:
            if key not in attrs:
                raise ConfigError(
                    ("Command '{c}' has attribute '{k}', which is missing from device '{d}'"),
                    level="danger",
                    c=self.directive.name,
                    k=key,
                    d=self.device.name,
                )

        mask = ipaddress.ip_address("255.255.255.255")
        try:
            network = ipaddress.ip_network(self.target)
            if network.version == 4 and network.network_address != network.broadcast_address:
                # Network is an IPv4 network with more than one host.
                mask = network.netmask
        except ValueError:
            pass

        # Values come only from the directive's configured choices. Quote them where a shell
        # parses the command.
        selected = getattr(self.query, "query_variables", None) or {}
        if self.device.platform in SHELL_PLATFORMS:
            # Built-in and custom templates are split the same way, which keeps trusted
            # operators such as the ArcOS pipeline.
            # Expand only trusted variable prefixes before splitting the template.
            # Selected values, targets and attributes are substituted after splitting.
            data = {**attrs, "target": self.target, "mask": mask}
            for name, variable in variables.items():
                if name in keys:
                    value = selected.get(name)
                    fragment = "" if value is None else variable.command + "{" + name + "}"
                    command = command.replace("{" + name + "}", fragment)
                    data[name] = value
            return format_shell(command, data)
        values = {
            name: variable.render(selected.get(name), quote=False)
            for name, variable in variables.items()
            if name in keys
        }
        return command.format(target=self.target, mask=mask, **attrs, **values)

    def queries(self):
        """Return queries for each enabled AFI.

        Also sets `fallbacks`: for each query, the command to run if the device rejects it.
        """
        query = []
        self.fallbacks: t.List[t.Optional[str]] = []

        rules = [r for r in self.directive.rules if r._passed is True]
        if len(rules) < 1:
            raise InputInvalid(
                error="No validation rules matched target '{target}'",
                target=self.query.query_target,
            )

        vrf = getattr(self.device, "vrf", None)
        os_version = getattr(self.device, "os_version", None)
        for rule in [r for r in self.directive.rules if r._passed is True]:
            fallbacks = []
            if vrf is not None and rule.vrf_commands:
                # The VRF name is validated on the device, so it is safe to insert as text.
                commands = [command.replace("{vrf}", vrf) for command in rule.vrf_commands]
            elif rule.fallback_os_version and version_matches(os_version, rule.fallback_os_version):
                # The device's version is known to reject the primary commands.
                commands = rule.fallback_commands
            else:
                commands = rule.commands
                fallbacks = rule.fallback_commands
            for index, command in enumerate(commands):
                formatted = self.format(command)
                if formatted is None:
                    continue
                query.append(formatted)
                self.fallbacks.append(
                    self.format(fallbacks[index]) if index < len(fallbacks) else None
                )
        self._log.bind(constructed_query=query).debug("Constructed query")
        return query


class Formatter:
    """Modify query target based on the device's NOS requirements and the query type."""

    def __init__(self, query: "Query") -> None:
        """Initialize target formatting."""
        self.query = query
        self.platform = query.device.platform
        self.query_type = getattr(query.directive, "query_kind", query.query_type)

    def __enter__(self):
        """Get the relevant formatter."""
        return self._get_formatter()

    def __exit__(self, exc_type, exc_value, exc_traceback):
        """Handle context exit."""
        if exc_type is not None:
            log.error(exc_traceback)
        pass

    def _get_formatter(self):
        if self.platform in JUNIPER_PLATFORMS:
            if self.query_type == "bgp_aspath":
                return self._with_formatter(self._juniper_bgp_aspath)
        if self.platform in ("bird", "bird_ssh"):
            if self.query_type == "bgp_aspath":
                return self._with_formatter(self._bird_bgp_aspath)
            if self.query_type == "bgp_community":
                return self._with_formatter(self._bird_bgp_community)
        if self.platform in MIKROTIK_PLATFORMS:
            if self.query_type in ("bgp_aspath", "bgp_community"):
                return self._with_formatter(self._mikrotik_bgp_pattern)
        if self.platform == "openbgpd" and self.query_type == "bgp_aspath":
            return self._with_formatter(self._openbgpd_bgp_aspath)
        if self.platform == "extreme_exos" and self.query_type == "bgp_community":
            return self._with_formatter(self._exos_bgp_community)
        return self._with_formatter(self._default)

    def _default(self, target: str) -> str:
        """Don't format targets by default."""
        if self.platform == "hp_comware" and self.query_type == "bgp_route":
            return self._comware_bgp_route(target)
        exact_prefix = (
            "aruba_aoscx",
            "dell_os10",
            "dell_force10",
            "paloalto_panos",
            "arrcus_arcos",
        )
        if self.platform in exact_prefix and self.query_type == "bgp_route":
            return str(ipaddress.ip_network(target, strict=False))
        return target

    def _comware_bgp_route(self, target: str) -> str:
        """Request exact-prefix detail instead of an ambiguous summary table."""
        network = ipaddress.ip_network(target, strict=False)
        return f"{network.network_address} {network.prefixlen}"

    def _with_formatter(self, formatter: t.Callable[[str], str]) -> FormatterCallback:
        result: FormatterCallback
        if isinstance(self.query.query_target, t.List):
            return lambda s: [formatter(i) for i in s] if isinstance(s, list) else formatter(s)
        result = lambda s: formatter(s)
        return result

    def _juniper_bgp_aspath(self, target: str) -> str:
        """Convert from Cisco AS_PATH format to Juniper format."""
        query = str(target)
        asns = re.findall(r"\d+", query)
        was_modified = False

        if bool(re.match(r"^\_", query)):
            # Replace `_65000` with `.* 65000`
            asns.insert(0, r".*")
            was_modified = True

        if bool(re.match(r".*(\_)$", query)):
            # Replace `65000_` with `65000 .*`
            asns.append(r".*")
            was_modified = True

        if was_modified:
            modified = " ".join(asns)
            log.bind(original=target, modified=modified).debug("Modified target")
            return modified

        return query

    def _bird_bgp_aspath(self, target: str) -> str:
        """Translate common Cisco ASN sequences without silently changing other regexes."""
        if not re.fullmatch(r"[\^_]?[0-9]+(?:_[0-9]+)*[_$]?", target):
            raise InputInvalid(target=target, error="BIRD supports ASN sequences with ^, $, and _")
        asns = re.findall(r"[0-9]+", target)
        if any(int(asn) > 0xFFFFFFFF for asn in asns):
            raise InputInvalid(target=target, error="ASN exceeds 32 bits")
        if not target.startswith("^"):
            asns.insert(0, "*")
        if not target.endswith("$"):
            asns.append("*")
        return "[= " + " ".join(asns) + " =]"

    def _bird_bgp_community(self, target: str) -> str:
        """Convert from standard community format to BIRD format."""
        if not re.fullmatch(r"[0-9]+:[0-9]+", target):
            raise InputInvalid(target=target, error="BIRD requires a standard ASN:value community")
        parts = target.split(":")
        return f"({','.join(parts)})"

    def _mikrotik_bgp_pattern(self, target: str) -> str:
        r"""Build a RouterOS ``where ~`` regex for an AS-path or community query.

        AS-path uses ``_`` as an element boundary; community is anchored between
        list separators or the ends of the community list. Each ``$`` anchor must reach
        the RouterOS console as ``\$`` so the console passes a literal ``$`` to
        the regex engine, which reads it as the end anchor. A bare ``$`` is taken
        as console variable interpolation and a doubled ``\\$`` as an escaped
        backslash; both fail the command with a syntax error. Do not double
        backslashes here. The target is already constrained to a safe charset by
        ``BuiltinDirective.validate_target``.
        """
        if self.query_type == "bgp_aspath":
            target = target.replace("_", "(^|[ ,]|$)")
        else:
            # For regex matching RouterOS 6 and 7 both join a community list with
            # `;`. The pattern also accepts `,` as a separator.
            target = "(^|[,;])" + target.replace(".", r"\.") + "([,;]|$)"
        return target.replace("$", r"\$")

    def _exos_bgp_community(self, target: str) -> str:
        """EXOS reads a standard community only as separate `AS : value` tokens."""
        if not re.fullmatch(r"[0-9]+:[0-9]+", target):
            raise InputInvalid(target=target, error="EXOS requires a standard ASN:value community")
        return target.replace(":", " : ")

    def _openbgpd_bgp_aspath(self, target: str) -> str:
        """Extract the ASN after a directive rule selects the matching AS operator."""
        asn = target.strip("_^$")
        if not asn.isdecimal() or int(asn) > 0xFFFFFFFF:
            raise InputInvalid(target=target, error="OpenBGPD requires a 32-bit ASN")
        return asn
