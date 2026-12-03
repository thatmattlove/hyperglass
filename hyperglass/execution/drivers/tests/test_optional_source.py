"""Built-in ping and traceroute without `source4`/`source6` (#518)."""

# Standard Library
from types import SimpleNamespace

# Third Party
import pytest

# Project
from hyperglass.models.directive import Directive, omit_source
from hyperglass.exceptions.private import ConfigError
from hyperglass.defaults.directives import init_builtin_directives
from hyperglass.models.config.devices import Device, directive_attr_keys

# Local
from .._construct import Construct

SOURCES = {"source4": "192.0.2.1", "source6": "2001:db8::1"}
TARGETS = {4: "198.51.100.9", 6: "2001:db8:100::9"}
BUILTINS = init_builtin_directives()
DIAGNOSTIC_PLATFORMS = sorted(
    {
        platform
        for directive in BUILTINS
        if directive.query_kind in ("ping", "traceroute")
        for platform in directive.platforms
    }
)


def device(platform, attrs, **kwargs):
    return Device(
        name="router",
        address="192.0.2.254",
        platform=platform,
        credential={"username": "reader", "password": "test"},
        attrs=attrs,
        **kwargs,
    )


def query_for(router, kind, target):
    directive = next(d for d in router.directives if d.query_kind == kind)
    # Built-in directives are shared, and rules keep the result of their last validation.
    directive = directive.model_copy(deep=True)
    for rule in directive.rules:
        rule._passed = None
    return SimpleNamespace(
        device=router, directive=directive, query_target=target, query_type=directive.id
    )


def commands(router, kind, family):
    if not any(d.query_kind == kind for d in router.directives):
        return None
    construct = Construct(router, query_for(router, kind, TARGETS[family]))
    return construct.queries(), construct.fallbacks


def test_every_builtin_source_clause_is_removable():
    """Each built-in command loses every source placeholder, or is a source-only setup step."""
    checked = 0
    for directive in BUILTINS:
        for rule in directive.rules:
            for command in rule.commands + rule.vrf_commands + rule.fallback_commands:
                if "{source4}" not in command and "{source6}" not in command:
                    continue
                checked += 1
                assert omit_source(command, ()) == command
                result = omit_source(command, ("source4", "source6"))
                if result is None:
                    assert "{target}" not in command, command
                    continue
                assert "{source" not in result, command
                assert "{target}" in result, command
                assert "  " not in result and result == result.strip(), command
    assert checked > 0


@pytest.mark.parametrize(
    ("platform", "family", "kind", "with_source", "without_source"),
    [
        (
            "cisco_ios",
            4,
            "ping",
            "ping 198.51.100.9 repeat 5 source 192.0.2.1",
            "ping 198.51.100.9 repeat 5",
        ),
        (
            "cisco_ios",
            6,
            "traceroute",
            "traceroute ipv6 2001:db8:100::9 timeout 1 probe 2 source 2001:db8::1",
            "traceroute ipv6 2001:db8:100::9 timeout 1 probe 2",
        ),
        (
            "juniper",
            6,
            "ping",
            "ping inet6 2001:db8:100::9 count 5 source 2001:db8::1",
            "ping inet6 2001:db8:100::9 count 5",
        ),
        (
            "mikrotik_routeros",
            4,
            "traceroute",
            "tool traceroute src-address=192.0.2.1 timeout=1 duration=30 count=3 198.51.100.9",
            "tool traceroute timeout=1 duration=30 count=3 198.51.100.9",
        ),
        (
            "frr",
            4,
            "ping",
            "ping -4 -c 5 -I 192.0.2.1 198.51.100.9",
            "ping -4 -c 5 198.51.100.9",
        ),
        (
            "nokia_sros",
            6,
            "traceroute",
            "/traceroute 2001:db8:100::9 source-address 2001:db8::1 wait 2 seconds",
            "/traceroute 2001:db8:100::9 wait 2 seconds",
        ),
        (
            "paloalto_panos",
            6,
            "ping",
            "ping count 5 inet6 yes source 2001:db8::1 host 2001:db8:100::9",
            "ping count 5 inet6 yes host 2001:db8:100::9",
        ),
        (
            "huawei",
            4,
            "traceroute",
            "tracert -w 500 -q 1 -f 1 -a 192.0.2.1 198.51.100.9",
            "tracert -w 500 -q 1 -f 1 198.51.100.9",
        ),
        (
            "extreme_exos",
            6,
            "ping",
            "ping count 5 ipv6 2001:db8:100::9 from 2001:db8::1",
            "ping count 5 ipv6 2001:db8:100::9",
        ),
    ],
)
def test_source_clause(platform, family, kind, with_source, without_source):
    queries, _ = commands(device(platform, SOURCES), kind, family)
    assert queries[0] == with_source
    queries, _ = commands(device(platform, {}), kind, family)
    assert queries[0] == without_source


