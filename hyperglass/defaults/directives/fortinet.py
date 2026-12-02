"""FortiOS queries in the account's current VDOM and routing context."""

# Project
from hyperglass.models.directive import BuiltinDirective
from hyperglass.defaults.directives import ip_rules, text_field, builtin_pair

__all__ = ("Fortinet_BGPRoute", "Fortinet_BGPRouteTable", "Fortinet_Ping", "Fortinet_Traceroute")
NAME = "Fortinet FortiGate"
PLATFORMS = ["fortinet"]

Fortinet_BGPRoute, Fortinet_BGPRouteTable = builtin_pair(
    id="__hyperglass_fortinet_bgp_route__",
    name="BGP Route",
    platforms=PLATFORMS,
    field=text_field("address_or_prefix"),
    rules=ip_rules(
        ipv4="get router info bgp network {target}",
        ipv6="get router info6 bgp network {target}",
    ),
)
Fortinet_Ping = BuiltinDirective(
    id="__hyperglass_fortinet_ping__",
    name="Ping",
    platforms=PLATFORMS,
    field=text_field("host"),
    rules=ip_rules(
        ipv4={
            "commands": [
                "execute ping-options reset",
                "execute ping-options repeat-count 5",
                "execute ping-options timeout 1",
                "execute ping-options source {source4}",
                "execute ping {target}",
                "execute ping-options reset",
            ],
        },
        ipv6={
            "commands": [
                "execute ping6-options reset",
                "execute ping6-options repeat-count 5",
                "execute ping6-options timeout 1",
                "execute ping6-options source6 {source6}",
                "execute ping6 {target}",
                "execute ping6-options reset",
            ],
        },
    ),
)
Fortinet_Traceroute = BuiltinDirective(
    id="__hyperglass_fortinet_traceroute__",
    name="Traceroute",
    platforms=PLATFORMS,
    field=text_field("host"),
    rules=ip_rules(
        ipv4={
            "commands": [
                "execute traceroute-options reset",
                "execute traceroute-options queries 1",
                "execute traceroute-options source {source4}",
                "execute traceroute {target}",
                "execute traceroute-options reset",
            ],
        },
        ipv6="execute tracert6 {target}",
    ),
)
