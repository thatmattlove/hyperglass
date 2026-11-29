"""Validation Utilities."""

# Standard Library
import re
import typing as t
from ipaddress import IPv4Address, IPv6Address, IPv6Network, ip_address

# Third Party
from netmiko.ssh_dispatcher import CLASS_MAPPER  # type: ignore

# Project
from hyperglass.constants import DRIVER_MAP, SUPPORTED_DRIVERS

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

    all_device_types = {*DRIVER_MAP.keys(), *CLASS_MAPPER.keys()}

    result = (False, None)

    if _type in all_device_types:
        result = (True, DRIVER_MAP.get(_type, "netmiko"))

    return result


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


def parse_as_path(value: t.Union[str, t.Sequence[t.Union[int, str]]]) -> t.List[int]:
    """Convert an AS path string or list to integer ASNs, skipping non-ASN tokens.

    Confederation segments in parentheses are internal to the confederation and are
    dropped. AS_SET members in brackets or braces are kept.
    """
    if not isinstance(value, str):
        return [asn for asn in (parse_asn(token) for token in value) if asn is not None]

    as_path = []
    confed_depth = 0
    for segment in re.findall(r"[()]|[^\s(),\[\]{}]+", value):
        if segment == "(":
            confed_depth += 1
        elif segment == ")":
            confed_depth = max(confed_depth - 1, 0)
        elif confed_depth == 0:
            asn = parse_asn(segment)
            if asn is not None:
                as_path.append(asn)
    return as_path
