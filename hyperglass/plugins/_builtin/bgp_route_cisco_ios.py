"""Parse Cisco IOS, IOS-XR and NX-OS Text Responses to Structured Data."""

# Standard Library
import typing as t

# Third Party
from pydantic import PrivateAttr

# Project
from hyperglass.models.parsing.cisco_ios import cisco_ios_bgp_table, parse_cisco_ios_routes

# Local
from .._structured_bgp import StructuredBGPPlugin

if t.TYPE_CHECKING:
    # Project
    from hyperglass.models.data import BGPRouteTable, OutputDataModel


def parse_cisco_ios(
    output: t.Sequence[str], platform: str = "cisco_ios", vrf: str = "default"
) -> "OutputDataModel":
    """Parse Cisco `show bgp` responses."""
    return BGPRoutePluginCiscoIOS.parse_output(output, vrf=vrf, platform=platform)


class BGPRoutePluginCiscoIOS(StructuredBGPPlugin):
    """Coerce a Cisco IOS, IOS-XR or NX-OS route table in text to a standard BGP Table."""

    _hyperglass_builtin: bool = PrivateAttr(True)
    platforms: t.Sequence[str] = ("cisco_ios", "cisco_xr", "cisco_nxos")
    directives: t.Sequence[str] = tuple(
        f"__hyperglass_{platform}_bgp_{kind}_table__"
        for platform in ("cisco_ios", "cisco_xr", "cisco_nxos")
        for kind in ("route", "aspath", "community")
    )

    @classmethod
    def parse_response(
        cls, response: str, *, vrf: str, platform: str
    ) -> t.Optional["BGPRouteTable"]:
        """Parse one Cisco response."""
        routes = parse_cisco_ios_routes(response, platform or "cisco_ios")
        # A target or filter with no matching routes returns no paths.
        return cisco_ios_bgp_table(routes, platform or "cisco_ios", vrf) if routes else None
