"""Coerce a Huawei route table in text format to a standard BGP Table structure."""

# Standard Library
from typing import TYPE_CHECKING, Any, Optional, Sequence

# Third Party
from pydantic import PrivateAttr

# Project
from hyperglass.constants import HUAWEI_PLATFORMS
from hyperglass.models.parsing.huawei import HuaweiBGPTable

# Local
from .._structured_bgp import StructuredBGPPlugin

if TYPE_CHECKING:
    # Project
    from hyperglass.models.data import BGPRouteTable, OutputDataModel


def parse_huawei(output: Sequence[str], vrf: Optional[str] = None) -> "OutputDataModel":
    """Parse a Huawei BGP text response.

    VRP prints the VPN instance only in some formats, so the VRF comes from the device.
    """
    return BGPSTRRoutePluginHuawei.parse_output(output, vrf=vrf or "default")


class BGPSTRRoutePluginHuawei(StructuredBGPPlugin):
    """Coerce a Huawei route table in text format to a standard BGP Table structure."""

    _hyperglass_builtin: bool = PrivateAttr(True)
    platforms: Sequence[str] = HUAWEI_PLATFORMS
    directives: Sequence[str] = (
        "__hyperglass_huawei_bgp_route_table__",
        "__hyperglass_huawei_bgp_aspath_table__",
        "__hyperglass_huawei_bgp_community_table__",
    )

    @classmethod
    def parse_response(cls, response: str, *, vrf: str, **_: Any) -> Optional["BGPRouteTable"]:
        """Parse one VRP response."""
        validated = HuaweiBGPTable.parse_text(response)
        # A target or filter with no matching routes returns no paths.
        return validated.bgp_table(vrf=vrf) if validated.routes else None
