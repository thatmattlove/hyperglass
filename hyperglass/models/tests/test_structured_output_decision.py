"""Decide in one place whether a query returns structured output (#634).

`Structured.enabled_for(kind)` holds the global opt-out, `Query.device.structured_output`
combines it with the device's own setting, and every consumer trusts that answer.
"""

# Standard Library
from types import SimpleNamespace

# Third Party
import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

# Project
from hyperglass.state import hooks, use_state
from hyperglass.models.api import Query
from hyperglass.cli.onboard.check import check_config
from hyperglass.exceptions.private import StateError
from hyperglass.models.config.params import Params
from hyperglass.models.config.devices import Devices
from hyperglass.models.data.bgp_route import BGPRouteTable
from hyperglass.models.data.traceroute import TracerouteResult
from hyperglass.models.config.structured import Structured
from hyperglass.plugins._builtin.trace_route_frr import TraceroutePluginFrr
from hyperglass.plugins._builtin.trace_route_huawei import TraceroutePluginHuawei
from hyperglass.plugins._builtin.bgp_route_enrichment import ZBgpRouteEnrichment
from hyperglass.plugins._builtin.trace_route_mikrotik import TraceroutePluginMikrotik
from hyperglass.plugins._builtin.trace_route_standard import TraceroutePluginStandard

FLAGS = (None, True, False)
KINDS = {
    "traceroute": "enable_for_traceroute",
    "bgp_route": "enable_for_bgp_route",
    "bgp_routestr": "enable_for_bgp_route",
}

# One traceroute plugin per former call site, with output its parser accepts.
TRACEROUTE_PLUGINS = {
    "frr": (
        TraceroutePluginFrr,
        "traceroute to {t} ({t}), 30 hops max, 60 byte packets\n"
        " 1  198.51.100.1  0.221 ms\n 2  2001:db8::1  1.500 ms\n 3  {t}  2.000 ms\n",
    ),
    "huawei": (
        TraceroutePluginHuawei,
        " traceroute to {t}, max hops 30 ,press CTRL_C to break\n"
        " 1 198.51.100.1 1 ms\n 2 2001:db8::1 5 ms\n 3 {t} 21 ms\n",
    ),
    "mikrotik_routeros": (
        TraceroutePluginMikrotik,
        " #  ADDRESS        LOSS  SENT  LAST     AVG   BEST  WORST  STD-DEV\n"
        " 0  198.51.100.1   0%       3  15.8ms   15.8  15.8  15.9         0\n"
        " 1  2001:db8::1    0%       3  16.0ms   16.0  16.0  16.1         0\n"
        " 2  {t}            0%       3  17.4ms   17.4  17.4  17.5         0\n",
    ),
    "bird": (
        TraceroutePluginStandard,
        "traceroute to {t} ({t}), 30 hops max, 60 byte packets\n"
        " 1  198.51.100.1  0.221 ms\n 2  2001:db8::1  1.500 ms\n 3  {t}  2.000 ms\n",
    ),
}


def _seed(platform, device_flag, structured=None):
    state = use_state()
    state.cache.set("params", Params(structured=structured or {}))
    state.cache.set(
        "devices",
        Devices(
            {
                "name": "test",
                "address": "192.0.2.1",
                "platform": platform,
                "structured_output": device_flag,
                "credential": {"username": "test", "password": "test"},
                "attrs": {"source4": "192.0.2.1", "source6": "2001:db8::1"},
            }
        ),
    )
    return state


def _without_params(monkeypatch, error=None):
    """Make reading params fail, as when they are lost from Redis and not recoverable.

    A unit seam: it replaces the state hook, not Redis, so only the params read fails.
    """
    real = hooks._use_state

    def fake(attr=None):
        if attr == "params":
            raise error or StateError("params unavailable")
        return real(attr)

    monkeypatch.setattr(hooks, "_use_state", fake)


@pytest.mark.parametrize("kind,field", KINDS.items())
@pytest.mark.parametrize("flag", FLAGS)
def test_enabled_for_honours_only_an_explicit_false(kind, field, flag):
    assert Structured(**{field: flag}).enabled_for(kind) is (flag is not False)


@pytest.mark.parametrize("kind", ["bgp_community", "bgp_aspath", "ping", "unknown"])
def test_enabled_for_kinds_without_a_global_flag(kind):
    disabled = Structured(enable_for_traceroute=False, enable_for_bgp_route=False)
    assert disabled.enabled_for(kind) is True


