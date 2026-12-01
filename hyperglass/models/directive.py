"""Generic command models."""

# Standard Library
import re
import shlex
import typing as t
from ipaddress import IPv4Network, IPv6Network, ip_address, ip_network

# Third Party
from pydantic import (
    Field,
    FilePath,
    PrivateAttr,
    IPvAnyNetwork,
    field_validator,
    model_validator,
)

# Project
from hyperglass.log import log
from hyperglass.types import Series
from hyperglass.settings import Settings
from hyperglass.exceptions.private import InputValidationError

# Local
from .main import MultiModel, HyperglassModel, HyperglassUniqueModel
from .fields import Action

StringOrArray = t.Union[str, t.List[str]]
Condition = t.Union[str, None]
RuleValidation = t.Union[t.Literal["ipv4", "ipv6", "pattern"], None]
PassedValidation = t.Union[bool, None]
IPFamily = t.Literal["ipv4", "ipv6"]
RuleTypeAttr = t.Literal["ipv4", "ipv6", "pattern", "none"]


class Input(HyperglassModel):
    """Base input field."""

    _type: PrivateAttr
    description: str

    @property
    def is_select(self) -> bool:
        """Determine if this field is a select field."""
        return self._type == "select"

    @property
    def is_text(self) -> bool:
        """Determine if this field is an input/text field."""
        return self._type == "text"


class Text(Input):
    """Text/input field model."""

    _type: PrivateAttr = PrivateAttr("text")
    validation: t.Optional[str] = None


class Option(HyperglassModel):
    """Select option model."""

    name: t.Optional[str] = None
    description: t.Optional[str] = None
    value: str


class Select(Input):
    """Select field model."""

    _type: PrivateAttr = PrivateAttr("select")
    options: t.List[Option]


class VariableItem(HyperglassModel):
    """One allowed value of a directive variable."""

    name: t.Optional[str] = None
    value: t.Optional[str] = None
    description: t.Optional[str] = None

    @model_validator(mode="after")
    def validate_value(self) -> "VariableItem":
        """Use the name as the value when no value is set."""
        if self.value is None:
            self.value = self.name
        if not self.value:
            raise ValueError("A variable item needs a 'name' or a 'value'")
        if self.name is None:
            self.name = self.value
        return self


class Variable(HyperglassModel):
    """An optional command variable with a fixed set of allowed values."""

    name: t.Optional[str] = None
    command: str = ""
    required: bool = False
    items: t.List[VariableItem] = Field(min_length=1)

    def render(self, value: t.Optional[str], *, quote: bool) -> str:
        """Render the command fragment for a selected value, or nothing."""
        if value is None:
            return ""
        return self.command + (shlex.quote(value) if quote else value)


_VERSION_CLAUSE = re.compile(r"^\s*(<=|>=|==|<|>)\s*(\d+(?:\.\d+)*)\s*$")
_VERSION_OPERATORS: t.Dict[str, t.Callable[[t.Tuple[int, ...], t.Tuple[int, ...]], bool]] = {
    "<": lambda a, b: a < b,
    "<=": lambda a, b: a <= b,
    ">": lambda a, b: a > b,
    ">=": lambda a, b: a >= b,
    "==": lambda a, b: a == b,
}


def version_tuple(version: str) -> t.Tuple[int, ...]:
    """Read the leading dotted numbers of a vendor version, so `15.9(3)M6` is `(15, 9)`."""
    match = re.match(r"\s*(\d+(?:\.\d+)*)", version)
    if match is None:
        raise ValueError(f"'{version}' does not start with a version number")
    return tuple(int(part) for part in match.group(1).split("."))


def validate_version_spec(spec: str) -> str:
    """Check a comma-separated version filter such as `<16` or `>=12,<16`."""
    for clause in spec.split(","):
        if _VERSION_CLAUSE.match(clause) is None:
            raise ValueError(f"Invalid version filter '{spec}'")
    return spec


