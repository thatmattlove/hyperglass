"""The shared public unicast address check (#633)."""

# Standard Library
from ipaddress import ip_address

# Third Party
import pytest

# Project
from hyperglass.util.validation import public_unicast

PUBLIC = [
    "1.1.1.1",
    "8.8.8.8",
    "2606:4700:4700::1111",
    "2620:fe::fe",
    # IPv4-mapped, embedding a public IPv4 address.
    "::ffff:8.8.8.8",
]

NOT_PUBLIC = [
    # IPv4
    "0.0.0.0",  # noqa: S104 - an address under test, not a bind address
    "127.0.0.1",
    "10.0.0.1",
    "172.16.0.1",
    "192.168.1.1",
    "169.254.169.254",
    "100.64.0.1",
    "192.0.2.1",
    "198.18.0.1",
    "224.0.0.1",
    "233.252.0.1",
    "240.0.0.1",
    "255.255.255.255",
    # IPv6
    "::",
    "::1",
    "fc00::1",
    "fd00::1",
    "fe80::1",
    "fec0::1",  # Site-local: Python reports it as global.
    "ff02::1",
    "ff0e::1",  # Global-scope multicast: Python reports it as global.
    "2001:db8::1",
    "::8.8.8.8",  # Deprecated IPv4-compatible.
    "3fff::1",  # Documentation (RFC 9637): Python 3.12.3 reports it as global.
    "3fff:fff:ffff::1",
    "5f00::1",  # SRv6 SIDs (RFC 9602).
    # Scoped (zoned) addresses, even with a public address part.
    "fe80::1%eth0",
    "2606:4700:4700::1111%1",
    # IPv4-mapped with a non-public IPv4 address.
    "::ffff:10.0.0.1",
    "::ffff:127.0.0.1",
    "::ffff:169.254.169.254",
    "::ffff:224.0.0.1",
    # NAT64 well-known prefix, whatever it embeds: Python reports it as global.
    "64:ff9b::808:808",
    "64:ff9b::a00:1",
    "64:ff9b::7f00:1",
    "64:ff9b::a9fe:a9fe",
    # NAT64 local-use prefix, whatever it embeds.
    "64:ff9b:1::808:808",
    "64:ff9b:1::a00:1",
    # 6to4 and Teredo, whatever they embed.
    "2002:a00:1::",
    "2002:7f00:1::",
    "2002:808:808::",
    "2001:0:a00:1::",
    "2001:0:4136:e378:8000:63bf:3fff:fdd2",
    # Not addresses.
    "not-an-address",
    "",
]


@pytest.mark.parametrize("address", PUBLIC)
def test_public_addresses(address):
    assert public_unicast(address) is True
    assert public_unicast(ip_address(address)) is True


@pytest.mark.parametrize("address", NOT_PUBLIC)
def test_non_public_addresses(address):
    assert public_unicast(address) is False
    try:
        parsed = ip_address(address)
    except ValueError:
        return
    assert public_unicast(parsed) is False