def test_async_enrichment_uses_the_same_decision():
    config = {"mode": "async", "enrich_bgproute": True, "enrich_traceroute": True}
    on = Structured(ip_enrichment=config)
    off = Structured(ip_enrichment=config, enable_for_bgp_route=False, enable_for_traceroute=False)
    for output in ({"routes": []}, {"hops": []}):
        assert on.is_async_enrichment_enabled(output)
        assert not off.is_async_enrichment_enabled(output)


@pytest.mark.parametrize("flag", FLAGS)
def test_onboarding_check_uses_the_same_decision(flag):
    _seed("frr", True, {"enable_for_traceroute": flag, "enable_for_bgp_route": flag})
    rows = {row["feature"]: row for row in check_config(use_state())}
    for kind in ("traceroute", "bgp_route"):
        assert rows[f"Structured {kind}"]["current"] is (flag is not False)


TARGETS = ["192.0.2.9", "2001:db8::9"]


def _query(kind, target):
    """Build a query for the seeded device's directive of `kind`, text or table variant."""
    query_type = next(
        d.id
        for d in use_state("devices")["test"].directives
        if d.id.endswith(f"_{kind}__") or d.id.endswith(f"_{kind}_table__")
    )
    return Query(queryLocation="test", queryType=query_type, queryTarget=target)


@pytest.mark.parametrize("target", TARGETS)
@pytest.mark.parametrize("kind", ["traceroute", "bgp_route"])
@pytest.mark.parametrize("device_flag", [True, False])
@pytest.mark.parametrize("flag", FLAGS)
def test_query_device_combines_device_and_global_flag(kind, device_flag, flag, target):
    _seed("frr", device_flag, {KINDS[kind]: flag})
    query = _query(kind, target)
    assert query.device.structured_output is (device_flag and flag is not False)


@pytest.mark.parametrize("error", [StateError("lost"), RedisConnectionError("refused")])
@pytest.mark.parametrize("device_flag", [True, False])
def test_query_device_without_params_returns_text(monkeypatch, device_flag, error):
    """A failed params read hides any global opt-out, so fail closed to text."""
    _seed("frr", device_flag)
    query = _query("traceroute", "2001:db8::9")
    _without_params(monkeypatch, error)
    assert query.device.structured_output is False


@pytest.mark.parametrize("kind,target", [("bgp_aspath", "_65001_"), ("bgp_community", "65000:1")])
def test_bgp_route_opt_out_leaves_other_bgp_kinds_alone(kind, target):
    """`enable_for_bgp_route: false` covers BGP route queries only, as on main."""
    _seed("frr", True, {"enable_for_bgp_route": False})
    query = _query(kind, target)
    assert query.device.structured_output is True


@pytest.mark.parametrize("target", TARGETS)
@pytest.mark.parametrize("platform", TRACEROUTE_PLUGINS)
@pytest.mark.parametrize("device_flag", [True, False])
@pytest.mark.parametrize("flag", [*FLAGS, "missing"])
def test_traceroute_plugins_agree_with_the_query(monkeypatch, platform, device_flag, flag, target):
    plugin, template = TRACEROUTE_PLUGINS[platform]
    structured = None if flag == "missing" else {"enable_for_traceroute": flag}
    _seed(platform, device_flag, structured)
    query = _query("traceroute", target)
    if flag == "missing":
        _without_params(monkeypatch)
    expected = query.device.structured_output
    assert expected is (device_flag and flag not in (False, "missing"))
    result = plugin().process(output=(template.format(t=target),), query=query)
    assert isinstance(result, TracerouteResult) is expected
    if expected:
        assert [hop.ip_address for hop in result.hops][-2:] == ["2001:db8::1", target]


@pytest.mark.parametrize("platform", ["frr", "huawei", "mikrotik_routeros"])
def test_traceroute_plugins_without_a_device_return_text(platform):
    """No device means no decision to trust: the plugins that allow it keep the text."""
    plugin, template = TRACEROUTE_PLUGINS[platform]
    query = SimpleNamespace(query_target="2001:db8::9")
    result = plugin().process(output=(template.format(t="2001:db8::9"),), query=query)
    assert not isinstance(result, TracerouteResult)


@pytest.mark.parametrize("flag", FLAGS)
def test_bgp_enrichment_uses_the_same_decision(monkeypatch, flag):
    use_state().cache.set(
        "params",
        Params(
            structured={"enable_for_bgp_route": flag, "ip_enrichment": {"enrich_bgproute": True}}
        ),
    )
    calls = []

    async def enrich(self, output):
        calls.append(output)

    monkeypatch.setattr(ZBgpRouteEnrichment, "enrich", enrich)
    table = BGPRouteTable(vrf="default", routes=[], winning_weight="high")
    assert ZBgpRouteEnrichment().process(output=table, query=SimpleNamespace()) is table
    assert bool(calls) is (flag is not False)
