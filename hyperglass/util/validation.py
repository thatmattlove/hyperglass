"""Validation Utilities."""

# Standard Library
import re
import typing as t
from ipaddress import IPv4Address, IPv6Address, IPv6Network, ip_address

# Third Party
from netmiko.ssh_dispatcher import CLASS_MAPPER  # type: ignore

# Project
from hyperglass.constants import DRIVER_MAP, SCRAPE_HELPERS, SUPPORTED_DRIVERS

# Every platform a device may set: the hyperglass driver platforms and the Netmiko device types.
ALL_DEVICE_TYPES = frozenset({*DRIVER_MAP.keys(), *CLASS_MAPPER.keys()})

# Never public, whatever Python's tables say: the NAT64 well-known prefix (RFC 6052),
# which Python counts as global, the NAT64 local-use prefix (RFC 8215), and the
# documentation prefix 3fff::/20 (RFC 9637), which Python 3.12.3 counts as global.
_NOT_PUBLIC_IPV6 = (
    IPv6Network("64:ff9b::/96"),
    IPv6Network("64:ff9b:1::/48"),
    IPv6Network("3fff::/20"),
)


def validate_platform(_type: str) -> t.Tuple[bool, t.Union[None, str]]:
    """Validate device type is supported."""

    result = (False, None)

    if _type in ALL_DEVICE_TYPES:
        result = (True, DRIVER_MAP.get(_type, "netmiko"))

    return result


def normalize_platform(platform: t.Any) -> t.Any:
    """Return the platform key that a `SCRAPE_HELPERS` alias stands for, else the platform."""
    return SCRAPE_HELPERS.get(platform, platform)


def get_driver(_type: str, driver: t.Optional[str]) -> str:
    """Determine the appropriate driver for a device."""

    if driver is None:
        # If no driver is set, use the driver map with netmiko as
        # fallback.
        return DRIVER_MAP.get(_type, "netmiko")

    if driver in SUPPORTED_DRIVERS:
        # If a driver is set and it is valid, allow it.
        return driver

    # Otherwise, fail validation.
    raise ValueError("{} is not a supported driver.".format(driver))


def public_unicast(address: t.Union[str, IPv4Address, IPv6Address]) -> bool:
    """Whether an address is a public unicast address.

    Use this before disclosing, resolving or looking up an address that came from
    outside. IPv4-mapped addresses are judged by the IPv4 address they embed. Scoped
    IPv6 addresses, site-local `fec0::/10`, multicast and NAT64 are rejected although
    Python counts them as global, and 6to4 and Teredo whatever they embed. Anything
    that is not an address is rejected.
    """
    if isinstance(address, str):
        try:
            address = ip_address(address)
        except ValueError:
            return False
    if isinstance(address, IPv6Address):
        if address.scope_id is not None or address.is_site_local:
            return False
        if address.sixtofour is not None or address.teredo is not None:
            return False
        if any(address in network for network in _NOT_PUBLIC_IPV6):
            return False
        if address.ipv4_mapped is not None:
            address = address.ipv4_mapped
    return address.is_global and not (
        address.is_multicast or address.is_reserved or address.is_link_local
    )


def resolve_hostname(
    hostname: str,
) -> t.Generator[t.Union["IPv4Address", "IPv6Address"], None, None]:
    """Resolve a hostname via DNS/hostfile."""
    # Standard Library
    from socket import gaierror, getaddrinfo

    # Project
    from hyperglass.log import log

    log.bind(hostname=hostname).debug("Ensuring hostname is resolvable")

    ip4 = None
    ip6 = None
    try:
        res = getaddrinfo(hostname, None)
        for sock in res:
            if sock[0].value == 2 and ip4 is None:
                ip4 = ip_address(sock[4][0])
            elif sock[0].value in (10, 30) and ip6 is None:
                ip6 = ip_address(sock[4][0])
    except (gaierror, ValueError, IndexError) as err:
        log.debug(str(err))
        pass

    yield ip4
    yield ip6


def parse_asn(value: t.Union[int, str]) -> t.Optional[int]:
    """Convert an asplain or asdot ASN to an integer.

    Returns `None` for anything that is not an ASN, such as origin codes or
    AS_SET and confederation delimiters.
    """
    if isinstance(value, int):
        return value if 0 <= value <= 4294967295 else None
    value = value.strip()
    if value.isdecimal():
        asn = int(value)
        return asn if asn <= 4294967295 else None
    high, sep, low = value.partition(".")
    if sep and high.isdecimal() and low.isdecimal():
        high_value, low_value = int(high), int(low)
        if high_value <= 65535 and low_value <= 65535:
            return high_value * 65536 + low_value
    return None