def version_matches(version: t.Optional[str], spec: str) -> bool:
    """Return whether a device's software version meets every clause of a filter."""
    if not version:
        return False
    actual = version_tuple(version)
    for clause in spec.split(","):
        operator, value = _VERSION_CLAUSE.match(clause).groups()
        wanted = tuple(int(part) for part in value.split("."))
        # Compare only as many parts as the filter names, so `15.9` equals `==15`.
        if not _VERSION_OPERATORS[operator](actual[: len(wanted)], wanted):
            return False
    return True


# Device attributes that built-in commands use only for a source address clause. A device
# that does not set one runs the built-in without that clause, and the device selects the
# source address (#518).
OPTIONAL_SOURCE_ATTRS = ("source4", "source6")

# An option word and its value placeholder, such as ` source {source4}`, ` -I {source4}`
# or ` src-address={source4}`.
_SOURCE_CLAUSE = re.compile(r"\s+[^\s{}]+(?:\s+|=)\{(source4|source6)\}")


def unset_source_attrs(attrs: t.Mapping[str, str]) -> t.Set[str]:
    """Return the optional source attributes that a device does not set or leaves empty."""
    return {key for key in OPTIONAL_SOURCE_ATTRS if not str(attrs.get(key) or "").strip()}


def omit_source(command: str, unset: t.Iterable[str]) -> t.Optional[str]:
    """Remove the source clause of each unset source attribute from a built-in command.

    Return `None` for a command that only sets the source and has no `{target}`, such as
    FortiOS `execute ping-options source {source4}`, because the caller must not send it.
    """
    unset = set(unset)
    if not any("{" + key + "}" in command for key in unset):
        return command
    if "{target}" not in command:
        return None
    return _SOURCE_CLAUSE.sub(lambda m: "" if m.group(1) in unset else m.group(0), command)


class Rule(HyperglassModel):
    """Base rule."""

    _type: RuleTypeAttr = "none"
    _passed: PassedValidation = PrivateAttr(None)
    condition: Condition
    action: Action = "permit"
    commands: t.List[str] = Field([], alias="command")
    # Commands for a device with a `vrf`, where `{vrf}` is the VRF name.
    vrf_commands: t.List[str] = Field([], alias="vrf_command")
    # Commands for older software that rejects `commands`. A device whose `os_version` meets
    # `fallback_os_version` runs them directly. Otherwise they run when the device rejects
    # the matching command.
    fallback_commands: t.List[str] = Field([], alias="fallback_command")
    fallback_os_version: t.Optional[str] = None

    @field_validator("fallback_os_version")
    def validate_fallback_os_version(cls, value: t.Optional[str]) -> t.Optional[str]:
        """Check the version filter syntax."""
        return value if value is None else validate_version_spec(value)

    @model_validator(mode="after")
    def validate_fallback(self) -> "Rule":
        """Require fallback commands when a version filter selects them."""
        if self.fallback_os_version and not self.fallback_commands:
            raise ValueError("'fallback_os_version' needs 'fallback_command'")
        return self

    @field_validator("commands", "vrf_commands", "fallback_commands", mode="before")
    def validate_commands(cls, value: t.Union[str, t.List[str]]) -> t.List[str]:
        """Ensure commands is a list."""
        if isinstance(value, str):
            return [value]
        return value

    def validate_target(self, target: str, *, multiple: bool) -> bool:
        """Validate a query target (Placeholder signature)."""
        raise NotImplementedError(
            f"{self._type} rule does not implement a 'validate_target()' method"
        )


IPV6_ZONE_PATTERN = re.compile(r"[A-Za-z0-9-]+")
# Not `is_link_local`: newer Python releases also count IPv4-mapped 169.254.0.0/16.
IPV4_LINK_LOCAL = IPv4Network("169.254.0.0/16")
IPV6_LINK_LOCAL = IPv6Network("fe80::/10")

_UINT16 = 0xFFFF
_UINT32 = 0xFFFFFFFF


def _uint(value: str, maximum: int) -> bool:
    return value.isdecimal() and int(value) <= maximum


