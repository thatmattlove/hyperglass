"""Huawei VRP structured BGP route parsing tests."""

# flake8: noqa
# Standard Library
import typing as t

# Third Party
import pytest

# Project
from hyperglass.models.data.bgp_route import BGPRouteTable
from hyperglass.models.parsing.huawei import HuaweiBGPTable

if t.TYPE_CHECKING:
    from hyperglass.state import HyperglassState

# Representative `display bgp routing-table <prefix>` detail output: one best/
# selected (active) route and one valid-but-not-best route.
SAMPLE = """
 BGP local router ID : 192.0.2.1
 Local AS number : 64500
 Paths:   2 available, 1 best, 1 select

 BGP routing table entry information of 203.0.113.0/24:
 From: 198.51.100.1 (192.0.2.254)
 Route Duration: 0d00h05m12s
 Original nexthop: 198.51.100.1
 Community: 64500:100, 64500:200
 AS-path 64500 64501, origin igp, MED 0, localpref 100, pref-val 0, valid, external, best, select, pre 255

 BGP routing table entry information of 203.0.113.128/25:
 From: 198.51.100.2 (192.0.2.253)
 Route Duration: 0d00h01m00s
 Original nexthop: 198.51.100.2
 AS-path 64500 64999, origin incomplete, MED 10, localpref 90, pref-val 0, valid, external, pre 255
"""


@pytest.fixture
def state(seeded_state) -> "HyperglassState":
    """Initialize Redis-backed state with params for BGPRoute validation."""
    return seeded_state()


def test_huawei_bgp_route(state):
    table = HuaweiBGPTable.parse_text(SAMPLE).bgp_table()

    assert isinstance(table, BGPRouteTable), "Parsed result is not a BGPRouteTable"
    assert table.count == 2, f"Expected 2 routes, got {table.count}"

    by_prefix = {r.prefix: r for r in table.routes}
    assert set(by_prefix) == {"203.0.113.0/24", "203.0.113.128/25"}

    best = by_prefix["203.0.113.0/24"]
    assert best.active is True, "best+select route should be active"
    assert best.as_path == [64500, 64501], f"Bad as_path: {best.as_path}"
    assert best.source_as == 64501, "source_as should be the last (origin) ASN in the path"
    assert best.next_hop == "198.51.100.1"
    assert "64500:100" in best.communities

    other = by_prefix["203.0.113.128/25"]
    assert other.active is False, "non-best route should not be active"
    assert other.as_path == [64500, 64999]


def test_huawei_bgp_route_vrf_label(state):
    """The table reports the device's VRF, not `default` (#194)."""
    # Project
    from hyperglass.plugins._builtin.bgp_routestr_huawei import parse_huawei

    assert parse_huawei([SAMPLE], vrf="LAB").vrf == "LAB"
    assert parse_huawei([SAMPLE]).vrf == "default"


def test_huawei_no_matching_routes_returns_none(state):
    """A response with no routes gives no table, so the query reports no results (#196)."""
    # Project
    from hyperglass.plugins._builtin.bgp_routestr_huawei import parse_huawei

    header = "\n BGP local router ID : 192.0.2.1\n Local AS number : 64500\n"
    assert parse_huawei([header]) is None
    assert parse_huawei([header, SAMPLE]).count == 2
