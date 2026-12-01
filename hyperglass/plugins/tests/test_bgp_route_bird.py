"""BIRD BGP route parsing tests, using text captured from the lab BIRD router."""

# Standard Library
import typing as t
from types import SimpleNamespace
from pathlib import Path

# Third Party
import pytest

# Project
from hyperglass.models.data.bgp_route import BGPRouteTable

# Local
from ._fixtures import MockDevice
from .._builtin.bgp_route_bird import BGPRoutePluginBird

FIXTURES = Path(__file__).parent / "fixtures" / "bird-live"


def _process(name: str, vrf: t.Optional[str] = None):
    return _process_text((FIXTURES / name).read_text(), vrf)


def _process_text(text: str, vrf: t.Optional[str] = None):
    device = MockDevice(
        name="lab-bird",
        address="127.0.0.1",
        group="Test Network",
        credential={"username": "", "password": ""},
        platform="bird",
        structured_output=True,
        attrs={"source4": "192.0.2.1", "source6": "2001:db8::1"},
    )
    if vrf is not None:
        # The BIRD built-ins have no VRF form, so config keeps them off a device with a
        # VRF. Set it after validation to check the plugin still passes it through.
        device = device.model_copy(update={"vrf": vrf})
    query = type("Query", (), {"device": device})
    return BGPRoutePluginBird().process(output=(text,), query=query)


@pytest.mark.parametrize(
    "name,prefix,count",
    (("route4.txt", "1.1.1.0/24", 13), ("route6.txt", "2606:4700::/44", 11)),
)
def test_bird_route(name, prefix, count):
    result = _process(name)

    assert isinstance(result, BGPRouteTable)
    assert result.count == count
    assert {route.prefix for route in result.routes} == {prefix}
    assert sum(route.active for route in result.routes) == 1
    assert all(route.as_path[0] == 65000 and route.next_hop for route in result.routes)
    assert result.routes[0].communities


@pytest.mark.parametrize("name", ("route4.txt", "route6.txt"))
@pytest.mark.parametrize("vrf,label", ((None, "default"), ("LAB", "LAB")))
def test_bird_route_vrf_label(name, vrf, label):
    # The table is labelled with the device VRF, like the other parsers (#637).
    assert _process(name, vrf).vrf == label


@pytest.mark.parametrize("name", ("aspath4.txt", "community4.txt"))
def test_bird_filtered_routes(name):
    result = _process(name)

    assert len({route.prefix for route in result.routes}) == 5
    if name == "aspath4.txt":
        assert all(13335 in route.as_path for route in result.routes)
    else:
        assert all("37195:302" in route.communities for route in result.routes)


def test_bird_large_community_and_med():
    route = _process("large_community.txt").routes[0]

    assert route.communities == ["65000:100", "65000:1:1"]
    assert route.med == 5
    assert route.as_path == [65000]


def test_bird_repeated_community_is_listed_once():
    """BIRD prints a community as often as the route carries it (#654)."""
    text = (FIXTURES / "large_community.txt").read_text()
    text = text.replace("(65000,100)", "(65000,100) (65000,200) (65000,100)")

    assert _process_text(text).routes[0].communities == ["65000:100", "65000:200", "65000:1:1"]


def test_bird_empty_result():
    assert _process("empty.txt") is None


@pytest.mark.parametrize("kind", ["bgp_route", "bgp_aspath", "bgp_community"])
@pytest.mark.parametrize(
    "text", ["BIRD 1.6.8 ready.\n", "BIRD 2.16.1 ready.\nTable master4:\n", ""]
)
def test_bird_text_empty_reply_is_not_a_banner(kind, text):
    device = MockDevice(
        name="bird",
        address="192.0.2.1",
        platform="bird",
        structured_output=False,
        credential={"username": "lg", "password": ""},
        attrs={"source4": "192.0.2.1", "source6": "2001:db8::1"},
    )
    plugin = BGPRoutePluginBird()
    assert f"__hyperglass_bird_{kind}__" in plugin.directives
    assert plugin.process(output=(text,), query=SimpleNamespace(device=device)) is None


@pytest.mark.parametrize("name", ["route4.txt", "route6.txt", "aspath4.txt", "community4.txt"])
def test_bird_text_routes_are_preserved(name):
    device = SimpleNamespace(
        platform="bird",
        structured_output=False,
        has_directives=lambda *args: True,
    )
    output = ((FIXTURES / name).read_text(),)
    result = BGPRoutePluginBird().process(output=output, query=SimpleNamespace(device=device))
    assert result == output


def test_bird_unrecognized_text_is_not_discarded():
    device = SimpleNamespace(
        platform="bird",
        structured_output=False,
        has_directives=lambda *args: True,
    )
    output = ("BIRD 2.0.7 ready.\nAccess denied",)
    result = BGPRoutePluginBird().process(output=output, query=SimpleNamespace(device=device))
    assert result == output


def test_bird_as_set_origin():
    """A path that ends in an AS_SET has no single origin AS (RFC 6811 section 2, #701)."""
    text = (FIXTURES / "route4.txt").read_text()
    assert "BGP.as_path: 65000 37239 13335\n" in text
    text = text.replace(
        "BGP.as_path: 65000 37239 13335\n", "BGP.as_path: 65000 37239 {13335 64512}\n", 1
    )
    route = next(r for r in _process_text(text).routes if r.as_path == [65000, 37239, 13335, 64512])
    assert route.as_set_origin is True
    assert route.source_as == 0
