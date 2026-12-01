"""Parse Arista JSON Response to Structured Data."""

# Standard Library
import json
import typing as t

# Third Party
from pydantic import PrivateAttr

# Project
from hyperglass.models.parsing.arista_eos import AristaBGPTable

# Local
from .._structured_bgp import StructuredBGPPlugin

if t.TYPE_CHECKING:
    # Project
    from hyperglass.models.data import BGPRouteTable, OutputDataModel


def parse_arista(output: t.Sequence[str]) -> "OutputDataModel":
    """Parse a Arista BGP JSON response."""
    return BGPRoutePluginArista.parse_output(output)


class BGPRoutePluginArista(StructuredBGPPlugin):
    """Coerce a Arista route table in JSON format to a standard BGP Table structure."""

    _hyperglass_builtin: bool = PrivateAttr(True)
    text_fallback: t.ClassVar[bool] = False
    platforms: t.Sequence[str] = ("arista_eos",)
    directives: t.Sequence[str] = (
        "__hyperglass_arista_eos_bgp_route_table__",
        "__hyperglass_arista_eos_bgp_aspath_table__",
        "__hyperglass_arista_eos_bgp_community_table__",
    )

    @classmethod
    def parse_response(cls, response: str, **_: t.Any) -> t.Optional["BGPRouteTable"]:
        """Parse one EOS `show ip bgp ... | json` response."""
        parsed: t.Dict = json.loads(response)
        vrf = list(parsed["vrfs"].keys())[0]
        bgp_table = AristaBGPTable(**parsed["vrfs"][vrf]).bgp_table()
        # A target or filter with no matching routes returns no paths.
        return bgp_table if bgp_table.routes else None
