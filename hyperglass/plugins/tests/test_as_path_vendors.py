"""Every vendor reads confederations, AS_SETs and empty AS paths the same way.

The shared rule (`hyperglass.util.parse_as_path`): confederation segments are
dropped, AS_SET members are kept in order, and an empty path is local, so its
origin falls back to the parser's local AS or `primary_asn`.
"""

# Standard Library
import re
import json
from pathlib import Path

# Third Party
import pytest

# Project
from hyperglass.state import use_state
from hyperglass.models.parsing.huawei import HuaweiBGPTable
from hyperglass.models.parsing.mikrotik import MikrotikBGPTable
from hyperglass.plugins._builtin.bgp_route_dell import parse_dell
from hyperglass.plugins._builtin.bgp_route_aoscx import parse_aoscx
from hyperglass.plugins._builtin.bgp_route_arcos import parse_arcos
from hyperglass.plugins._builtin.bgp_route_panos import parse_panos
from hyperglass.plugins._builtin.bgp_route_comware import parse_comware
from hyperglass.plugins._builtin.bgp_route_fortinet import parse_fortinet

FIXTURES = Path(__file__).parent / "fixtures"

# (text path, expected ASNs, expected origin; None means the local fallback)
CASES = [
    ("(65001 65002) 64500 13335", [64500, 13335], 13335),
    ("(65001 65002)", [], None),
    ("64500 {1 2}", [64500, 1, 2], 2),
    ("64500 {1,2}", [64500, 1, 2], 2),
    ("(65001) 64500 {1.10 2}", [64500, 65546, 2], 2),
]
GARBAGE = ["64500 bogus", "64500 {1 2", "(65001 64500"]


def primary_asn() -> int:
    return int(use_state("params").primary_asn)


def dell(path: str):
    text = (FIXTURES / "dell-reference/os10-route4.txt").read_text()
    return parse_dell(text.replace("AS_PATH : 100", f"AS_PATH : {path}")).routes[0]


def aoscx(path: str):
    text = (FIXTURES / "aoscx-mirrored/route4.txt").read_text()
    old = "AS-Path                  : 1\n"
    return parse_aoscx(text.replace(old, f"AS-Path                  : {path}\n")).routes[0]


def comware(path: str):
    text = (FIXTURES / "comware-reference/route6.txt").read_text()
    return parse_comware(text.replace("AS-path         : 100", f"AS-path         : {path}")).routes[
        1
    ]


def fortinet(path: str):
    text = (FIXTURES / "firewall-reference/fortinet-multipath4-third-party.txt").read_text()
    return parse_fortinet(text.replace("  222\n", f"  {path}\n")).routes[0]


def panos(path: str):
    text = (FIXTURES / "firewall-reference/panos-route4.txt").read_text()
    return parse_panos(text.replace("200,100", path)).routes[1]


def huawei_brief4(path: str):
    text = (FIXTURES / "huawei-vrp/aspath4.txt").read_text()
    text = text.replace("65000 37239 13335i", f"{path}i".strip(), 1)
    return HuaweiBGPTable.parse_text(text).bgp_table().routes[0]


def huawei_brief6(path: str):
    text = (FIXTURES / "huawei-vrp/aspath6.txt").read_text()
    text = text.replace("65000 37497 13335i", f"{path}i".strip())
    return HuaweiBGPTable.parse_text(text).bgp_table().routes[0]


def huawei_detail(path: str):
    text = (FIXTURES / "huawei-vrp/route4.txt").read_text()
    text = text.replace("AS-path 65000 37239 13335,", f"AS-path {path or 'Nil'},")
    return HuaweiBGPTable.parse_text(text).bgp_table().routes[0]


def mikrotik(path: str):
    text = (
        " Ab   afi=ip contribution=active dst-address=203.0.113.0/24 routing-table=main"
        " gateway=198.51.100.1 distance=20 scope=40 target-scope=10"
        f' belongs-to="bgp-IP-198.51.100.1" .as-path="{path}" .origin=igp\n'
    )
    return MikrotikBGPTable.parse_text(text).bgp_table().routes[0]


def arcos_segments(path: str) -> list:
    """Build OpenConfig AS segments for a textual path."""
    kinds = {"(": "AS_CONFED_SEQUENCE", "{": "AS_SET", ")": "AS_SEQ", "}": "AS_SEQ"}
    segments, kind = [], "AS_SEQ"
    for token in re.findall(r"[(){}]|[^\s(){},]+", path):
        if token in kinds:
            kind = kinds[token]
        elif segments and segments[-1]["type"] == kind:
            segments[-1]["member"].append(token)
        else:
            segments.append({"type": kind, "member": [token]})
    return [{"state": segment} for segment in segments]


def arcos(path: str):
    data = json.loads((FIXTURES / "arcos-reference/route4.json").read_text())
    afi = data["network-instance"][0]["protocol"][0]["bgp"]["rib"]["afi-safi"][1]
    route = afi["ipv6-unicast"]["loc-rib"]["route"][0]
    route["state"]["as-path"]["as-segment"] = arcos_segments(path)
    return parse_arcos(json.dumps(data), "2001:db8::/32").routes[0]


VENDORS = {
    "dell": dell,
    "aoscx": aoscx,
    "comware": comware,
    "fortinet": fortinet,
    "panos": panos,
    "arcos": arcos,
    "huawei_brief4": huawei_brief4,
    "huawei_brief6": huawei_brief6,
    "huawei_detail": huawei_detail,
    "mikrotik": mikrotik,
}
# Parsers whose empty-path origin is the router's own AS rather than primary_asn.
# Brief VRP tables omit the local AS line, so they fall back to primary_asn.
LOCAL_AS = {"huawei_detail": 65008}


def test_arcos_segments_helper():
    assert arcos_segments("(65001 65002) 64500 {1,2}") == [
        {"state": {"type": "AS_CONFED_SEQUENCE", "member": ["65001", "65002"]}},
        {"state": {"type": "AS_SEQ", "member": ["64500"]}},
        {"state": {"type": "AS_SET", "member": ["1", "2"]}},
    ]


@pytest.mark.parametrize("vendor", VENDORS)
@pytest.mark.parametrize("path,expected,origin", CASES)
def test_confederations_and_sets(vendor, path, expected, origin):
    route = VENDORS[vendor](path)
    assert route.as_path == expected
    fallback = LOCAL_AS.get(vendor, primary_asn())
    assert route.source_as == (fallback if origin is None else origin)


@pytest.mark.parametrize("vendor", VENDORS)
def test_empty_path_is_local(vendor):
    path = {"fortinet": "Local", "comware": "(null)"}.get(vendor, "")
    route = VENDORS[vendor](path)
    assert route.as_path == []
    assert route.source_as == LOCAL_AS.get(vendor, primary_asn())


@pytest.mark.parametrize("vendor", ["dell", "aoscx", "comware", "fortinet", "panos"])
@pytest.mark.parametrize("path", GARBAGE)
def test_strict_plugins_reject_unknown_tokens(vendor, path):
    with pytest.raises(ValueError):
        VENDORS[vendor](path)
