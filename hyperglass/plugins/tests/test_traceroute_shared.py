"""One source name and one failure policy for every built-in traceroute plugin."""

# Standard Library
from types import SimpleNamespace

# Third Party
import pytest

# Project
from hyperglass.exceptions.private import ParsingError
from hyperglass.plugins._traceroute import parse_traceroute
from hyperglass.models.data.traceroute import TracerouteResult
from hyperglass.plugins._builtin.trace_route_frr import TraceroutePluginFrr, parse_frr_traceroute
from hyperglass.plugins._builtin.trace_route_os9 import TraceroutePluginOS9
from hyperglass.plugins._builtin.trace_route_huawei import (
    TraceroutePluginHuawei,
    parse_huawei_traceroute,
)
from hyperglass.plugins._builtin.trace_route_mikrotik import (
    TraceroutePluginMikrotik,
    parse_mikrotik_traceroute,
)
from hyperglass.plugins._builtin.trace_route_standard import TraceroutePluginStandard

PLUGINS = {
    TraceroutePluginFrr: "traceroute to 192.0.2.9 (192.0.2.9), 30 hops max\n 1  198.51.100.1  0.221 ms\n",
    TraceroutePluginHuawei: " traceroute to 192.0.2.9, max hops 30\n 1 198.51.100.1 1 ms\n",
    TraceroutePluginMikrotik: (
        " #  ADDRESS        LOSS  SENT  LAST     AVG   BEST  WORST  STD-DEV\n"
        " 0  198.51.100.1   0%       3  15.8ms   15.8  15.8  15.9         0\n"
    ),
    TraceroutePluginStandard: " 1  198.51.100.1  0.221 ms\n",
    TraceroutePluginOS9: " 1  198.51.100.1  0.221 ms\n",
}

DEVICE_ERROR = "% Invalid input detected at '^' marker."


def _query(structured=True):
    device = SimpleNamespace(structured_output=structured, name="Edge Router 1")
    return SimpleNamespace(query_target="192.0.2.9", device=device)


@pytest.mark.parametrize("plugin", PLUGINS)
def test_source_is_the_device_name(plugin):
    result = plugin().process(output=(PLUGINS[plugin],), query=_query())
    assert isinstance(result, TracerouteResult)
    assert result.source == "Edge Router 1"
    assert result.target == "192.0.2.9"
    assert result.hops[0].ip_address == "198.51.100.1"


@pytest.mark.parametrize("plugin", PLUGINS)
def test_unparsed_output_returns_the_device_text(plugin):
    instance = plugin()
    output = (DEVICE_ERROR,)
    assert instance.process(output=output, query=_query()) == instance.clean(output)


@pytest.mark.parametrize("plugin", PLUGINS)
def test_text_mode_returns_the_device_text(plugin):
    instance = plugin()
    output = (PLUGINS[plugin],)
    assert instance.process(output=output, query=_query(False)) == instance.clean(output)


@pytest.mark.parametrize(
    "parse", [parse_frr_traceroute, parse_huawei_traceroute, parse_mikrotik_traceroute]
)
def test_no_hops_is_a_parsing_error(parse):
    with pytest.raises(ParsingError):
        parse(DEVICE_ERROR, "192.0.2.9", "Edge Router 1")


def test_parser_exception_becomes_a_parsing_error():
    def broken(text, target, source):
        raise KeyError("hops")

    with pytest.raises(ParsingError) as error:
        parse_traceroute(("1 x",), "192.0.2.9", "Edge Router 1", broken)
    assert isinstance(error.value.__cause__, KeyError)
