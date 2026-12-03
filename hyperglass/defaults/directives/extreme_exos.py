"""Default Extreme Networks EXOS Directives."""

# Project
from hyperglass.models.directive import (
    RuleWithPattern,
    BuiltinDirective,
)
from hyperglass.defaults.directives import ip_rules, text_field, builtin_pair

__all__ = (
    "ExtremeEXOS_BGPASPath",
    "ExtremeEXOS_BGPCommunity",
    "ExtremeEXOS_BGPRoute",
    "ExtremeEXOS_Ping",
    "ExtremeEXOS_Traceroute",
    "ExtremeEXOS_BGPRouteTable",
    "ExtremeEXOS_BGPASPathTable",
    "ExtremeEXOS_BGPCommunityTable",
)

NAME = "Extreme EXOS"
PLATFORMS = ["extreme_exos"]


# EXOS has no longest-match BGP lookup for an address; `network` needs the prefix.
def _route_rules():
    return ip_rules(
        ipv4={
            "le": 31,
            "command": "show bgp routes detail ipv4-unicast network {target} exact",
            "vrf_command": "show bgp routes detail ipv4-unicast network {target} exact vr {vrf}",
        },
        ipv6={
            "le": 127,
            "command": "show bgp routes detail ipv6-unicast network {target} exact",
            "vrf_command": "show bgp routes detail ipv6-unicast network {target} exact vr {vrf}",
        },
    )


def _aspath_rules():
    return [
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                'show bgp routes detail ipv4-unicast as-path "{target}"',
                'show bgp routes detail ipv6-unicast as-path "{target}"',
            ],
            vrf_commands=[
                'show bgp routes detail ipv4-unicast as-path "{target}" vr {vrf}',
                'show bgp routes detail ipv6-unicast as-path "{target}" vr {vrf}',
            ],
        )
    ]


# The community target reaches the device as `AS : value`; see the EXOS formatter.
def _community_rules():
    return [
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                "show bgp routes detail ipv4-unicast community {target}",
                "show bgp routes detail ipv6-unicast community {target}",
            ],
            vrf_commands=[
                "show bgp routes detail ipv4-unicast community {target} vr {vrf}",
                "show bgp routes detail ipv6-unicast community {target} vr {vrf}",
            ],
        )
    ]


ExtremeEXOS_BGPRoute, ExtremeEXOS_BGPRouteTable = builtin_pair(
    id="__hyperglass_extreme_exos_bgp_route__",
    name="BGP Route",
    rules=_route_rules(),
    field=text_field("prefix"),
    platforms=PLATFORMS,
)

ExtremeEXOS_BGPASPath, ExtremeEXOS_BGPASPathTable = builtin_pair(
    id="__hyperglass_extreme_exos_bgp_aspath__",
    name="BGP AS Path",
    rules=_aspath_rules(),
    field=text_field("aspath"),
    platforms=PLATFORMS,
)

ExtremeEXOS_BGPCommunity, ExtremeEXOS_BGPCommunityTable = builtin_pair(
    id="__hyperglass_extreme_exos_bgp_community__",
    name="BGP Community",
    rules=_community_rules(),
    field=text_field("community"),
    platforms=PLATFORMS,
)

ExtremeEXOS_Ping = BuiltinDirective(
    id="__hyperglass_extreme_exos_ping__",
    name="Ping",
    rules=ip_rules(
        ipv4={
            "command": "ping count 5 {target} from {source4}",
            "vrf_command": "ping vr {vrf} count 5 {target} from {source4}",
        },
        ipv6={
            "command": "ping count 5 ipv6 {target} from {source6}",
            "vrf_command": "ping vr {vrf} count 5 ipv6 {target} from {source6}",
        },
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)

ExtremeEXOS_Traceroute = BuiltinDirective(
    id="__hyperglass_extreme_exos_traceroute__",
    name="Traceroute",
    rules=ip_rules(
        ipv4={
            "command": "traceroute {target} from {source4}",
            "vrf_command": "traceroute vr {vrf} {target} from {source4}",
        },
        ipv6={
            "command": "traceroute ipv6 {target} from {source6}",
            "vrf_command": "traceroute vr {vrf} ipv6 {target} from {source6}",
        },
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)
