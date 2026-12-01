"""Parse FRR JSON Response to Structured Data."""

# Standard Library
import json
import typing as t

# Third Party
from pydantic import PrivateAttr

# Project
from hyperglass.exceptions.private import ParsingError
from hyperglass.models.parsing.frr import FRRBGPTable, frr_bgp_table

# Local
from .._structured_bgp import StructuredBGPPlugin

if t.TYPE_CHECKING:
    # Project
    from hyperglass.models.data import BGPRouteTable, OutputDataModel


def _prefix_paths(prefix: str, paths: t.Union[t.Dict, t.List]) -> t.List:
    """Separate a matching Cumulus FRR 7.5 prefix header from its detail paths."""
    if isinstance(paths, dict):
        return paths["paths"]
    if (
        paths
        and isinstance(paths[0], dict)
        and set(paths[0]) == {"prefix", "advertisedTo"}
        and paths[0]["prefix"] == prefix
        and isinstance(paths[0]["advertisedTo"], dict)
    ):
        return paths[1:]
    return paths


def _load_response(response: str) -> t.Dict:
    """Require an object before accessing FRR response fields."""
    parsed = json.loads(response)
    if not isinstance(parsed, dict):
        raise ParsingError("Expected a JSON object in response data")
    return parsed


def parse_frr(output: t.Sequence[str], vrf: t.Optional[str] = None) -> "OutputDataModel":
    """Parse a FRR BGP JSON response.

    The VRF comes from the response's `vrfName` where FRR reports it (AS path and
    community queries). A single-prefix lookup does not report it, so the device's
    configured VRF is used, then `default`.
    """
    return BGPRoutePluginFrr.parse_output(output, vrf=vrf or "default")


class BGPRoutePluginFrr(StructuredBGPPlugin):
    """Coerce a FRR route table in JSON format to a standard BGP Table structure."""

    _hyperglass_builtin: bool = PrivateAttr(True)
    text_fallback: t.ClassVar[bool] = False
    platforms: t.Sequence[str] = ("frr", "vyos", "sonic", "cumulus_linux")
    directives: t.Sequence[str] = (
        "__hyperglass_frr_bgp_route_table__",
        "__hyperglass_frr_bgp_aspath_table__",
        "__hyperglass_frr_bgp_community_table__",
        "__hyperglass_vyos_bgp_route_table__",
        "__hyperglass_vyos_bgp_aspath_table__",
        "__hyperglass_vyos_bgp_community_table__",
        "__hyperglass_sonic_bgp_route_table__",
        "__hyperglass_sonic_bgp_aspath_table__",
        "__hyperglass_sonic_bgp_community_table__",
        "__hyperglass_cumulus_linux_bgp_route_table__",
        "__hyperglass_cumulus_linux_bgp_aspath_table__",
        "__hyperglass_cumulus_linux_bgp_community_table__",
    )

    @classmethod
    def parse_response(cls, response: str, *, vrf: str, **_: t.Any) -> t.Optional["BGPRouteTable"]:
        """Parse one FRR `show bgp ... json` response."""
        parsed = _load_response(response)

        # A target that is not in the RIB returns an empty object.
        if not parsed:
            return None

        # AS path and community queries return routes keyed by prefix: a list of
        # summary paths, or with `json detail`, an object holding detail paths.
        if "routes" in parsed:
            tables = [
                FRRBGPTable(prefix=prefix, paths=_prefix_paths(prefix, paths))
                for prefix, paths in parsed["routes"].items()
            ]
        else:
            tables = [FRRBGPTable(**parsed)]

        if not tables:
            return None

        return frr_bgp_table(tables, vrf=parsed.get("vrfName") or vrf)