# AS path segment delimiters. Parentheses enclose a confederation sequence and braces
# an AS_SET. Square brackets enclose a confederation set on FRR and OpenBGPD (and the
# Quagga-derived CLIs) and the router's own local AS on Junos; neither is part of
# the path the route was received with.
AS_PATH_SEGMENTS = {"(": ")", "[": "]", "{": "}"}
# Segments whose members are dropped from the path.
AS_PATH_HIDDEN = {")", "]"}


def _parse_as_list(value: t.Sequence[t.Union[int, str]], *, strict: bool) -> t.List[int]:
    """Read one ASN per item of an already split AS path."""
    as_path = [parse_asn(token) for token in value]
    if strict and None in as_path:
        raise ValueError(f"Invalid AS path: {value!r}")
    return [asn for asn in as_path if asn is not None]


def _parse_as_text(value: str, *, strict: bool) -> t.Tuple[t.List[int], bool]:
    """Read a printed AS path, dropping hidden segments.

    Also return whether the last ASN kept is an AS_SET member.
    """
    as_path = []
    closers = []
    in_set = False
    for token in re.findall(r"[()\[\]{}]|[^\s(),\[\]{}]+", value):
        if token in AS_PATH_SEGMENTS:
            closers.append(AS_PATH_SEGMENTS[token])
        elif token in AS_PATH_SEGMENTS.values():
            if closers and closers[-1] == token:
                closers.pop()
            elif strict:
                raise ValueError(f"Unbalanced AS path segment: {value!r}")
        elif (asn := parse_asn(token)) is not None:
            if not AS_PATH_HIDDEN.intersection(closers):
                as_path.append(asn)
                in_set = "}" in closers
        elif strict:
            raise ValueError(f"Invalid AS path token {token!r}: {value!r}")
    if strict and closers:
        raise ValueError(f"Unbalanced AS path segment: {value!r}")
    return as_path, in_set


# FRR's JSON `community.list` spells well-known communities in camelCase while its
# CLI and `community.string` use the hyphenated names (bgpd/bgp_community.c).
_FRR_JSON_COMMUNITY_NAMES = {
    "noExport": "no-export",
    "noAdvertise": "no-advertise",
    "localAs": "local-AS",
    "noPeer": "no-peer",
    "gracefulShutdown": "graceful-shutdown",
    "acceptown": "accept-own",
    "acceptownnexthop": "accept-own-nexthop",
    "llgrStale": "llgr-stale",
    "noLlgr": "no-llgr",
    "routeFilterTranslatedV4": "route-filter-translated-v4",
    "routeFilterV4": "route-filter-v4",
    "routeFilterTranslatedV6": "route-filter-translated-v6",
    "routeFilterV6": "route-filter-v6",
}

# Well-known community names as vendors print them, compared case-insensitively
# with `_` read as `-`: FRR and Cisco (`local-AS`, `gshut`), Junos
# (`no-export-subconfed`), OpenBGPD (`NO_EXPORT`, `DOWNGRADE`) and FRR's JSON list.
_WELL_KNOWN_COMMUNITIES = frozenset(
    (
        "internet",
        "no-export",
        "no-advertise",
        "local-as",
        "no-export-subconfed",
        "no-peer",
        "nopeer",
        "blackhole",
        "graceful-shutdown",
        "gshut",
        "accept-own",
        "accept-own-nexthop",
        "llgr-stale",
        "no-llgr",
        "route-filter-translated-v4",
        "route-filter-v4",
        "route-filter-translated-v6",
        "route-filter-v6",
        "downgrade",
        *(name.lower() for name in _FRR_JSON_COMMUNITY_NAMES),
    )
)

# Huawei prints an extended community as `RT <64501 : 1>`: a type word, then the
# value in angle brackets with spaces around the colon.
_TYPED_BRACKET = re.compile(r"(?<![\w-])([A-Za-z]\w*)(\s*)<([^<>]*)>")
_BRACKET = re.compile(r"<([^<>]*)>")
_SPACED_COLON = re.compile(r"\s*:\s*")
_PLACEHOLDERS = ("none", "(null)")