def _extended_community_error(value: str) -> t.Optional[str]:
    """Check the `ADMIN:VALUE` part of an extended community (RFC 4360, RFC 5668)."""
    admin, _, number = value.partition(":")
    if not number.isdecimal():
        return "An extended community needs one administrator and one value"
    if admin.count(".") == 3:
        try:
            ip_address(admin)
        except ValueError:
            return "The extended community administrator is not an IPv4 address"
        maximum = _UINT16
    elif admin.count(".") == 1:
        # asdot notation names a 4-octet ASN.
        if not all(_uint(part, _UINT16) for part in admin.split(".")):
            return "Each asdot ASN half must be 0-65535"
        maximum = _UINT16
    elif _uint(admin, _UINT16):
        maximum = _UINT32
    elif _uint(admin, _UINT32):
        maximum = _UINT16
    else:
        return "The extended community administrator is not an ASN or IPv4 address"
    if int(number) > maximum:
        return f"The extended community value must be 0-{maximum} for this administrator"
    return None


def community_error(value: str) -> t.Optional[str]:
    """Return why a BGP community is malformed or out of range, or `None` (#441).

    Accepted forms: a 32-bit community number; standard `ASN16:VALUE16`; large
    `ASN32:VALUE32:VALUE32`; and extended `target:` or `origin:` followed by
    `ASN16:VALUE32`, `ASN32:VALUE16` (plain or asdot) or `IPv4:VALUE16`.
    """
    # A leading zero would reach the device command as typed (`065000:0100`).
    if any(len(part) > 1 and part.startswith("0") for part in re.split(r"[:.]", value)):
        return "Community numbers must not have leading zeros"
    kind, _, rest = value.partition(":")
    if kind in ("target", "origin"):
        return _extended_community_error(rest)
    parts = value.split(":")
    if not all(part.isdecimal() for part in parts):
        return "Only extended communities may contain an IPv4 address or asdot ASN"
    if len(parts) == 1:
        return None if _uint(value, _UINT32) else "A community number must be 0-4294967295"
    if len(parts) == 2:
        if all(_uint(part, _UINT16) for part in parts):
            return None
        return "Standard community parts must be 0-65535"
    if len(parts) == 3:
        if all(_uint(part, _UINT32) for part in parts):
            return None
        return "Large community parts must be 0-4294967295"
    return "A community has at most three parts"


def is_link_local(target: IPvAnyNetwork) -> bool:
    """Return whether the whole target prefix is link-local."""
    network = IPV4_LINK_LOCAL if target.version == 4 else IPV6_LINK_LOCAL
    return target.subnet_of(network)


def zone_allowed(target: IPvAnyNetwork, *, allow_link_local: bool = False) -> bool:
    """Return whether a zoned target may be queried (#439).

    A zone lets a visitor choose the router interface for the query, so zones are refused
    unless the rule sets `allow_link_local`. Even then only a link-local host address may
    carry one: a zone on a prefix or a global address has no valid use.
    """
    return (
        allow_link_local
        and target.prefixlen == target.max_prefixlen
        and target.network_address in IPV6_LINK_LOCAL
    )


def refused_class(
    target: IPvAnyNetwork,
    *,
    allow_loopback: bool = False,
    allow_unspecified: bool = False,
    allow_link_local: bool = False,
    allow_reserved: bool = False,
) -> t.Optional[str]:
    """Return the address class that refuses the target, or `None` (#173).

    The classes follow Python's `ipaddress` flags, which hold for a prefix only when the
    whole prefix is in the class. Loopback and unspecified are checked first, so `::1` and
    `::` need only `allow_loopback` or `allow_unspecified`, although IPv6 `::/8` is also
    reserved. Documentation ranges, such as 192.0.2.0/24, are not reserved. Link-local is
    IPv4 169.254.0.0/16 and IPv6 fe80::/10, so fe80::/64 is link-local and ::/0 is not. A
    zone is checked before any class, so no other option admits it (#439). Without options,
    every class is refused.
    """
    if getattr(target.network_address, "scope_id", None) is not None:
        return None if zone_allowed(target, allow_link_local=allow_link_local) else "Zoned"
    if target.is_loopback:
        return None if allow_loopback else "Loopback"
    if target.is_unspecified:
        return None if allow_unspecified else "Unspecified"
    if is_link_local(target):
        return None if allow_link_local else "Link-local"
    if target.is_reserved and not allow_reserved:
        return "Reserved"
    return None


