"""PAN-OS classic virtual-router BGP and source-selected diagnostics."""

# Project
from hyperglass.models.directive import BuiltinDirective
from hyperglass.defaults.directives import ip_rules, text_field, builtin_pair

__all__ = ("PANOS_BGPRoute", "PANOS_BGPRouteTable", "PANOS_Ping", "PANOS_Traceroute")
NAME = "Palo Alto PAN-OS"
PLATFORMS = ["paloalto_panos"]

PANOS_BGPRoute, PANOS_BGPRouteTable = builtin_pair(
    id="__hyperglass_paloalto_panos_bgp_route__",
    name="BGP Route",
    platforms=PLATFORMS,
    field=text_field("exact_prefix"),
    rules=ip_rules(
        ipv4={
            "command": "show routing protocol bgp loc-rib-detail prefix {target} virtual-router default afi ipv4 safi unicast",
            "vrf_command": "show routing protocol bgp loc-rib-detail prefix {target} virtual-router {vrf} afi ipv4 safi unicast",
        },
        ipv6={
            "command": "show routing protocol bgp loc-rib-detail prefix {target} virtual-router default afi ipv6 safi unicast",
            "vrf_command": "show routing protocol bgp loc-rib-detail prefix {target} virtual-router {vrf} afi ipv6 safi unicast",
        },
    ),
)
PANOS_Ping = BuiltinDirective(
    id="__hyperglass_paloalto_panos_ping__",
    name="Ping",
    platforms=PLATFORMS,
    field=text_field("host"),
    rules=ip_rules(
        ipv4="ping count 5 source {source4} host {target}",
        ipv6="ping count 5 inet6 yes source {source6} host {target}",
    ),
)
PANOS_Traceroute = BuiltinDirective(
    id="__hyperglass_paloalto_panos_traceroute__",
    name="Traceroute",
    platforms=PLATFORMS,
    field=text_field("host"),
    rules=ip_rules(
        ipv4="traceroute ipv4 yes max-ttl 30 wait 1 no-resolve yes source {source4} host {target}",
        ipv6="traceroute ipv6 yes max-ttl 30 wait 1 no-resolve yes source {source6} host {target}",
    ),
)
