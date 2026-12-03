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
from hyperglass.defaults.directives import init_builtin_directives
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


@pytest.fixture
def seed(seeded_state):
    """Seed one device named `test` and the global `structured` params."""

    def _seed(platform, device_flag, structured=None):
        return seeded_state(
            {
                "name": "test",
                "address": "192.0.2.1",
                "platform": platform,
                "structured_output": device_flag,
                "credential": {"username": "test", "password": "test"},
                "attrs": {"source4": "192.0.2.1", "source6": "2001:db8::1"},
            },
            params={"structured": structured or {}},
        )

    return _seed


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
def test_onboarding_check_uses_the_same_decision(seed, flag):
    seed("frr", True, {"enable_for_traceroute": flag, "enable_for_bgp_route": flag})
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
def test_query_device_combines_device_and_global_flag(seed, kind, device_flag, flag, target):
    seed("frr", device_flag, {KINDS[kind]: flag})
    query = _query(kind, target)
    assert query.device.structured_output is (device_flag and flag is not False)


@pytest.mark.parametrize("error", [StateError("lost"), RedisConnectionError("refused")])
@pytest.mark.parametrize("device_flag", [True, False])
def test_query_device_without_params_returns_text(seed, monkeypatch, device_flag, error):
    """A failed params read hides any global opt-out, so fail closed to text."""
    seed("frr", device_flag)
    _without_params(monkeypatch, error)
    query = _query("traceroute", "2001:db8::9")
    assert query.device.structured_output is False


@pytest.mark.parametrize("kind,target", [("bgp_aspath", "_65001_"), ("bgp_community", "65000:1")])
def test_bgp_route_opt_out_leaves_other_bgp_kinds_alone(seed, kind, target):
    """`enable_for_bgp_route: false` covers BGP route queries only, as on main."""
    seed("frr", True, {"enable_for_bgp_route": False})
    query = _query(kind, target)
    assert query.device.structured_output is True


@pytest.mark.parametrize("target", TARGETS)
@pytest.mark.parametrize("platform", TRACEROUTE_PLUGINS)
@pytest.mark.parametrize("device_flag", [True, False])
@pytest.mark.parametrize("flag", [*FLAGS, "missing"])
def test_traceroute_plugins_agree_with_the_query(
    seed, monkeypatch, platform, device_flag, flag, target
):
    plugin, template = TRACEROUTE_PLUGINS[platform]
    structured = None if flag == "missing" else {"enable_for_traceroute": flag}
    seed(platform, device_flag, structured)
    if flag == "missing":
        _without_params(monkeypatch)
    query = _query("traceroute", target)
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


# Words that only a table-output command contains, per platform.
TABLE_MARKERS = {"juniper": "display xml", "frr": "json"}


def _commands(directive):
    return [command for rule in directive.rules for command in rule.commands]


@pytest.mark.parametrize("target", TARGETS)
@pytest.mark.parametrize("platform", TABLE_MARKERS)
@pytest.mark.parametrize("flag", FLAGS)
def test_bgp_route_opt_out_runs_the_text_command(seed, platform, flag, target):
    """`enable_for_bgp_route: false` runs the router's text command, not the table one (#649)."""
    seed(platform, True, {"enable_for_bgp_route": flag})
    query = _query("bgp_route", target)
    structured = flag is not False
    assert query.device.structured_output is structured
    assert query.directive.id.endswith("_bgp_route_table__") is structured
    marker = TABLE_MARKERS[platform]
    assert any(marker in command for command in _commands(query.directive)) is structured


@pytest.mark.parametrize("target", TARGETS)
@pytest.mark.parametrize("platform", TABLE_MARKERS)
def test_traceroute_opt_out_runs_the_text_command(seed, platform, target):
    """Traceroute has no table command, and its opt-out leaves BGP route queries structured."""
    seed(platform, True, {"enable_for_traceroute": False})
    query = _query("traceroute", target)
    assert query.device.structured_output is False
    assert query.directive.id.endswith("_traceroute__")
    marker = TABLE_MARKERS[platform]
    assert not any(marker in command for command in _commands(query.directive))
    route = _query("bgp_route", target)
    assert route.device.structured_output is True
    assert route.directive.id.endswith("_bgp_route_table__")


@pytest.mark.parametrize("platform", TABLE_MARKERS)
@pytest.mark.parametrize("kind,target", [("bgp_aspath", "_65001_"), ("bgp_community", "65000:1")])
def test_bgp_route_opt_out_keeps_other_bgp_kinds_on_the_table_command(seed, platform, kind, target):
    """BGP AS path and community queries have no global flag, so they stay structured."""
    seed(platform, True, {"enable_for_bgp_route": False})
    query = _query(kind, target)
    assert query.device.structured_output is True
    assert query.directive.id.endswith(f"_{kind}_table__")


