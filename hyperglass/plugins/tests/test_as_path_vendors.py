"""Every vendor reads confederations, AS_SETs and empty AS paths the same way.

The shared rule (`hyperglass.util.parse_as_path`): confederation segments are
dropped, AS_SET members are kept in order, and an empty path is local, so its
origin falls back to the parser's local AS or `primary_asn`. A path that ends in
an AS_SET has no single origin AS (RFC 6811 section 2), so its origin is 0.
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
    # A trailing AS_SET: the origin is NONE, reported as 0 (#701).
    ("64500 {1 2}", [64500, 1, 2], 0),
    ("64500 {1,2}", [64500, 1, 2], 0),
    ("(65001) 64500 {1.10 2}", [64500, 65546, 2], 0),
    # An AS_SET before the last segment leaves the origin known.
    ("64500 {1 2} 13335", [64500, 1, 2, 13335], 13335),
    # FRR-style confederation set: its private ASNs must not become the origin.
    ("[65001 65002] 222", [222], 222),
    ("[65001 65002]", [], None),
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
    kinds = {"(": "AS_CONFED_SEQUENCE", "[": "AS_CONFED_SET", "{": "AS_SET"}
    kinds.update({")": "AS_SEQ", "]": "AS_SEQ", "}": "AS_SEQ"})
    segments, kind = [], "AS_SEQ"
    for token in re.findall(r"[()\[\]{}]|[^\s()\[\]{},]+", path):
        if token in kinds:
            kind = kinds[token]
        elif segments and segments[-1]["type"] == kind:
            segments[-1]["member"].append(token)
        else:
            segments.append({"type": kind, "member": [token]})
    return [{"state": segment} for segment in segments]


def arcos_with(segments: list):
    data = json.loads((FIXTURES / "arcos-reference/route4.json").read_text())
    afi = data["network-instance"][0]["protocol"][0]["bgp"]["rib"]["afi-safi"][1]
    route = afi["ipv6-unicast"]["loc-rib"]["route"][0]
    route["state"]["as-path"]["as-segment"] = segments
    return parse_arcos(json.dumps(data), "2001:db8::/32").routes[0]


def arcos(path: str):
    return arcos_with(arcos_segments(path))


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
    assert route.as_set_origin is (origin == 0)


@pytest.mark.parametrize("vendor", VENDORS)
def test_empty_path_is_local(vendor):
    path = {"fortinet": "Local", "comware": "(null)"}.get(vendor, "")
    route = VENDORS[vendor](path)
    assert route.as_path == []
    assert route.source_as == LOCAL_AS.get(vendor, primary_asn())


@pytest.mark.parametrize(
    "vendor", ["dell", "aoscx", "comware", "fortinet", "panos", "huawei_detail"]
)
@pytest.mark.parametrize("path", GARBAGE)
def test_strict_plugins_reject_unknown_tokens(vendor, path):
    with pytest.raises(ValueError):
        VENDORS[vendor](path)


@pytest.mark.parametrize(
    "segment",
    [
        # The type on the enclosing segment, the members in its state.
        {"type": "AS_CONFED_SEQUENCE", "state": {"member": [65001, 65002]}},
        # The type in config, the members in state.
        {"config": {"type": "AS_CONFED_SET"}, "state": {"member": [65001, 65002]}},
    ],
)
def test_arcos_confederation_type_outside_members(segment):
    route = arcos_with([segment, {"state": {"type": "AS_SEQ", "member": [64500, 13335]}}])
    assert route.as_path == [64500, 13335]
    assert route.source_as == 13335


@pytest.mark.parametrize(
    "segments,expected",
    [
        # Members only in state, the OpenConfig shape (as-segment has no config).
        ([{"state": {"type": "AS_SEQ", "member": [64500, 13335]}}], [64500, 13335]),
        # Members only in config.
        ([{"config": {"type": "AS_SEQ", "member": [64500, 13335]}}], [64500, 13335]),
        # The same members in both are counted once.
        (
            [
                {
                    "config": {"type": "AS_SEQ", "member": [64500, 13335]},
                    "state": {"type": "AS_SEQ", "member": [64500, 13335]},
                }
            ],
            [64500, 13335],
        ),
        # State is the operational value, so it wins when the two differ.
        (
            [
                {
                    "config": {"type": "AS_SEQ", "member": [64999]},
                    "state": {"type": "AS_SEQ", "member": [64500, 13335]},
                }
            ],
            [64500, 13335],
        ),
        # A state without members falls back to the config members.
        (
            [{"config": {"member": [64500, 13335]}, "state": {"type": "AS_SEQ"}}],
            [64500, 13335],
        ),
        # An AS_SET listed in both is counted once.
        (
            [
                {"state": {"type": "AS_SEQ", "member": [64500]}},
                {
                    "config": {"type": "AS_SET", "member": [1, 2]},
                    "state": {"type": "AS_SET", "member": [1, 2]},
                },
                {"state": {"type": "AS_SEQ", "member": [13335]}},
            ],
            [64500, 1, 2, 13335],
        ),
        # A keyed segment (OpenConfig 0.9.0+) with both containers.
        (
            [
                {
                    "index": 0,
                    "config": {"index": 0, "type": "AS_SEQ", "member": [64500, 13335]},
                    "state": {"index": 0, "type": "AS_SEQ", "member": [64500, 13335]},
                }
            ],
            [64500, 13335],
        ),
        # Members on the segment itself and in its state are counted once.
        (
            [{"type": "AS_SEQ", "member": [64500, 13335], "state": {"member": [64500, 13335]}}],
            [64500, 13335],
        ),
        # Members on the segment itself and in its config are counted once.
        (
            [{"type": "AS_SEQ", "member": [64500, 13335], "config": {"member": [64500, 13335]}}],
            [64500, 13335],
        ),
        # A confederation listed in both is still dropped.
        (
            [
                {
                    "config": {"type": "AS_CONFED_SEQUENCE", "member": [65001]},
                    "state": {"type": "AS_CONFED_SEQUENCE", "member": [65001]},
                },
                {
                    "config": {"type": "AS_SEQ", "member": [64500, 13335]},
                    "state": {"type": "AS_SEQ", "member": [64500, 13335]},
                },
            ],
            [64500, 13335],
        ),
    ],
)
def test_arcos_segment_members_from_state_or_config(segments, expected):
    route = arcos_with(segments)
    assert route.as_path == expected
    assert route.source_as == expected[-1]


@pytest.mark.parametrize(
    "kind", ["AS_SET", "openconfig-bgp-types:AS_SET", "oc-bgpt:AS_SET"], ids=str
)
def test_arcos_trailing_set_has_no_origin(kind):
    """A trailing OpenConfig AS_SET has no single origin AS, however its type is spelled."""
    route = arcos_with(
        [
            {"state": {"type": "AS_SEQ", "member": [64500]}},
            {"state": {"type": kind, "member": [1, 2]}},
            {"state": {"type": "AS_CONFED_SET", "member": [65001]}},
        ]
    )
    assert route.as_path == [64500, 1, 2]
    assert route.as_set_origin is True
    assert route.source_as == 0


def test_huawei_detail_origin_without_space():
    text = (FIXTURES / "huawei-vrp/route4.txt").read_text()
    text = text.replace("AS-path 65000 37239 13335, origin igp", "AS-path 65000 13335,origin igp")
    route = HuaweiBGPTable.parse_text(text).routes[0]
    assert route.as_path == [65000, 13335]
    assert route.origin == "igp"


@pytest.mark.parametrize(
    "path,expected",
    [
        # ASN 0 is reserved and never part of a path (RFC 7607).
        ("0", []),
        ("65000,0,13335", [65000, 13335]),
        # RouterOS separates ASNs with commas, inside a segment too.
        ("(65001,65002),64500", [64500]),
    ],
)
def test_mikrotik_paths(path, expected):
    route = mikrotik(path)
    assert route.as_path == expected
    assert route.source_as == (expected[-1] if expected else primary_asn())


def test_fortinet_aggregator_suffix_stays_text():
    """A path line with an aggregator note is not a bare AS path; keep the device text."""
    with pytest.raises(ValueError):
        fortinet("222, (aggregated by 222 10.0.0.1)")
