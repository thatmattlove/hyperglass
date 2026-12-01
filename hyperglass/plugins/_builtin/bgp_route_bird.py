"""Parse BIRD Text Response to Structured Data."""

# Standard Library
import re
import typing as t

# Third Party
from pydantic import PrivateAttr

# Project
from hyperglass.models.parsing.bird import bird_bgp_table, parse_bird_routes

# Local
from .._structured_bgp import StructuredBGPPlugin

if t.TYPE_CHECKING:
    # Project
    from hyperglass.models.data import BGPRouteTable, OutputDataModel
    from hyperglass.models.api.query import Query

    # Local
    from .._output import OutputType


def parse_bird(output: t.Sequence[str], vrf: str = "default") -> "OutputDataModel":
    """Parse a BIRD `show route all` response."""
    return BGPRoutePluginBird.parse_output(output, vrf=vrf)


class BGPRoutePluginBird(StructuredBGPPlugin):
    """Coerce a BIRD route table in text format to a standard BGP Table structure."""

    _hyperglass_builtin: bool = PrivateAttr(True)
    platforms: t.Sequence[str] = ("bird",)
    directives: t.Sequence[str] = (
        "__hyperglass_bird_bgp_route__",
        "__hyperglass_bird_bgp_aspath__",
        "__hyperglass_bird_bgp_community__",
        "__hyperglass_bird_bgp_route_table__",
        "__hyperglass_bird_bgp_aspath_table__",
        "__hyperglass_bird_bgp_community_table__",
    )

    @classmethod
    def parse_response(cls, response: str, *, vrf: str, **_: t.Any) -> t.Optional["BGPRouteTable"]:
        """Parse one BIRD response."""
        routes = parse_bird_routes(response)
        # A filter with no matching routes prints only the table header.
        return bird_bgp_table(routes, vrf) if routes else None

    def process_text(self, *, output: "OutputType", query: "Query") -> "OutputType":
        """Report an empty reply when the text holds only BIRD banner and header lines."""
        # Only known banner/header lines prove an empty reply. Preserve any other
        # text, including unfamiliar route formats and diagnostics.
        responses = [output] if isinstance(output, str) else output
        lines = [line.strip() for response in responses for line in response.splitlines()]
        if all(
            not line
            or re.fullmatch(r"BIRD [\w.+-]+ ready\.", line)
            or re.fullmatch(r"Table [\w.:-]+:", line)
            for line in lines
        ):
            return None
        return output
