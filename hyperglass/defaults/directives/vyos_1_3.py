"""Default VyOS 1.3 Directives.

VyOS 1.3 uses the older `show ip bgp` / `show ipv6 bgp` syntax, and its traceroute has
no source option. Syntax from the upstream report in thatmattlove/hyperglass#245.
"""

# Project
from hyperglass.models.directive import (
    RuleWithPattern,
    BuiltinDirective,
)
from hyperglass.defaults.directives import ip_rules, text_field

__all__ = (
    "VyOS13_BGPASPath",
    "VyOS13_BGPCommunity",
    "VyOS13_BGPRoute",
    "VyOS13_Ping",
    "VyOS13_Traceroute",
)

NAME = "VyOS 1.3"
PLATFORMS = ["vyos_1_3"]

VyOS13_BGPRoute = BuiltinDirective(
    id="__hyperglass_vyos_1_3_bgp_route__",
    name="BGP Route",
    rules=ip_rules(
        ipv4="show ip bgp {target}",
        ipv6="show ipv6 bgp {target}",
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)

VyOS13_BGPASPath = BuiltinDirective(
    id="__hyperglass_vyos_1_3_bgp_aspath__",
    name="BGP AS Path",
    rules=[
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                "show ip bgp regexp {target}",
                "show ipv6 bgp regexp {target}",
            ],
        )
    ],
    field=text_field("aspath"),
    platforms=PLATFORMS,
)

VyOS13_BGPCommunity = BuiltinDirective(
    id="__hyperglass_vyos_1_3_bgp_community__",
    name="BGP Community",
    rules=[
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                "show ip bgp community {target}",
                "show ipv6 bgp community {target}",
            ],
        )
    ],
    field=text_field("community"),
    platforms=PLATFORMS,
)

VyOS13_Ping = BuiltinDirective(
    id="__hyperglass_vyos_1_3_ping__",
    name="Ping",
    rules=ip_rules(
        ipv4="ping {target} count 5 interface {source4}",
        ipv6="ping {target} count 5 interface {source6}",
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)

VyOS13_Traceroute = BuiltinDirective(
    id="__hyperglass_vyos_1_3_traceroute__",
    name="Traceroute",
    rules=ip_rules(
        command="traceroute {target}",
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)