def is_community(value: str) -> bool:
    """Tell whether one token looks like a BGP community.

    True for numeric standard, large and 32-bit communities, Junos' `large:` form,
    typed extended communities (`RT:65000:1`, `target:192.0.2.1:100`) and the
    well-known names in `_WELL_KNOWN_COMMUNITIES`.
    """
    if re.fullmatch(r"\d+(?::\d+){0,2}", value):
        return True
    if re.fullmatch(r"[A-Za-z][\w-]*:\S*\d\S*", value):
        return True
    return value.lower().replace("_", "-") in _WELL_KNOWN_COMMUNITIES


def _typed_bracket(match: re.Match) -> str:
    """Join `RT <64501 : 1>` or `RT<64501:1>` into `RT:64501:1`."""
    kind, gap, inner = match.groups()
    if gap and not re.search(r"\s:\s", inner):
        # `internet <65000:1>` is two communities, not a typed one.
        return match[0]
    return f"{kind}:{_SPACED_COLON.sub(':', inner.strip())}"


def _normalise_community(token: str) -> t.Optional[str]:
    token = token.strip()
    if not token.strip(":.") or token.lower() in _PLACEHOLDERS:
        return None
    token = token.removeprefix("large:")
    return _FRR_JSON_COMMUNITY_NAMES.get(token, token)


def parse_communities(
    value: t.Union[None, str, t.Iterable[t.Union[str, int]]],
) -> t.List[str]:
    """Read BGP communities from a device's community text or list.

    Keeps every community form as the device spells it: standard (`65000:1`),
    large (`65000:1:2`), extended (`RT:65000:1`, `target:192.0.2.1:100`) and
    well-known names (`no-export`, `local-AS`, `NO_EXPORT_SUBCONFED`). Text is
    split on whitespace and commas, after Huawei's angle brackets are removed
    (`<65000:1>`, `RT <64501 : 1>` as `RT:64501:1`). A list holds values the
    device already separated, so each element is kept whole. Junos' `large:`
    prefix is removed, FRR's JSON names get FRR's CLI spelling, and `none`,
    `(null)` and `...` placeholders are dropped.

    The communities attribute is a set (RFC 1997, RFC 4360, RFC 8092), so a
    community repeated after this normalisation is dropped, keeping the
    first-seen order.
    """
    if value is None:
        return []
    if isinstance(value, str):
        text = _TYPED_BRACKET.sub(_typed_bracket, value)
        text = _BRACKET.sub(lambda m: f" {_SPACED_COLON.sub(':', m[1].strip())} ", text)
        tokens = re.split(r"[\s,]+", text)
    else:
        tokens = [str(item) for item in value]
    communities = (_normalise_community(token) for token in tokens)
    return list(dict.fromkeys(c for c in communities if c))


def split_communities(values: t.Iterable[str]) -> t.Tuple[t.List[str], t.List[str]]:
    """Split parsed communities into standard and large, and extended.

    Standard (`65000:1`), large (`65000:1:2`), 32-bit numeric and well-known
    named communities stay in the first list. Every other value, such as Junos'
    `target:65000:1` or `origin:192.0.2.1:100`, is an extended community (RFC 4360).
    """
    communities: t.List[str] = []
    extended: t.List[str] = []
    for value in values:
        if re.fullmatch(r"\d+(?::\d+){0,2}", value) or (
            value.lower().replace("_", "-") in _WELL_KNOWN_COMMUNITIES
        ):
            communities.append(value)
        else:
            extended.append(value)
    return communities, extended


def parse_as_path(
    value: t.Union[str, t.Sequence[t.Union[int, str]]], *, strict: bool = False
) -> t.List[int]:
    """Convert an AS path string or list to integer ASNs.

    Confederation segments in parentheses and square brackets are internal to the
    confederation and are dropped, as is a Junos local AS in square brackets. AS_SET
    members in braces are kept. Commas and whitespace both separate ASNs. A list is
    read as one ASN per item, without segments.

    By default, tokens that are not ASNs (such as origin codes) are skipped. With
    `strict`, any such token or an unbalanced segment raises `ValueError`, for parsers
    that refuse an unfamiliar format rather than risk misreading it.
    """
    if not isinstance(value, str):
        return _parse_as_list(value, strict=strict)
    return _parse_as_text(value, strict=strict)[0]


def as_path_ends_in_set(value: t.Union[str, t.Sequence[t.Union[int, str]]]) -> bool:
    """Tell whether a printed AS path ends in an AS_SET, as in `64500 {1 2}`.

    Such a route has no single origin AS: RFC 6811 section 2 gives it the origin
    NONE. The path is read as `parse_as_path` reads it, so a confederation segment
    is never the end of the path. A list has no segments and never ends in a set.
    """
    if not isinstance(value, str):
        return False
    return _parse_as_text(value, strict=False)[1]