class RuleWithIP(Rule):
    """Base IP-based rule."""

    condition: t.Union[IPv4Network, IPv6Network]
    allow_reserved: bool = False
    allow_unspecified: bool = False
    allow_loopback: bool = False
    allow_link_local: bool = False
    ge: int
    le: int

    def __init__(self, **kw) -> None:
        super().__init__(**kw)
        if self.condition.network_address.version == 4:
            self._type = "ipv4"
        else:
            self._type = "ipv6"

    def membership(self, target: IPvAnyNetwork, network: IPvAnyNetwork) -> bool:
        """Check if IP address belongs to network."""
        _log = log.bind(target=str(target), network=str(network))
        _log.debug("Checking target membership")
        if (
            network.network_address <= target.network_address
            and network.broadcast_address >= target.broadcast_address
        ):
            _log.debug("Target membership verified")
            return True
        return False

    def in_range(self, target: IPvAnyNetwork) -> bool:
        """Verify if target prefix length is within ge/le threshold."""
        if target.prefixlen <= self.le and target.prefixlen >= self.ge:
            log.bind(target=str(target), range=f"{self.ge!s}-{self.le!s}").debug(
                "Target is in range"
            )
            return True

        return False

    def refused_class(self, target: IPvAnyNetwork) -> t.Optional[str]:
        """Return the address class that refuses the target under this rule's options."""
        return refused_class(
            target,
            allow_loopback=self.allow_loopback,
            allow_unspecified=self.allow_unspecified,
            allow_link_local=self.allow_link_local,
            allow_reserved=self.allow_reserved,
        )

    def zone_allowed(self, target: IPvAnyNetwork) -> bool:
        """Return whether this rule's options allow a zoned target."""
        return zone_allowed(target, allow_link_local=self.allow_link_local)

    def validate_target(self, target: str, *, multiple: bool) -> bool:
        """Validate an IP address target against this rule's conditions."""

        if isinstance(target, t.List):
            if len(target) > 1:
                self._passed = False
                raise InputValidationError(error="Target must be a single value", target=target)
            target = target[0]

        try:
            # Attempt to use IP object factory to create an IP address object
            valid_target = ip_network(target)

        except ValueError as err:
            raise InputValidationError(error=str(err), target=target) from err

        # `ipaddress` accepts any character in an IPv6 zone, including a line break
        # that would start a second command on the device (#243).
        zone = getattr(valid_target.network_address, "scope_id", None)
        if zone is not None and not IPV6_ZONE_PATTERN.fullmatch(zone):
            self._passed = False
            raise InputValidationError(
                error="IPv6 zone may contain only letters, digits and hyphens", target=target
            )

        if valid_target.version != self.condition.version:
            log.bind(target=str(target), condition=str(self.condition)).debug(
                "Mismatching IP version"
            )
            return False

        is_member = self.membership(valid_target, self.condition)
        in_range = self.in_range(valid_target)

        if all((is_member, in_range, self.action == "permit")):
            refused = self.refused_class(valid_target)
            if refused is not None:
                self._passed = False
                raise InputValidationError(
                    error="{kind} targets are not allowed", target=target, kind=refused
                )
            self._passed = True
            return True

        if is_member and not in_range:
            self._passed = False
            raise InputValidationError(
                error="Prefix-length is not within range {ge}-{le}",
                target=target,
                ge=self.ge,
                le=self.le,
            )

        if is_member and self.action == "deny":
            self._passed = False
            raise InputValidationError(
                error="Member of denied network '{network}'",
                target=target,
                network=str(self.condition),
            )

        return False


class RuleWithIPv4(RuleWithIP):
    """A rule by which to evaluate an IPv4 target."""

    _type: RuleTypeAttr = "ipv4"
    condition: IPv4Network
    ge: int = Field(0, ge=0, le=32)
    le: int = Field(32, ge=0, le=32)


