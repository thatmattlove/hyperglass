"""Default Cisco IOS-XR Directives."""

# Project
from hyperglass.models.directive import (
    RuleWithPattern,
    BuiltinDirective,
)
from hyperglass.defaults.directives import ip_rules, text_field, builtin_pair

__all__ = (
    "CiscoXR_BGPASPath",
    "CiscoXR_BGPCommunity",
    "CiscoXR_BGPRoute",
    "CiscoXR_Ping",
    "CiscoXR_Traceroute",
    "CiscoXR_BGPRouteTable",
    "CiscoXR_BGPASPathTable",
    "CiscoXR_BGPCommunityTable",
)

NAME = "Cisco IOS-XR"
PLATFORMS = ["cisco_xr"]

CiscoXR_BGPRoute, CiscoXR_BGPRouteTable = builtin_pair(
    id="__hyperglass_cisco_xr_bgp_route__",
    name="BGP Route",
    rules=ip_rules(
        ipv4="show bgp ipv4 unicast {target}",
        ipv6="show bgp ipv6 unicast {target}",
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)

CiscoXR_BGPASPath, CiscoXR_BGPASPathTable = builtin_pair(
    id="__hyperglass_cisco_xr_bgp_aspath__",
    name="BGP AS Path",
    rules=[
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                "show bgp ipv4 unicast regexp {target}",
                "show bgp ipv6 unicast regexp {target}",
            ],
        )
    ],
    field=text_field("aspath"),
    platforms=PLATFORMS,
)

CiscoXR_BGPCommunity, CiscoXR_BGPCommunityTable = builtin_pair(
    id="__hyperglass_cisco_xr_bgp_community__",
    name="BGP Community",
    rules=[
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                "show bgp ipv4 unicast community {target}",
                "show bgp ipv6 unicast community {target}",
            ],
        )
    ],
    field=text_field("community"),
    platforms=PLATFORMS,
)

CiscoXR_Ping = BuiltinDirective(
    id="__hyperglass_cisco_xr_ping__",
    name="Ping",
    rules=ip_rules(
        ipv4="ping ipv4 {target} count 5 source {source4}",
        ipv6="ping ipv6 {target} count 5 source {source6}",
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)

CiscoXR_Traceroute = BuiltinDirective(
    id="__hyperglass_cisco_xr_traceroute__",
    name="Traceroute",
    rules=ip_rules(
        ipv4="traceroute ipv4 {target} timeout 1 probe 2 source {source4}",
        ipv6="traceroute ipv6 {target} timeout 1 probe 2 source {source6}",
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)
