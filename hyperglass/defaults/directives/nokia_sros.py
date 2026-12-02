"""Default Nokia SR-OS Directives."""

# Project
from hyperglass.models.directive import (
    RuleWithPattern,
    BuiltinDirective,
)
from hyperglass.defaults.directives import ip_rules, text_field

__all__ = (
    "NokiaSROS_BGPASPath",
    "NokiaSROS_BGPCommunity",
    "NokiaSROS_BGPRoute",
    "NokiaSROS_Ping",
    "NokiaSROS_Traceroute",
)

NAME = "Nokia SR OS"
PLATFORMS = ["nokia_sros"]

NokiaSROS_BGPRoute = BuiltinDirective(
    id="__hyperglass_nokia_sros_bgp_route__",
    name="BGP Route",
    rules=ip_rules(
        ipv4="/show router bgp routes {target} ipv4 hunt",
        ipv6="/show router bgp routes {target} ipv6 hunt",
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)

NokiaSROS_BGPASPath = BuiltinDirective(
    id="__hyperglass_nokia_sros_bgp_aspath__",
    name="BGP AS Path",
    rules=[
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                "/show router bgp routes aspath-regex {target}",
            ],
        )
    ],
    field=text_field("aspath"),
    platforms=PLATFORMS,
)

NokiaSROS_BGPCommunity = BuiltinDirective(
    id="__hyperglass_nokia_sros_bgp_community__",
    name="BGP Community",
    rules=[
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                "/show router bgp routes community {target}",
            ],
        )
    ],
    field=text_field("community"),
    platforms=PLATFORMS,
)

NokiaSROS_Ping = BuiltinDirective(
    id="__hyperglass_nokia_sros_ping__",
    name="Ping",
    rules=ip_rules(
        ipv4="/ping {target} source-address {source4}",
        ipv6="/ping {target} source-address {source6}",
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)

NokiaSROS_Traceroute = BuiltinDirective(
    id="__hyperglass_nokia_sros_traceroute__",
    name="Traceroute",
    rules=ip_rules(
        ipv4="/traceroute {target} source-address {source4} wait 2 seconds",
        ipv6="/traceroute {target} source-address {source6} wait 2 seconds",
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)