class RuleWithIPv6(RuleWithIP):
    """A rule by which to evaluate an IPv6 target."""

    _type: RuleTypeAttr = "ipv6"
    condition: IPv6Network
    ge: int = Field(0, ge=0, le=128)
    le: int = Field(128, ge=0, le=128)


class RuleWithPattern(Rule):
    """A rule validated by a regular expression pattern."""

    _type: RuleTypeAttr = "pattern"
    condition: str

    def validate_target(self, target: str, *, multiple: bool) -> str:  # noqa: C901
        """Validate a string target against configured regex patterns."""

        def validate_single_value(value: str) -> t.Union[bool, BaseException]:
            if self.condition == "*":
                pattern = re.compile(".+", re.IGNORECASE)
            else:
                pattern = re.compile(self.condition, re.IGNORECASE)
            is_match = pattern.match(value)

            if is_match and self.action == "permit":
                return True
            if is_match and self.action == "deny":
                return InputValidationError(target=value, error="Denied")
            return False

        if isinstance(target, t.List):
            for result in (validate_single_value(v) for v in target):
                if isinstance(result, BaseException):
                    self._passed = False
                    raise result
                if result is False:
                    self._passed = False
                    return result
            self._passed = True
            return True

        result = validate_single_value(target)

        if isinstance(result, BaseException):
            self._passed = False
            raise result
        self._passed = result
        return result


class RuleWithoutValidation(Rule):
    """A rule with no validation."""

    _type: RuleTypeAttr = "none"
    condition: None = None

    def validate_target(self, target: str, *, multiple: bool) -> t.Literal[True]:
        """Don't validate a target. Always returns `True`."""
        self._passed = True
        return True


RuleType = t.Union[
    RuleWithIPv4,
    RuleWithIPv6,
    RuleWithPattern,
    RuleWithoutValidation,
]


