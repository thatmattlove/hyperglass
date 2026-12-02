"""Default Juniper Directives."""

# Project
from hyperglass.models.directive import (
    RuleWithPattern,
    BuiltinDirective,
)
from hyperglass.defaults.directives import ip_rules, text_field, builtin_pair

__all__ = (
    "JuniperBGPRoute",
    "JuniperBGPASPath",
    "JuniperBGPCommunity",
    "JuniperPing",
    "JuniperTraceroute",
    "JuniperBGPRouteTable",
    "JuniperBGPASPathTable",
    "JuniperBGPCommunityTable",
)

NAME = "Juniper Junos"
PLATFORMS = ["juniper", "juniper_junos"]

JuniperBGPRoute, JuniperBGPRouteTable = builtin_pair(
    id="__hyperglass_juniper_bgp_route__",
    name="BGP Route",
    rules=ip_rules(
        ipv4="show route protocol bgp table inet.0 {target} detail",
        ipv6="show route protocol bgp table inet6.0 {target} detail",
    ),
    table_command=lambda command: command.removesuffix(" detail") + " best detail | display xml",
    field=text_field("target"),
    platforms=PLATFORMS,
)

JuniperBGPASPath, JuniperBGPASPathTable = builtin_pair(
    id="__hyperglass_juniper_bgp_aspath__",
    name="BGP AS Path",
    rules=[
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                'show route protocol bgp table inet.0 aspath-regex "{target}"',
                'show route protocol bgp table inet6.0 aspath-regex "{target}"',
            ],
        )
    ],
    table_command=lambda command: command + " detail | display xml",
    field=text_field("aspath"),
    platforms=PLATFORMS,
)

JuniperBGPCommunity, JuniperBGPCommunityTable = builtin_pair(
    id="__hyperglass_juniper_bgp_community__",
    name="BGP Community",
    rules=[
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                'show route protocol bgp table inet.0 community "{target}" detail',
                'show route protocol bgp table inet6.0 community "{target}" detail',
            ],
        )
    ],
    table_command=lambda command: command + " | display xml",
    field=text_field("community"),
    platforms=PLATFORMS,
)


JuniperPing = BuiltinDirective(
    id="__hyperglass_juniper_ping__",
    name="Ping",
    rules=ip_rules(
        ipv4="ping inet {target} count 5 source {source4}",
        ipv6="ping inet6 {target} count 5 source {source6}",
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)

JuniperTraceroute = BuiltinDirective(
    id="__hyperglass_juniper_traceroute__",
    name="Traceroute",
    rules=ip_rules(
        ipv4="traceroute inet {target} wait 1 source {source4}",
        ipv6="traceroute inet6 {target} wait 2 source {source6}",
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)
