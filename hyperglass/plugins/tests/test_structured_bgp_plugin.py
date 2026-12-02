"""The shared result loop and failure policy of the structured BGP route plugins."""

# Standard Library
import typing as t
from types import SimpleNamespace
from pathlib import Path

# Third Party
import pytest

# Project
from hyperglass.models.data import BGPRouteTable
from hyperglass.exceptions.private import ParsingError
from hyperglass.models.parsing.mikrotik import MikrotikBGPTable

# Local
from .. import _builtin
from .._builtin import (
    BGPRoutePluginFrr,
    BGPRoutePluginBird,
    BGPRoutePluginDell,
    BGPRoutePluginAOSCX,
    BGPRoutePluginOcNOS,
    BGPRoutePluginPANOS,
    BGPRoutePluginArista,
    BGPRoutePluginComware,
    BGPRoutePluginJuniper,
    BGPRoutePluginCiscoIOS,
    BGPRoutePluginFortinet,
    BGPRoutePluginOpenBGPD,
    BGPSTRRoutePluginHuawei,
    BGPRoutePluginExtremeEXOS,
    BGPSTRRoutePluginMikrotik,
)
from .._structured_bgp import StructuredBGPPlugin

FIXTURES = Path(__file__).parent / "fixtures"
COMMAND_ERROR = "% Invalid input detected at '^' marker."


def _query(plugin: StructuredBGPPlugin, structured: bool = True) -> SimpleNamespace:
    device = SimpleNamespace(structured_output=structured, vrf=None, platform=plugin.platforms[0])
    return SimpleNamespace(device=device)


def _bird_bad_local_pref() -> str:
    text = (FIXTURES / "bird-live" / "route4.txt").read_text()
    return text.replace("BGP.local_pref: 100", "BGP.local_pref: high", 1)


def _huawei_bad_asdot() -> str:
    return (FIXTURES / "huawei-vrp" / "aspath4-asdot.txt").read_text().replace("5.280", "5.70000")


# Platforms whose structured command prints readable text.
TEXT = [
    (BGPRoutePluginCiscoIOS, COMMAND_ERROR),
    (BGPRoutePluginExtremeEXOS, COMMAND_ERROR),
    (BGPRoutePluginBird, _bird_bad_local_pref()),
    (BGPSTRRoutePluginHuawei, _huawei_bad_asdot()),
    (BGPRoutePluginAOSCX, COMMAND_ERROR),
    (BGPRoutePluginComware, COMMAND_ERROR),
    (BGPRoutePluginDell, COMMAND_ERROR),
    (BGPRoutePluginFortinet, COMMAND_ERROR),
    (BGPRoutePluginOcNOS, COMMAND_ERROR),
    (BGPRoutePluginPANOS, COMMAND_ERROR),
]

# Platforms whose structured command prints JSON or XML.
MACHINE = [
    (BGPRoutePluginArista, "not json"),
    (BGPRoutePluginFrr, "not json"),
    (BGPRoutePluginOpenBGPD, "not json"),
    (BGPRoutePluginJuniper, "<rpc-reply><route-information>"),
]

ALL = [BGPSTRRoutePluginMikrotik, *(plugin for plugin, _ in TEXT + MACHINE)]


def test_every_structured_bgp_plugin_has_a_policy_test():
    """A new structured BGP plugin must be added to one of the lists above."""
    plugins = {
        obj
        for obj in vars(_builtin).values()
        if isinstance(obj, type) and issubclass(obj, StructuredBGPPlugin)
    }
    assert plugins == set(ALL)


@pytest.mark.parametrize(("plugin", "text"), TEXT, ids=lambda v: getattr(v, "__name__", ""))
def test_text_parse_failure_returns_the_device_text(plugin, text):
    """A readable reply the parser rejects is returned as text, as a text query would."""
    with pytest.raises(ParsingError):
        plugin.parse_output((text,), platform=plugin.model_fields["platforms"].default[0])
    output = (text,)
    instance = plugin()
    assert instance.process(output=output, query=_query(instance)) is output


def test_mikrotik_parse_failure_returns_the_device_text(monkeypatch):
    """The RouterOS parser skips lines it cannot read, so force a failure."""

    def fail(_):
        raise ValueError("unreadable")

    monkeypatch.setattr(MikrotikBGPTable, "parse_text", fail)
    output = ("Flags: X - disabled, A - active",)
    plugin = BGPSTRRoutePluginMikrotik()
    assert plugin.process(output=output, query=_query(plugin)) is output