class Directive(HyperglassUniqueModel, unique_by=("id", "table_output")):
    """A directive contains commands that can be run on a device, as long as defined rules are met."""

    _hyperglass_builtin: bool = PrivateAttr(False)

    id: str
    name: str
    rules: t.List[RuleType] = [RuleWithoutValidation()]
    field: t.Union[Text, Select, None]
    info: t.Optional[FilePath] = None
    plugins: t.List[str] = []
    table_output: t.Optional[str] = None
    groups: t.List[str] = []
    multiple: bool = False
    multiple_separator: str = " "
    variables: t.Dict[str, Variable] = {}
    # Whether the UI may keep this directive's results: in the browser's query history,
    # and in share links (#559). `False` keeps its output out of both.
    retain: bool = True

    @field_validator("variables")
    @classmethod
    def validate_variable_names(cls, variables: t.Dict[str, Variable]) -> t.Dict[str, Variable]:
        """Variable names must be template identifiers and must not shadow built-in keys."""
        for name in variables:
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) or name in ("target", "mask"):
                raise ValueError(f"Invalid variable name '{name}'")
        return variables

    def validate_variables(self, values: t.Dict[str, str]) -> t.Dict[str, str]:
        """Accept only configured variables and configured values."""
        for name, value in values.items():
            variable = self.variables.get(name)
            if variable is None:
                raise InputValidationError(
                    error="Unknown variable '{name}'", target=name, name=name
                )
            if value not in (item.value for item in variable.items):
                raise InputValidationError(
                    error="'{value}' is not an allowed value for '{name}'",
                    target=value,
                    value=value,
                    name=name,
                )
        for name, variable in self.variables.items():
            if variable.required and name not in values:
                raise InputValidationError(error="'{name}' is required", target=name, name=name)
        return values

    @field_validator("rules", mode="before")
    @classmethod
    def validate_rules(cls, rules: t.List[t.Dict[str, t.Any]]):
        """Initialize the correct rule type based on condition value."""
        out_rules: t.List[RuleType] = []
        for rule in rules:
            if isinstance(rule, dict):
                condition = rule.get("condition")
                if condition is None:
                    out_rules.append(RuleWithoutValidation(**rule))
                else:
                    try:
                        condition_net = ip_network(condition)
                        if condition_net.version == 4:
                            out_rules.append(RuleWithIPv4(**rule))
                        if condition_net.version == 6:
                            out_rules.append(RuleWithIPv6(**rule))
                    except ValueError:
                        out_rules.append(RuleWithPattern(**rule))
            elif isinstance(rule, Rule):
                out_rules.append(rule)
        return out_rules

    def validate_target(self, target: t.Union[t.List[str], str]) -> bool:
        """Validate a target against all configured rules.

        A directive with `multiple` validates each target of a list on its own (#576). The
        device runs one command with the targets joined, so they must match the same rule.
        """
        if isinstance(target, list) and self.multiple:
            if len(target) == 0:
                raise InputValidationError(error="No matched validation rules", target=target)
            matched = [self.matching_rule(value) for value in target]
            if any(rule is not matched[0] for rule in matched):
                for rule in matched:
                    rule._passed = False
                raise InputValidationError(
                    error="Targets must match the same rule", target=", ".join(target)
                )
            return True
        self.matching_rule(target)
        return True

    def matching_rule(self, target: t.Union[t.List[str], str]) -> Rule:
        """Return the first rule that accepts a target, or raise an error."""
        has_ip_rules = any(isinstance(rule, RuleWithIP) for rule in self.rules)
        for rule in self.rules:
            valid = rule.validate_target(target, multiple=self.multiple)
            if valid is True:
                if has_ip_rules and not isinstance(rule, RuleWithIP):
                    self.check_address_class(rule, target)
                return rule
            continue
        raise InputValidationError(error="No matched validation rules", target=target)

    def check_address_class(self, rule: Rule, target: t.Union[t.List[str], str]) -> None:
        """Refuse an IP target that a rule other than an IP rule accepted (#495).

        The `allow_*` options belong to IP rules, and are checked only by an IP rule that
        contains the target and accepts it. A target that no IP rule contains could otherwise
        reach a later pattern rule or a rule without validation, which accepted it whatever its
        class; a rule placed before the IP rules accepts targets before they are checked. In a
        directive with IP rules, such a target gets the IP rule defaults: zoned, loopback,
        unspecified, link-local and reserved targets are refused.
        """
        for value in target if isinstance(target, list) else [target]:
            try:
                network = ip_network(value, strict=False)
            except ValueError:
                continue
            refused = refused_class(network)
            if refused is not None:
                rule._passed = False
                raise InputValidationError(
                    error="{kind} targets are not allowed", target=value, kind=refused
                )

    def normalize_target(self, target: t.Union[t.List[str], str]) -> t.Union[t.List[str], str]:
        """Canonicalize explicit IP prefixes before validation and execution."""
        if not any(isinstance(rule, RuleWithIP) for rule in self.rules):
            return target

        def normalize(value: str) -> str:
            # Return the parsed address, so the command is built from it and not from
            # the text the client sent (#243).
            try:
                if "/" not in value:
                    return str(ip_address(value))
                return ip_network(value, strict=False).with_prefixlen
            except ValueError:
                return value

        if isinstance(target, list):
            return [normalize(value) for value in target]
        return normalize(target)

    @property
    def field_type(self) -> t.Literal["text", "select", None]:
        """Get the linked field type."""
        if self.field is None:
            return None
        if self.field.is_select:
            return "select"
        if self.field.is_text or self.field.is_ip:
            return "text"
        return None

    @field_validator("plugins")
    def validate_plugins(cls: "Directive", plugins: t.List[str]) -> t.List[str]:
        """Validate and register configured plugins."""
        plugin_dir = Settings.app_path / "plugins"

        if plugin_dir.exists():
            # Path objects whose file names match configured file names, should work
            # whether or not file extension is specified.
            matching_plugins = (
                f
                for f in plugin_dir.iterdir()
                if f.name.split(".")[0] in (p.split(".")[0] for p in plugins)
            )
            return [str(f) for f in matching_plugins]
        return []

    def frontend(self: "Directive") -> t.Dict[str, t.Any]:
        """Prepare a representation of the directive for the UI."""

        value = {
            "id": self.id,
            "name": self.name,
            "field_type": self.field_type,
            "groups": self.groups,
            "description": self.field.description if self.field is not None else "",
            "info": None,
            "retain": self.retain,
            "multiple": self.multiple,
        }

        if self.info is not None:
            with self.info.open() as md:
                value["info"] = md.read()

        if self.field is not None and self.field.is_select:
            value["options"] = [o.export_dict() for o in self.field.options if o is not None]

        value["variables"] = [
            {
                "id": name,
                "name": variable.name or name,
                "required": variable.required,
                "options": [item.export_dict() for item in variable.items],
            }
            for name, variable in self.variables.items()
        ]

        return value


