"""Arrcus ArcOS BGP commands over ConfD OpenConfig JSON."""

# Project
from hyperglass.models.directive import (
    Text,
    RuleWithIPv4,
    RuleWithIPv6,
)
from hyperglass.defaults.directives import builtin_pair

__all__ = ("ARCOS_BGPRoute", "ARCOS_BGPRouteTable")
NAME = "Arrcus ArcOS"
PLATFORMS = ["arrcus_arcos"]

# The documented ConfD show path returns the BGP protocol instance as OpenConfig JSON.
# Both text and table directives require the ArcOS plugin's exact-prefix filter.
# Never return this command's raw output. The vendor default instance name is BGP.
_SHOW = "echo 'show network-instance default protocol BGP BGP | display json' | confd_cli -C"
_SHOW_VRF = "echo 'show network-instance {vrf} protocol BGP BGP | display json' | confd_cli -C"

ARCOS_BGPRoute, ARCOS_BGPRouteTable = builtin_pair(
    id="__hyperglass_arrcus_arcos_bgp_route__",
    name="BGP Route",
    platforms=PLATFORMS,
    field=Text(description="Exact prefix (addresses query /32 or /128)"),
    rules=[
        RuleWithIPv4(
            condition="0.0.0.0/0",
            command=_SHOW,
            vrf_command=_SHOW_VRF,
        ),
        RuleWithIPv6(
            condition="::/0",
            command=_SHOW,
            vrf_command=_SHOW_VRF,
        ),
    ],
)