@pytest.mark.parametrize(("plugin", "text"), MACHINE, ids=lambda v: getattr(v, "__name__", ""))
def test_machine_parse_failure_raises(plugin, text):
    """JSON or XML the parser rejects never reaches the user as text."""
    instance = plugin()
    with pytest.raises(ParsingError) as error:
        instance.process(output=(text,), query=_query(instance))
    assert error.value.message == "Error parsing response data"


@pytest.mark.parametrize("plugin", ALL, ids=lambda v: v.__name__)
def test_text_query_is_not_parsed(plugin):
    instance = plugin()
    output = ("text reply",)
    assert instance.process(output=output, query=_query(instance, structured=False)) is output


@pytest.mark.parametrize("plugin", ALL, ids=lambda v: v.__name__)
def test_parsed_output_is_passed_through(plugin):
    instance = plugin()
    table = BGPRouteTable(vrf="default", count=0, routes=[], winning_weight="high")
    assert instance.process(output=table, query=_query(instance)) is table


def _route(prefix: str) -> t.Dict[str, t.Any]:
    return {
        "prefix": prefix,
        "active": True,
        "age": -1,
        "weight": 0,
        "med": 0,
        "local_preference": 100,
        "as_path": [65000],
        "communities": [],
        "next_hop": "192.0.2.1",
        "source_rid": "",
        "peer_rid": "",
        "rpki_state": 3,
    }


class _Responses(StructuredBGPPlugin):
    """Read one prefix per response, an empty response as no routes."""

    platforms: t.Sequence[str] = ("test",)

    @classmethod
    def parse_response(cls, response: str, *, vrf: str, **_: t.Any) -> t.Optional[BGPRouteTable]:
        if response == "boom":
            raise RuntimeError("unexpected")
        if not response:
            return None
        return BGPRouteTable(vrf=vrf, count=1, routes=[_route(response)], winning_weight="high")


class _MachineResponses(_Responses):
    text_fallback: t.ClassVar[bool] = False


def test_empty_response_does_not_drop_the_next_one():
    """An empty first reply must not stop the loop (#448)."""
    table = _Responses.parse_output(("", "2001:db8::/32"), vrf="lab")
    assert [route.prefix for route in table.routes] == ["2001:db8::/32"]
    assert table.vrf == "lab"


def test_responses_are_merged():
    table = _Responses.parse_output(("192.0.2.0/24", "", "198.51.100.0/24"))
    assert table.count == 2
    assert {route.prefix for route in table.routes} == {"192.0.2.0/24", "198.51.100.0/24"}


def test_no_routes_is_none():
    assert _Responses.parse_output(("", "")) is None


def test_any_parse_error_becomes_a_parsing_error():
    with pytest.raises(ParsingError) as error:
        _Responses.parse_output(("192.0.2.0/24", "boom"))
    assert error.value.message == "Error parsing response data"
    assert isinstance(error.value.__cause__, RuntimeError)


def test_failure_policy_follows_text_fallback():
    output = ("boom",)
    text = _Responses()
    assert text.process(output=output, query=_query(text)) is output
    machine = _MachineResponses()
    with pytest.raises(ParsingError):
        machine.process(output=output, query=_query(machine))


def test_device_vrf_labels_the_table():
    plugin = _Responses()
    query = _query(plugin)
    query.device.vrf = "customer-a"
    assert plugin.process(output=("192.0.2.0/24",), query=query).vrf == "customer-a"


def test_base_class_is_exported():
    """Plugin authors import the base class from the public package."""
    # Project
    from hyperglass.plugins import StructuredBGPPlugin as Exported
    from hyperglass.plugins import __all__ as exported

    assert Exported is StructuredBGPPlugin
    assert "StructuredBGPPlugin" in exported


def _fallbacks(platform: str) -> float:
    # Third Party
    from prometheus_client import REGISTRY

    labels = {"platform": platform}
    return REGISTRY.get_sample_value("hyperglass_structured_fallbacks_total", labels) or 0.0


def test_text_fallback_is_counted():
    """A reply returned as text after a parse failure counts by platform."""
    plugin = BGPRoutePluginCiscoIOS()
    query = _query(plugin)
    query.device.platform = "cisco_xr"
    before = _fallbacks("cisco_xr")
    output = (COMMAND_ERROR,)
    assert plugin.process(output=output, query=query) is output
    assert _fallbacks("cisco_xr") == before + 1


def test_parsed_reply_and_raised_error_are_not_counted():
    """Only a text fallback counts: not a parsed reply, and not a JSON error."""
    before = _fallbacks("test")
    plugin = _Responses()
    assert plugin.process(output=("192.0.2.0/24",), query=_query(plugin)).count == 1
    machine = _MachineResponses()
    with pytest.raises(ParsingError):
        machine.process(output=("boom",), query=_query(machine))
    assert _fallbacks("test") == before
