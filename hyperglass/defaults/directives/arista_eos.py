"""Default Arista Directives."""

# Project
from hyperglass.models.directive import (
    RuleWithPattern,
    BuiltinDirective,
)
from hyperglass.defaults.directives import ip_rules, text_field, builtin_pair

__all__ = (
    "AristaBGPRoute",
    "AristaBGPASPath",
    "AristaBGPCommunity",
    "AristaPing",
    "AristaTraceroute",
    "AristaBGPRouteTable",
    "AristaBGPASPathTable",
    "AristaBGPCommunityTable",
)

NAME = "Arista EOS"
PLATFORMS = ["arista_eos"]

AristaBGPRoute, AristaBGPRouteTable = builtin_pair(
    id="__hyperglass_arista_eos_bgp_route__",
    name="BGP Route",
    rules=ip_rules(
        ipv4={
            "command": "show ip bgp {target}",
            "vrf_command": "show ip bgp {target} vrf {vrf}",
        },
        ipv6={
            "command": "show ipv6 bgp {target}",
            "vrf_command": "show ipv6 bgp {target} vrf {vrf}",
        },
    ),
    table_command=lambda command: command + " | json",
    field=text_field("target"),
    platforms=PLATFORMS,
)

AristaBGPASPath, AristaBGPASPathTable = builtin_pair(
    id="__hyperglass_arista_eos_bgp_aspath__",
    name="BGP AS Path",
    rules=[
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                "show ip bgp regexp {target}",
                "show ipv6 bgp regexp {target}",
            ],
            vrf_commands=[
                "show ip bgp regexp {target} vrf {vrf}",
                "show ipv6 bgp regexp {target} vrf {vrf}",
            ],
        )
    ],
    table_command=lambda command: command + " | json",
    field=text_field("aspath"),
    platforms=PLATFORMS,
)

AristaBGPCommunity, AristaBGPCommunityTable = builtin_pair(
    id="__hyperglass_arista_eos_bgp_community__",
    name="BGP Community",
    rules=[
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                "show ip bgp community {target}",
                "show bgp ipv6 unicast community {target}",
            ],
            vrf_commands=[
                "show ip bgp community {target} vrf {vrf}",
                "show bgp ipv6 unicast community {target} vrf {vrf}",
            ],
        )
    ],
    # Only the address-family detail form carries communities, and `show ipv6 bgp community`
    # matches no IPv6 routes.
    table_command={
        "show ip bgp community {target}": "show bgp ipv4 unicast community {target} detail | json",
        "show bgp ipv6 unicast community {target}": (
            "show bgp ipv6 unicast community {target} detail | json"
        ),
        "show ip bgp community {target} vrf {vrf}": (
            "show bgp ipv4 unicast community {target} detail vrf {vrf} | json"
        ),
        "show bgp ipv6 unicast community {target} vrf {vrf}": (
            "show bgp ipv6 unicast community {target} detail vrf {vrf} | json"
        ),
    },
    field=text_field("community"),
    platforms=PLATFORMS,
)


AristaPing = BuiltinDirective(
    id="__hyperglass_arista_eos_ping__",
    name="Ping",
    rules=ip_rules(
        ipv4={
            "command": "ping ip {target} source {source4}",
            "vrf_command": "ping vrf {vrf} ip {target}",
        },
        ipv6={
            "command": "ping ipv6 {target} source {source6}",
            "vrf_command": "ping vrf {vrf} ipv6 {target}",
        },
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)

AristaTraceroute = BuiltinDirective(
    id="__hyperglass_arista_eos_traceroute__",
    name="Traceroute",
    rules=ip_rules(
        ipv4={
            "command": "traceroute ip {target} source {source4}",
            "vrf_command": "traceroute vrf {vrf} ip {target}",
        },
        ipv6={
            "command": "traceroute ipv6 {target} source {source6}",
            "vrf_command": "traceroute vrf {vrf} ipv6 {target}",
        },
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)
