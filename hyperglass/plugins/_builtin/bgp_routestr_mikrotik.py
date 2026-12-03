"""Coerce a MikroTik route table in text format to a standard BGP Table structure."""

# Standard Library
from typing import TYPE_CHECKING, Any, Union, ClassVar, Optional, Sequence

# Third Party
from pydantic import PrivateAttr

# Project
from hyperglass.constants import MIKROTIK_PLATFORMS
from hyperglass.models.parsing.mikrotik import MikrotikBGPTable

# Local
from .._structured_bgp import StructuredBGPPlugin

if TYPE_CHECKING:
    # Project
    from hyperglass.models.data import BGPRouteTable, OutputDataModel


def parse_mikrotik(output: Union[str, Sequence[str]], vrf: str = "default") -> "OutputDataModel":
    """Parse a MikroTik BGP text response."""
    return BGPSTRRoutePluginMikrotik.parse_output(output, vrf=vrf)


class BGPSTRRoutePluginMikrotik(StructuredBGPPlugin):
    """Coerce a MikroTik route table in text format to a standard BGP Table structure."""

    _hyperglass_builtin: bool = PrivateAttr(True)
    # All responses are parsed together as one RouterOS table.
    join_responses: ClassVar[bool] = True
    platforms: Sequence[str] = (*MIKROTIK_PLATFORMS, "mikrotik")

    directives: Sequence[str] = (
        "__hyperglass_mikrotik_bgp_route_table__",
        "__hyperglass_mikrotik_bgp_aspath_table__",
        "__hyperglass_mikrotik_bgp_community_table__",
    )

    @classmethod
    def parse_response(cls, response: str, *, vrf: str, **_: Any) -> Optional["BGPRouteTable"]:
        """Parse the combined RouterOS or SwitchOS response."""
        return MikrotikBGPTable.parse_text(response).bgp_table(vrf)