@pytest.mark.parametrize("platform", DIAGNOSTIC_PLATFORMS)
@pytest.mark.parametrize("family", [4, 6])
@pytest.mark.parametrize("kind", ["ping", "traceroute"])
def test_every_platform_runs_without_source(platform, family, kind):
    """A device without source attributes loads and sends no source address."""
    full = commands(device(platform, SOURCES), kind, family)
    bare = commands(device(platform, {}), kind, family)
    assert (full is None) == (bare is None)
    if bare is None:
        return
    queries, fallbacks = bare
    assert len(queries) == len(fallbacks)
    for command in queries + [f for f in fallbacks if f is not None]:
        assert SOURCES["source4"] not in command and SOURCES["source6"] not in command
        assert "{" not in command and "None" not in command
    # Commands that set no source stay the same.
    unchanged = [q for q in full[0] if SOURCES[f"source{family}"] not in q]
    assert [q for q in queries if q in unchanged] == unchanged


@pytest.mark.parametrize("family", [4, 6])
def test_unset_source_only_affects_its_family(family):
    """A device that sets one source keeps that family's source clause."""
    other = 6 if family == 4 else 4
    attrs = {f"source{family}": SOURCES[f"source{family}"]}
    assert SOURCES[f"source{family}"] in commands(device("cisco_xr", attrs), "ping", family)[0][0]
    assert "source" not in commands(device("cisco_xr", attrs), "ping", other)[0][0]


def test_empty_source_is_unset():
    attrs = {"source4": "", "source6": " "}
    assert commands(device("arista_eos", attrs), "ping", 4)[0] == ["ping ip 198.51.100.9"]
    assert commands(device("arista_eos", attrs), "traceroute", 6)[0] == [
        "traceroute ipv6 2001:db8:100::9"
    ]


@pytest.mark.parametrize("family", [4, 6])
def test_fortinet_skips_source_setup(family):
    """FortiOS sends no source option command, and the probes still follow the reset."""
    suffix = "" if family == 4 else "6"
    target = TARGETS[family]
    queries, fallbacks = commands(device("fortinet", {}), "ping", family)
    assert queries == [
        f"execute ping{suffix}-options reset",
        f"execute ping{suffix}-options repeat-count 5",
        f"execute ping{suffix}-options timeout 1",
        f"execute ping{suffix} {target}",
        f"execute ping{suffix}-options reset",
    ]
    assert fallbacks == [None] * len(queries)
    queries, _ = commands(device("fortinet", {}), "traceroute", family)
    assert queries == (
        [f"execute tracert6 {target}"]
        if family == 6
        else [
            "execute traceroute-options reset",
            "execute traceroute-options queries 1",
            f"execute traceroute {target}",
            "execute traceroute-options reset",
        ]
    )


def test_vrf_command_without_source():
    router = device("aruba_aoscx", {}, vrf="BLUE")
    assert commands(router, "ping", 4)[0] == ["ping 198.51.100.9 repetitions 5 vrf BLUE"]


def test_ios_fallback_without_source():
    """The IPv6 traceroute fallback for classic IOS still lines up with its command."""
    queries, fallbacks = commands(device("cisco_ios", {}), "traceroute", 6)
    assert queries == ["traceroute ipv6 2001:db8:100::9 timeout 1 probe 2"]
    assert fallbacks == ["traceroute ipv6 2001:db8:100::9"]


def test_custom_directive_still_requires_source():
    """Only built-ins drop the clause; a custom command needs the attribute it references."""
    custom = Directive(
        id="custom_ping",
        name="Ping",
        field={"description": "Target"},
        rules=[{"condition": "0.0.0.0/0", "command": "ping {target} source {source4}"}],
    )
    assert directive_attr_keys([custom], vrf=False, required=True) == {"source4"}
    builtins = device("cisco_ios", {}).directives
    assert directive_attr_keys(builtins, vrf=False) == {"source4", "source6"}
    assert directive_attr_keys(builtins, vrf=False, required=True) == set()
    router = device("cisco_ios", {})
    router.directives.add(custom)
    with pytest.raises(ConfigError, match="source4"):
        router._validate_directive_attrs()
