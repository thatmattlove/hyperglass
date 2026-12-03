"""Default Cisco IOS Directives."""

# Project
from hyperglass.models.directive import (
    RuleWithPattern,
    BuiltinDirective,
)
from hyperglass.defaults.directives import ip_rules, text_field, builtin_pair

__all__ = (
    "CiscoIOS_BGPASPath",
    "CiscoIOS_BGPCommunity",
    "CiscoIOS_BGPRoute",
    "CiscoIOS_Ping",
    "CiscoIOS_Traceroute",
    "CiscoIOS_BGPRouteTable",
    "CiscoIOS_BGPASPathTable",
    "CiscoIOS_BGPCommunityTable",
)

NAME = "Cisco IOS"
PLATFORMS = ["cisco_ios"]

CiscoIOS_BGPRoute, CiscoIOS_BGPRouteTable = builtin_pair(
    id="__hyperglass_cisco_ios_bgp_route__",
    name="BGP Route",
    rules=ip_rules(
        ipv4="show bgp ipv4 unicast {target} | exclude pathid:|Epoch",
        ipv6={
            # IOS has no longest-match BGP lookup for an IPv6 address; it needs the prefix.
            "le": 127,
            "command": "show bgp ipv6 unicast {target} | exclude pathid:|Epoch",
        },
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)

# IOS has no detail form of these commands, so the summary table carries no communities.
CiscoIOS_BGPASPath, CiscoIOS_BGPASPathTable = builtin_pair(
    id="__hyperglass_cisco_ios_bgp_aspath__",
    name="BGP AS Path",
    rules=[
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                'show bgp ipv4 unicast quote-regexp "{target}"',
                'show bgp ipv6 unicast quote-regexp "{target}"',
            ],
        )
    ],
    field=text_field("aspath"),
    platforms=PLATFORMS,
)

CiscoIOS_BGPCommunity, CiscoIOS_BGPCommunityTable = builtin_pair(
    id="__hyperglass_cisco_ios_bgp_community__",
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

CiscoIOS_Ping = BuiltinDirective(
    id="__hyperglass_cisco_ios_ping__",
    name="Ping",
    rules=ip_rules(
        ipv4="ping {target} repeat 5 source {source4}",
        ipv6="ping ipv6 {target} repeat 5 source {source6}",
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)

CiscoIOS_Traceroute = BuiltinDirective(
    id="__hyperglass_cisco_ios_traceroute__",
    name="Traceroute",
    rules=ip_rules(
        ipv4="traceroute {target} timeout 1 probe 2 source {source4}",
        ipv6={
            "command": "traceroute ipv6 {target} timeout 1 probe 2 source {source6}",
            # Classic IOS (before IOS XE 16) accepts no options after an IPv6 destination
            # and traces from its routed source address.
            "fallback_command": "traceroute ipv6 {target}",
            "fallback_os_version": "<16",
        },
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)
