"""Default VyOS Directives."""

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
    "VyOS_BGPASPath",
    "VyOS_BGPCommunity",
    "VyOS_BGPRoute",
    "VyOS_Ping",
    "VyOS_Traceroute",
    "VyOS_BGPRouteTable",
    "VyOS_BGPASPathTable",
    "VyOS_BGPCommunityTable",
)

NAME = "VyOS"
PLATFORMS = ["vyos"]


def _vtysh_json(*options: str):
    """Return a table command builder for the FRR form of an op-mode command.

    VyOS op mode has no JSON form, so the table output reads FRR JSON from the vtysh shell.
    """

    def convert(command: str) -> str:
        for family in ("ipv4", "ipv6"):
            command = command.replace(f" {family} ", f" {family} unicast ")
        return 'vtysh -c "{} {}"'.format(command.replace('"', ""), " ".join(options))

    return convert


VyOS_BGPRoute, VyOS_BGPRouteTable = builtin_pair(
    id="__hyperglass_vyos_bgp_route__",
    name="BGP Route",
    rules=[
        RuleWithIPv4(
            condition="0.0.0.0/0",
            action="permit",
            command="show bgp ipv4 {target}",
            vrf_command="show bgp vrf {vrf} ipv4 {target}",
        ),
        RuleWithIPv6(
            condition="::/0",
            action="permit",
            command="show bgp ipv6 {target}",
            vrf_command="show bgp vrf {vrf} ipv6 {target}",
        ),
    ],
    table_command=_vtysh_json("json"),
    field=Text(description="IP Address, Prefix, or Hostname"),
    platforms=PLATFORMS,
)

VyOS_BGPASPath, VyOS_BGPASPathTable = builtin_pair(
    id="__hyperglass_vyos_bgp_aspath__",
    name="BGP AS Path",
    rules=[
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                'show bgp ipv4 regexp "{target}"',
                'show bgp ipv6 regexp "{target}"',
            ],
            vrf_commands=[
                'show bgp vrf {vrf} ipv4 regexp "{target}"',
                'show bgp vrf {vrf} ipv6 regexp "{target}"',
            ],
        )
    ],
    table_command=_vtysh_json("json"),
    field=Text(description="AS Path Regular Expression"),
    platforms=PLATFORMS,
)

VyOS_BGPCommunity, VyOS_BGPCommunityTable = builtin_pair(
    id="__hyperglass_vyos_bgp_community__",
    name="BGP Community",
    rules=[
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                "show bgp ipv4 community {target}",
                "show bgp ipv6 community {target}",
            ],
            vrf_commands=[
                "show bgp vrf {vrf} ipv4 community {target}",
                "show bgp vrf {vrf} ipv6 community {target}",
            ],
        )
    ],
    table_command=_vtysh_json("json", "detail"),
    field=Text(description="BGP Community String"),
    platforms=PLATFORMS,
)

VyOS_Ping = BuiltinDirective(
    id="__hyperglass_vyos_ping__",
    name="Ping",
    rules=[
        RuleWithIPv4(
            condition="0.0.0.0/0",
            action="permit",
            command="ping {target} count 5 interface {source4}",
            vrf_command="ping {target} vrf {vrf} count 5",
        ),
        RuleWithIPv6(
            condition="::/0",
            action="permit",
            command="ping {target} count 5 interface {source6}",
            vrf_command="ping {target} vrf {vrf} count 5",
        ),
    ],
    field=Text(description="IP Address, Prefix, or Hostname"),
    platforms=PLATFORMS,
)

VyOS_Traceroute = BuiltinDirective(
    id="__hyperglass_vyos_traceroute__",
    name="Traceroute",
    rules=[
        RuleWithIPv4(
            condition="0.0.0.0/0",
            action="permit",
            command="traceroute {target} source-address {source4} icmp",
            vrf_command="traceroute {target} vrf {vrf} icmp",
        ),
        RuleWithIPv6(
            condition="::/0",
            action="permit",
            command="traceroute {target} source-address {source6} icmp",
            vrf_command="traceroute {target} vrf {vrf} icmp",
        ),
    ],
    field=Text(description="IP Address, Prefix, or Hostname"),
    platforms=PLATFORMS,
)
