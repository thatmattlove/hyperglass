"""BGPRoute reports the same origin AS and communities on every platform."""

# Third Party
import pytest

# Project
from hyperglass.state import use_state
from hyperglass.models.data import bgp_route
from hyperglass.models.config.params import Params
from hyperglass.models.data.bgp_route import BGPRoute

ROUTE = {
    "prefix": "192.0.2.0/24",
    "active": True,
    "age": 1,
    "weight": 0,
    "med": 0,
    "local_preference": 100,
    "communities": [],
    "next_hop": "198.51.100.1",
    "source_rid": "",
    "peer_rid": "",
    "rpki_state": 3,
}


@pytest.mark.parametrize(
    "as_path,supplied,expected",
    [
        pytest.param([64500, 64501, 64502], 0, 64502, id="last-asn"),
        # An aggregator or neighbour AS from the parser never overrides the path.
        pytest.param([64500, 64501], 64500, 64501, id="ignores-parser-value"),
        # Empty path: a local ASN the parser supplied (e.g. the router's own AS) wins.
        pytest.param([], 64999, 64999, id="empty-path-parser-local-asn"),
    ],
)
def test_origin_is_last_asn_in_path(as_path, supplied, expected):
    route = BGPRoute(**ROUTE, as_path=as_path, source_as=supplied)
    assert route.source_as == expected


def test_empty_path_without_local_asn_uses_primary_asn():
    route = BGPRoute(**ROUTE, as_path=[])
    assert route.source_as == int(use_state("params").primary_asn)


def test_unknown_as_path_has_no_origin():
    """`None` from the parser: the output held no AS path, so the origin is unknown."""
    route = BGPRoute(**ROUTE, as_path=[], source_as=None)
    assert route.source_as == 0


@pytest.mark.parametrize("supplied", [0, None, 64999])
def test_as_set_origin_is_unknown(supplied):
    """A path that ends in an AS_SET has no single origin AS (RFC 6811 section 2, #701)."""
    route = BGPRoute(
        **ROUTE, as_path=[65000, 64999, 13335, 64512], as_set_origin=True, source_as=supplied
    )
    assert route.as_path == [65000, 64999, 13335, 64512]
    assert route.source_as == 0


def test_as_set_origin_defaults_to_false():
    route = BGPRoute(**ROUTE, as_path=[64500, 64501])
    assert route.as_set_origin is False
    assert route.source_as == 64501


def _route(**fields):
    return BGPRoute(**{**ROUTE, "as_path": [64500], **fields})


def test_repeated_communities_are_listed_once():
    """Parsers that join several community lists may repeat a value (#654)."""
    route = _route(communities=["65000:2", "65000:1:1", "65000:2", "no-export", "65000:1:1"])
    assert route.communities == ["65000:2", "65000:1:1", "no-export"]


def test_repeated_communities_are_named_once(monkeypatch):
    params = Params(structured={"communities": {"mode": "name", "names": {"65000:1": "Peer"}}})
    monkeypatch.setattr(bgp_route, "use_state", lambda _: params)
    route = _route(communities=["65000:1", "65000:2", "65000:1"])
    assert route.communities == ["65000:1,Peer", "65000:2"]