@pytest.mark.parametrize("target", TARGETS)
@pytest.mark.parametrize("flag", FLAGS)
def test_bgp_route_opt_out_resolves_another_vendors_id_to_the_text_command(
    seeded_state, flag, target
):
    """A multi-vendor selection sends one vendor's id; each device runs its own variant."""
    device = {
        "address": "192.0.2.1",
        "structured_output": True,
        "credential": {"username": "test", "password": "test"},
        "attrs": {"source4": "192.0.2.1", "source6": "2001:db8::1"},
    }
    devices = seeded_state(
        {"name": "juniper", "platform": "juniper", **device},
        {"name": "frr", "platform": "frr", **device},
        params={"structured": {"enable_for_bgp_route": flag}},
    ).devices
    juniper_id = next(d.id for d in devices["juniper"].directives if "_bgp_route" in d.id)
    query = Query(queryLocation="frr", queryType=juniper_id, queryTarget=target)
    structured = flag is not False
    suffix = "_table__" if structured else "__"
    assert query.directive.id == f"__hyperglass_frr_bgp_route{suffix}"
    assert query.device.structured_output is structured


@pytest.mark.parametrize("device_flag", (True, False))
def test_devices_load_without_params_using_the_device_flag(monkeypatch, device_flag):
    """Loading devices before params uses the device flag and never rebuilds state.

    A test may load devices into an emptied store before its params (see
    `test_share_survives_a_restart`). The validator must not recover state from the
    config files mid-validation, which raises where no config exists, as in CI.
    """
    state = use_state()
    state.redis.delete("params")

    def rebuild(*args, **kwargs):
        raise AssertionError("validating devices must not rebuild state")

    monkeypatch.setattr("hyperglass.state.store.rebuild_state", rebuild)
    devices = Devices(
        {
            "name": "test",
            "address": "192.0.2.1",
            "platform": "juniper",
            "structured_output": device_flag,
            "credential": {"username": "test", "password": "test"},
            "attrs": {"source4": "192.0.2.1", "source6": "2001:db8::1"},
        }
    )
    ids = [directive.id for directive in devices["test"].directives]
    assert ("__hyperglass_juniper_bgp_route_table__" in ids) is device_flag
    assert ("__hyperglass_juniper_bgp_route__" in ids) is not device_flag


@pytest.mark.parametrize("error", [StateError("lost"), RedisConnectionError("refused")])
@pytest.mark.parametrize("target", TARGETS)
@pytest.mark.parametrize("platform", TABLE_MARKERS)
@pytest.mark.parametrize("kind", ["bgp_route", "bgp_aspath", "bgp_community"])
def test_query_without_params_runs_the_text_command(
    seed, monkeypatch, kind, platform, target, error
):
    """A structured device runs the text command when params can't be read (#702).

    Its directive list was built with the table variant while params could be read. The
    query returns text, so running the table command would show its output unparsed.
    """
    seed(platform, True)
    table_id = next(d.id for d in use_state("devices")["test"].directives if f"_{kind}_" in d.id)
    assert table_id.endswith("_table__")
    _without_params(monkeypatch, error)
    query_target = {"bgp_route": target, "bgp_aspath": "_65001_", "bgp_community": "65000:1"}
    query = Query(queryLocation="test", queryType=table_id, queryTarget=query_target[kind])
    assert query.device.structured_output is False
    assert query.directive.id == table_id.replace("_table__", "__")
    assert query.query_type == query.directive.id
    marker = TABLE_MARKERS[platform]
    assert not any(marker in command for command in _commands(query.directive))


def test_text_directive_is_a_copy_of_the_builtin(seed, monkeypatch):
    """Validating a target marks rules on the directive, so don't share the package's."""
    seed("juniper", True)
    table_id = "__hyperglass_juniper_bgp_route_table__"
    _without_params(monkeypatch)
    query = Query(queryLocation="test", queryType=table_id, queryTarget="192.0.2.9")
    builtin = next(d for d in init_builtin_directives() if d.id == query.directive.id)
    assert query.directive is not builtin
    assert query.directive.rules[0] is not builtin.rules[0]


@pytest.mark.parametrize("platform", TABLE_MARKERS)
def test_structured_decision_holds_for_the_whole_query(seed, monkeypatch, platform):
    """The plugins see the decision the command was chosen by, whatever Redis does next."""
    seed(platform, True)
    query = _query("bgp_route", "192.0.2.9")
    _without_params(monkeypatch)
    assert query.device.structured_output is True
    assert query.directive.id.endswith("_bgp_route_table__")

    monkeypatch.undo()
    seed(platform, True)
    _without_params(monkeypatch)
    query = _query("bgp_route", "192.0.2.9")
    monkeypatch.undo()
    assert query.device.structured_output is False
    assert query.directive.id.endswith("_bgp_route__")


def test_text_if_available():
    builtins = init_builtin_directives()
    table = next(d for d in builtins if d.id == "__hyperglass_juniper_bgp_route_table__")
    text = builtins.text_if_available(table)
    assert text.id == "__hyperglass_juniper_bgp_route__"
    assert text.table_output == table.id
    assert builtins.text_if_available(text) is text
