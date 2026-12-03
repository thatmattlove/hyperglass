"""Default Cisco NX-OS Directives."""

# Project
from hyperglass.models.directive import (
    RuleWithPattern,
    BuiltinDirective,
)
from hyperglass.defaults.directives import ip_rules, text_field, builtin_pair

__all__ = (
    "CiscoNXOS_BGPASPath",
    "CiscoNXOS_BGPCommunity",
    "CiscoNXOS_BGPRoute",
    "CiscoNXOS_Ping",
    "CiscoNXOS_Traceroute",
    "CiscoNXOS_BGPRouteTable",
    "CiscoNXOS_BGPASPathTable",
    "CiscoNXOS_BGPCommunityTable",
)

NAME = "Cisco NX-OS"
PLATFORMS = ["cisco_nxos"]

CiscoNXOS_BGPRoute, CiscoNXOS_BGPRouteTable = builtin_pair(
    id="__hyperglass_cisco_nxos_bgp_route__",
    name="BGP Route",
    rules=ip_rules(
        ipv4="show bgp ipv4 unicast {target}",
        ipv6={
            # NX-OS has no longest-match BGP lookup for an IPv6 address; it needs the prefix.
            "le": 127,
            "command": "show bgp ipv6 unicast {target}",
        },
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)

CiscoNXOS_BGPASPath, CiscoNXOS_BGPASPathTable = builtin_pair(
    id="__hyperglass_cisco_nxos_bgp_aspath__",
    name="BGP AS Path",
    rules=[
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                'show bgp ipv4 unicast regexp "{target}"',
                'show bgp ipv6 unicast regexp "{target}"',
            ],
        )
    ],
    field=text_field("aspath"),
    platforms=PLATFORMS,
)

CiscoNXOS_BGPCommunity, CiscoNXOS_BGPCommunityTable = builtin_pair(
    id="__hyperglass_cisco_nxos_bgp_community__",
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

CiscoNXOS_Ping = BuiltinDirective(
    id="__hyperglass_cisco_nxos_ping__",
    name="Ping",
    rules=ip_rules(
        ipv4="ping {target} source {source4}",
        ipv6="ping6 {target} source {source6}",
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)

CiscoNXOS_Traceroute = BuiltinDirective(
    id="__hyperglass_cisco_nxos_traceroute__",
    name="Traceroute",
    rules=ip_rules(
        ipv4="traceroute {target} source {source4}",
        ipv6="traceroute6 {target} source {source6}",
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)
