"""Parse OpenBGPD JSON Response to Structured Data."""

# Standard Library
import json
import typing as t

# Third Party
from pydantic import PrivateAttr

# Project
from hyperglass.exceptions.private import ParsingError
from hyperglass.models.parsing.openbgpd import OpenBGPDRib

# Local
from .._structured_bgp import StructuredBGPPlugin

if t.TYPE_CHECKING:
    # Project
    from hyperglass.models.data import BGPRouteTable, OutputDataModel


def parse_openbgpd(output: t.Sequence[str], vrf: str = "default") -> "OutputDataModel":
    """Parse an OpenBGPD `bgpctl -j` RIB response."""
    return BGPRoutePluginOpenBGPD.parse_output(output, vrf=vrf)


class BGPRoutePluginOpenBGPD(StructuredBGPPlugin):
    """Coerce an OpenBGPD RIB in JSON format to a standard BGP Table structure."""

    _hyperglass_builtin: bool = PrivateAttr(True)
    text_fallback: t.ClassVar[bool] = False
    platforms: t.Sequence[str] = ("openbgpd",)
    directives: t.Sequence[str] = (
        "__hyperglass_openbgpd_bgp_route_table__",
        "__hyperglass_openbgpd_bgp_aspath_table__",
        "__hyperglass_openbgpd_bgp_community_table__",
    )

    @classmethod
    def parse_response(cls, response: str, *, vrf: str, **_: t.Any) -> t.Optional["BGPRouteTable"]:
        """Parse one OpenBGPD response."""
        parsed = json.loads(response)
        if not isinstance(parsed, dict):
            raise ParsingError("Expected a JSON object in response data")
        # A filter with no matching routes returns an empty object.
        if not parsed.get("rib"):
            return None
        return OpenBGPDRib(**parsed).bgp_table(vrf)
