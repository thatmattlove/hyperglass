"""Default TNSR Directives."""

# Project
from hyperglass.models.directive import (
    RuleWithPattern,
    BuiltinDirective,
)
from hyperglass.defaults.directives import ip_rules, text_field

__all__ = (
    "TNSR_BGPASPath",
    "TNSR_BGPCommunity",
    "TNSR_BGPRoute",
    "TNSR_Ping",
    "TNSR_Traceroute",
)

NAME = "TNSR"
PLATFORMS = ["tnsr"]

TNSR_BGPRoute = BuiltinDirective(
    id="__hyperglass_tnsr_bgp_route__",
    name="BGP Route",
    rules=ip_rules(
        ipv4='dataplane shell sudo vtysh -c "show bgp ipv4 unicast {target}"',
        ipv6='dataplane shell sudo vtysh -c "show bgp ipv6 unicast {target}"',
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)

TNSR_BGPASPath = BuiltinDirective(
    id="__hyperglass_tnsr_bgp_aspath__",
    name="BGP AS Path",
    rules=[
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                'dataplane shell sudo vtysh -c "show bgp ipv4 unicast regexp {target}"',
                'dataplane shell sudo vtysh -c "show bgp ipv6 unicast regexp {target}"',
            ],
        )
    ],
    field=text_field("aspath"),
    platforms=PLATFORMS,
)

TNSR_BGPCommunity = BuiltinDirective(
    id="__hyperglass_tnsr_bgp_community__",
    name="BGP Community",
    rules=[
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                'dataplane shell sudo vtysh -c "show bgp ipv4 unicast community {target}"',
                'dataplane shell sudo vtysh -c "show bgp ipv6 unicast community {target}"',
            ],
        )
    ],
    field=text_field("community"),
    platforms=PLATFORMS,
)

TNSR_Ping = BuiltinDirective(
    id="__hyperglass_tnsr_ping__",
    name="Ping",
    rules=ip_rules(
        ipv4="ping {target} ipv4 source {source4} count 5 timeout 1",
        ipv6="ping {target} ipv6 source {source6} count 5 timeout 1",
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)

TNSR_Traceroute = BuiltinDirective(
    id="__hyperglass_tnsr_traceroute__",
    name="Traceroute",
    rules=ip_rules(
        ipv4="traceroute {target} ipv4 source {source4} timeout 1 waittime 1",
        ipv6="traceroute {target} ipv6 source {source6} timeout 1 waittime 1",
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)