class BuiltinDirective(Directive, unique_by=("id", "table_output", "platforms")):
    """Natively-supported directive."""

    _hyperglass_builtin: bool = PrivateAttr(True)
    platforms: Series[str] = []

    @property
    def query_kind(self) -> str:
        """Return the query kind independently of the vendor and output variant."""
        for kind in ("bgp_aspath", "bgp_community", "bgp_route", "traceroute", "ping"):
            if self.id.endswith((f"_{kind}__", f"_{kind}_table__")):
                return kind
        return ""

    def validate_target(self, target: str) -> bool:
        """Reject command syntax in built-in BGP targets before rule validation."""
        self.validate_target_syntax(target)
        return super().validate_target(target)

    def validate_target_syntax(self, target: t.Union[t.List[str], str]) -> None:
        """Reject command syntax in built-in BGP targets, without rule validation."""
        targets = target if isinstance(target, list) else [target]
        for value in targets:
            if self.query_kind == "bgp_aspath":
                valid = re.fullmatch(r"[0-9_\^$.\[\]()+*?|{}, -]+", value)
            elif self.query_kind == "bgp_community":
                valid = re.fullmatch(r"(?:(?:target|origin):)?[0-9]+(?:[.:][0-9]+)*", value)
            else:
                continue
            if not valid or len(value) > 256:
                raise InputValidationError(error="Invalid BGP target syntax", target=value)
            if self.query_kind == "bgp_community":
                reason = community_error(value)
                if reason is not None:
                    raise InputValidationError(error=reason, target=value)


DirectiveT = t.Union[BuiltinDirective, Directive]


class Directives(MultiModel[Directive], model=Directive, unique_by="id"):
    """Collection of directives."""

    def device_builtins(
        self,
        *,
        platform: str,
        table_output: t.Union[bool, t.Callable[[str], bool]],
        vrf: bool = False,
    ):
        """Get builtin directives for a device.

        A device with a VRF only gets the built-ins that have a VRF form for every rule.
        Table-output variants are never offered on their own: a directive whose query kind
        is structured gets its table variant in place of the plain one, otherwise the plain
        one. `table_output` is that decision, for every kind or per query kind.
        """
        wants_table = table_output if callable(table_output) else lambda _kind: table_output
        table_ids = {directive.table_output for directive in self if directive.table_output}
        selected = (
            self.table_if_available(directive) if wants_table(directive.query_kind) else directive
            for directive in self
            if directive._hyperglass_builtin is True
            and platform in getattr(directive, "platforms", ())
            and directive.id not in table_ids
        )
        return Directives(
            *(
                directive
                for directive in selected
                if not vrf or all(rule.vrf_commands for rule in directive.rules)
            )
        )

    def table_if_available(self, directive: "Directive") -> "Directive":
        """Get the table-output variant of a directive if it exists."""
        for _directive in self:
            if _directive.id == directive.table_output:
                return _directive
        return directive

    def text_if_available(self, directive: "Directive") -> "Directive":
        """Get the plain built-in whose table-output variant is `directive`, if any."""
        for _directive in self:
            if _directive._hyperglass_builtin is True and _directive.table_output == directive.id:
                return _directive
        return directive

    @classmethod
    def new(cls, /, *raw_directives: t.Dict[str, t.Any]) -> "Directives":
        """Create a new Directives collection from raw directive configurations."""
        directives = (
            Directive(id=name, **directive)
            for raw_directive in raw_directives
            for name, directive in raw_directive.items()
        )
        return Directives(*directives)
