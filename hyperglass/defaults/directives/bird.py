"""Default BIRD Directives."""

# Project
from hyperglass.models.directive import (
    Text,
    RuleWithIPv4,
    RuleWithIPv6,
    RuleWithPattern,
    BuiltinDirective,
)
from hyperglass.defaults.directives import builtin_pair

__all__ = (
    "BIRD_BGPASPath",
    "BIRD_BGPCommunity",
    "BIRD_BGPRoute",
    "BIRD_Ping",
    "BIRD_Traceroute",
    "BIRD_BGPRouteTable",
    "BIRD_BGPASPathTable",
    "BIRD_BGPCommunityTable",
)

NAME = "BIRD"
PLATFORMS = ["bird"]

# The text output lists every route that covers the target, down to a default route. The
# table output asks for the longest match only, as the other platforms' table output does.
BIRD_COVERING_ROUTES = 'birdc "show route all where {target} ~ net"'
BIRD_LONGEST_MATCH = 'birdc "show route for {target} all"'

BIRD_BGPRoute, BIRD_BGPRouteTable = builtin_pair(
    id="__hyperglass_bird_bgp_route__",
    name="BGP Route",
    rules=[
        RuleWithIPv4(
            condition="0.0.0.0/0",
            action="permit",
            command=BIRD_COVERING_ROUTES,
        ),
        RuleWithIPv6(
            condition="::/0",
            action="permit",
            command=BIRD_COVERING_ROUTES,
        ),
    ],
    table_command={BIRD_COVERING_ROUTES: BIRD_LONGEST_MATCH},
    field=Text(description="IP Address, Prefix, or Hostname"),
    platforms=PLATFORMS,
)

BIRD_BGPASPath, BIRD_BGPASPathTable = builtin_pair(
    id="__hyperglass_bird_bgp_aspath__",
    name="BGP AS Path",
    rules=[
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                'birdc "show route all where bgp_path ~ {target}"',
            ],
        )
    ],
    field=Text(description="AS Path Regular Expression"),
    platforms=PLATFORMS,
)

BIRD_BGPCommunity, BIRD_BGPCommunityTable = builtin_pair(
    id="__hyperglass_bird_bgp_community__",
    name="BGP Community",
    rules=[
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                'birdc "show route all where {target} ~ bgp_community"',
            ],
        )
    ],
    field=Text(description="BGP Community String"),
    platforms=PLATFORMS,
)

BIRD_Ping = BuiltinDirective(
    id="__hyperglass_bird_ping__",
    name="Ping",
    rules=[
        RuleWithIPv4(
            condition="0.0.0.0/0",
            action="permit",
            command="ping -4 -c 5 -I {source4} {target}",
        ),
        RuleWithIPv6(
            condition="::/0",
            action="permit",
            command="ping -6 -c 5 -I {source6} {target}",
        ),
    ],
    field=Text(description="IP Address, Prefix, or Hostname"),
    platforms=PLATFORMS,
)

BIRD_Traceroute = BuiltinDirective(
    id="__hyperglass_bird_traceroute__",
    name="Traceroute",
    rules=[
        RuleWithIPv4(
            condition="0.0.0.0/0",
            action="permit",
            command="traceroute -4 -w 1 -q 1 -s {source4} {target}",
        ),
        RuleWithIPv6(
            condition="::/0",
            action="permit",
            command="traceroute -6 -w 1 -q 1 -s {source6} {target}",
        ),
    ],
    field=Text(description="IP Address, Prefix, or Hostname"),
    platforms=PLATFORMS,
)
