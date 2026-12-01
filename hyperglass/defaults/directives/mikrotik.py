"""Default Mikrotik Directives."""

# Project
from hyperglass.models.directive import (
    RuleWithPattern,
    BuiltinDirective,
)
from hyperglass.defaults.directives import ip_rules, text_field, builtin_pair

__all__ = (
    "Mikrotik_BGPASPath",
    "Mikrotik_BGPCommunity",
    "Mikrotik_BGPRoute",
    "Mikrotik_Ping",
    "Mikrotik_Traceroute",
    "MikrotikBGPRouteTable",
    "MikrotikBGPASPathTable",
    "MikrotikBGPCommunityTable",
)

NAME = "Mikrotik"
PLATFORMS = ["mikrotik_routeros", "mikrotik_switchos"]
# RouterOS 6 has no `routing route` menu. Its BGP routes are in `ip route` and `ipv6 route`,
# with `bgp-` attributes. A device without `os_version` falls back when it rejects the
# RouterOS 7 command. VRF queries use RouterOS 7 commands only.
ROUTEROS6 = "<7"
# One command, so the automatic fallback also covers both address families.
ROUTEROS6_BOTH_FAMILIES = (
    'ip route print detail without-paging where bgp and {attr}~"{{target}}"; '
    'ipv6 route print detail without-paging where bgp and {attr}~"{{target}}"'
)

Mikrotik_BGPRoute, MikrotikBGPRouteTable = builtin_pair(
    id="__hyperglass_mikrotik_bgp_route__",
    name="BGP Route",
    rules=ip_rules(
        ipv4={
            "command": "routing route print detail without-paging where {target} in dst-address bgp and dst-address !=0.0.0.0/0",
            "fallback_command": "ip route print detail without-paging where {target} in dst-address bgp and dst-address !=0.0.0.0/0",
            "vrf_command": "routing route print detail without-paging where {target} in dst-address bgp and dst-address !=0.0.0.0/0 and routing-table={vrf}",
        },
        ipv6={
            "command": "routing route print detail without-paging where {target} in dst-address bgp and dst-address !=::/0",
            "fallback_command": "ipv6 route print detail without-paging where {target} in dst-address bgp and dst-address !=::/0",
            "vrf_command": "routing route print detail without-paging where {target} in dst-address bgp and dst-address !=::/0 and routing-table={vrf}",
        },
        fallback_os_version=ROUTEROS6,
    ),
    field=text_field("target"),
    plugins=["mikrotik_garbage_output", "bgp_routestr_mikrotik"],
    platforms=PLATFORMS,
)

Mikrotik_BGPASPath, MikrotikBGPASPathTable = builtin_pair(
    id="__hyperglass_mikrotik_bgp_aspath__",
    name="BGP AS Path",
    rules=[
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                'routing route print detail without-paging where bgp and bgp.as-path~"{target}"',
            ],
            fallback_command=ROUTEROS6_BOTH_FAMILIES.format(attr="bgp-as-path"),
            fallback_os_version=ROUTEROS6,
            vrf_commands=[
                'routing route print detail without-paging where bgp and bgp.as-path~"{target}" and routing-table={vrf}',
            ],
        )
    ],
    field=text_field("aspath"),
    plugins=["mikrotik_garbage_output", "bgp_routestr_mikrotik"],
    platforms=PLATFORMS,
)

Mikrotik_BGPCommunity, MikrotikBGPCommunityTable = builtin_pair(
    id="__hyperglass_mikrotik_bgp_community__",
    name="BGP Community",
    rules=[
        RuleWithPattern(
            condition="*",
            action="permit",
            commands=[
                'routing route print detail without-paging where bgp and bgp.communities~"{target}"',
            ],
            fallback_command=ROUTEROS6_BOTH_FAMILIES.format(attr="bgp-communities"),
            fallback_os_version=ROUTEROS6,
            vrf_commands=[
                'routing route print detail without-paging where bgp and bgp.communities~"{target}" and routing-table={vrf}',
            ],
        )
    ],
    field=text_field("community"),
    plugins=["mikrotik_garbage_output", "bgp_routestr_mikrotik"],
    platforms=PLATFORMS,
)

Mikrotik_Ping = BuiltinDirective(
    id="__hyperglass_mikrotik_ping__",
    name="Ping",
    rules=ip_rules(
        ipv4="ping src-address={source4} count=5 {target}",
        ipv6="ping src-address={source6} count=5 {target}",
        vrf_command="ping vrf={vrf} count=5 {target}",
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)

Mikrotik_Traceroute = BuiltinDirective(
    id="__hyperglass_mikrotik_traceroute__",
    name="Traceroute",
    rules=ip_rules(
        ipv4="tool traceroute src-address={source4} timeout=1 duration=30 count=3 {target}",
        ipv6="tool traceroute src-address={source6} timeout=1 duration=30 count=3 {target}",
        vrf_command="tool traceroute vrf={vrf} timeout=1 duration=30 count=3 {target}",
    ),
    field=text_field("target"),
    platforms=PLATFORMS,
)
