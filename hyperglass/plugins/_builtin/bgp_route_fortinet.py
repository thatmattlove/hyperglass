"""Parse complete FortiOS BGP detail paths in a single routing context."""

# Standard Library
import re
import typing as t
from ipaddress import ip_address, ip_network

# Third Party
from pydantic import PrivateAttr

# Project
from hyperglass.util import parse_as_path, parse_communities, as_path_ends_in_set
from hyperglass.constants import RPKIState
from hyperglass.models.data import BGPRouteTable

# Local
from .._structured_bgp import StructuredBGPPlugin

HEADER = re.compile(r"^(?:VRF (\d+) )?BGP routing table entry for (\S+)", re.MULTILINE)
PATH = re.compile(r"^  (Local|[\d({\[].*)$", re.MULTILINE)
# FortiOS prints this when no BGP route covers the target.
NOT_FOUND = "% Network not in table"
HOP = re.compile(r"^    (\S+)(?: \(inaccessible\))? from (\S+) \(([^)]+)\)", re.MULTILINE)


def _path(prefix: str, path: str, block: str) -> dict:
    hop = HOP.search(block)
    origin = re.search(r"^      Origin ([^\n]+)", block, re.MULTILINE)
    if not hop or not origin or "Last update:" not in block:
        raise ValueError("Incomplete FortiOS path")
    as_path = [] if path == "Local" else parse_as_path(path, strict=True)
    # MED and weight may be omitted when zero. Local preference must be present.
    pref = re.search(r"\blocalpref (\d+)\b", origin[1])
    if not pref:
        raise ValueError("Missing local preference")
    metric = re.search(r"\bmetric (\d+)\b", origin[1])
    weight = re.search(r"\bweight (\d+)\b", origin[1])
    communities = re.search(r"^      Community: ([^\n]*)", block, re.MULTILINE)
    ext_communities = re.search(r"^      Extended Community: ([^\n]*)", block, re.MULTILINE)
    return {
        "prefix": prefix,
        "next_hop": str(ip_address(hop[1])),
        "peer_rid": str(ip_address(hop[2])),
        "source_rid": str(ip_address(hop[3])),
        "as_path": as_path,
        "as_set_origin": as_path_ends_in_set(path),
        "active": bool(re.search(r"(?:^|,\s*)best(?:,|$)", origin[1])),
        "local_preference": int(pref[1]),
        "med": int(metric[1]) if metric else 0,
        "weight": int(weight[1]) if weight else 0,
        "communities": parse_communities(communities[1]) if communities else [],
        "ext_communities": parse_communities(ext_communities[1]) if ext_communities else [],
        "age": -1,
        "rpki_state": RPKIState.UNVERIFIED,
    }


def parse_fortinet(text: str) -> BGPRouteTable:
    """Require the advertised path count and reject combined VRF responses."""
    headers = list(HEADER.finditer(text))
    counts = re.findall(r"^Paths: \((\d+) available", text, re.MULTILINE)
    if len(headers) != 1 or len(counts) != 1:
        raise ValueError("Not a single FortiOS route detail")
    paths = list(PATH.finditer(text))
    if not paths or len(paths) != int(counts[0]):
        raise ValueError("Incomplete FortiOS paths")
    prefix = str(ip_network(headers[0][2]))
    routes = [
        _path(
            prefix,
            path[1].strip(),
            text[path.end() : paths[i + 1].start() if i + 1 < len(paths) else None],
        )
        for i, path in enumerate(paths)
    ]
    return BGPRouteTable(
        vrf=headers[0][1] or "default", count=len(routes), routes=routes, winning_weight="high"
    )


class BGPRoutePluginFortinet(StructuredBGPPlugin):
    """Parse only the structured FortiOS route directive."""

    _hyperglass_builtin: bool = PrivateAttr(True)
    join_responses: t.ClassVar[bool] = True
    platforms: t.Sequence[str] = ("fortinet",)
    directives: t.Sequence[str] = ("__hyperglass_fortinet_bgp_route_table__",)

    @classmethod
    def parse_response(cls, response: str, **_: t.Any) -> t.Optional[BGPRouteTable]:
        """Parse the FortiOS route detail."""
        # No result lets the query report an empty response instead of the device text.
        if response.strip() == NOT_FOUND:
            return None
        return parse_fortinet(response)
