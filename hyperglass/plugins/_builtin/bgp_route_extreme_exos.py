"""Parse Extreme EXOS Text Response to Structured Data."""

# Standard Library
import typing as t

# Third Party
from pydantic import PrivateAttr

# Project
from hyperglass.models.parsing.extreme_exos import (
    extreme_exos_bgp_table,
    parse_extreme_exos_routes,
)

# Local
from .._structured_bgp import StructuredBGPPlugin

if t.TYPE_CHECKING:
    # Project
    from hyperglass.models.data import BGPRouteTable, OutputDataModel


def parse_extreme_exos(output: t.Sequence[str], vrf: str = "default") -> "OutputDataModel":
    """Parse EXOS `show bgp routes detail` responses."""
    return BGPRoutePluginExtremeEXOS.parse_output(output, vrf=vrf)


class BGPRoutePluginExtremeEXOS(StructuredBGPPlugin):
    """Coerce an EXOS route table in text format to a standard BGP Table structure."""

    _hyperglass_builtin: bool = PrivateAttr(True)
    platforms: t.Sequence[str] = ("extreme_exos",)
    directives: t.Sequence[str] = (
        "__hyperglass_extreme_exos_bgp_route_table__",
        "__hyperglass_extreme_exos_bgp_aspath_table__",
        "__hyperglass_extreme_exos_bgp_community_table__",
    )

    @classmethod
    def parse_response(cls, response: str, *, vrf: str, **_: t.Any) -> t.Optional["BGPRouteTable"]:
        """Parse one EXOS response."""
        routes = parse_extreme_exos_routes(response)
        # A target or filter with no matching routes returns no paths.
        return extreme_exos_bgp_table(routes, vrf) if routes else None
