"""Default FRRouting Directives."""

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
    "FRRouting_BGPASPath",
    "FRRouting_BGPCommunity",
    "FRRouting_BGPRoute",
    "FRRouting_Ping",
    "FRRouting_Traceroute",
    "FRRouting_BGPRouteTable",
    "FRRouting_BGPASPathTable",
    "FRRouting_BGPCommunityTable",
)

NAME = "FRRouting"
PLATFORMS = ["frr"]


def _vtysh_options(*options: str):
    """Return a table command builder that adds options inside the quoted vtysh command."""
    return lambda command: command.removesuffix('"') + "".join(f" {o}" for o in options) + '"'


FRRouting_BGPRoute, FRRouting_BGPRouteTable = builtin_pair(
    id="__hyperglass_frr_bgp_route__",
    name="BGP Route",
    rules=[
        RuleWithIPv4(
            condition="0.0.0.0/0",
            action="permit",
            command='vtysh -c "show bgp ipv4 unicast {target}"',
            vrf_command='vtysh -c "show bgp vrf {vrf} ipv4 unicast {target}"',
        ),
        RuleWithIPv6(
            condition="::/0",
            action="permit",
            command='vtysh -c "show bgp ipv6 unicast {target}"',
            vrf_command='vtysh -c "show bgp vrf {vrf} ipv6 unicast {target}"',
        ),
    ],
    table_command=_vtysh_options("json"),
    field=Text(description="IP Address, Prefix, or Hostname"),
    platforms=PLATFORMS,
)

FRRouting_BGPASPath, FRRouting_BGPASPathTable = builtin_pair(
    id="__hyperglass_frr_bgp_aspath__",
    name="BGP AS Path",
    rules=[
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                'vtysh -c "show bgp ipv4 unicast regexp {target}"',
                'vtysh -c "show bgp ipv6 unicast regexp {target}"',
            ],
            vrf_commands=[
                'vtysh -c "show bgp vrf {vrf} ipv4 unicast regexp {target}"',
                'vtysh -c "show bgp vrf {vrf} ipv6 unicast regexp {target}"',
            ],
        )
    ],
    # `regexp` has no `json detail` form, so these routes carry no communities.
    table_command=_vtysh_options("json"),
    field=Text(description="AS Path Regular Expression"),
    platforms=PLATFORMS,
)

FRRouting_BGPCommunity, FRRouting_BGPCommunityTable = builtin_pair(
    id="__hyperglass_frr_bgp_community__",
    name="BGP Community",
    rules=[
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                'vtysh -c "show bgp ipv4 unicast community {target}"',
                'vtysh -c "show bgp ipv6 unicast community {target}"',
            ],
            vrf_commands=[
                'vtysh -c "show bgp vrf {vrf} ipv4 unicast community {target}"',
                'vtysh -c "show bgp vrf {vrf} ipv6 unicast community {target}"',
            ],
        )
    ],
    table_command=_vtysh_options("json", "detail"),
    field=Text(description="BGP Community String"),
    platforms=PLATFORMS,
)

FRRouting_Ping = BuiltinDirective(
    id="__hyperglass_frr_ping__",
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

FRRouting_Traceroute = BuiltinDirective(
    id="__hyperglass_frr_traceroute__",
    name="Traceroute",
    rules=[
        RuleWithIPv4(
            condition="0.0.0.0/0",
            action="permit",
            command="traceroute -4 -n -q 1 -w 1 -s {source4} {target}",
        ),
        RuleWithIPv6(
            condition="::/0",
            action="permit",
            command="traceroute -6 -n -q 1 -w 1 -s {source6} {target}",
        ),
    ],
    field=Text(description="IP Address, Prefix, or Hostname"),
    platforms=PLATFORMS,
)
