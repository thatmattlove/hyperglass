"""Read AOS-CX labelled BGP prefix detail, including wrapped communities."""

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

# A field starts at a line boundary or in the second aligned column. Requiring
# whitespace before ':' prevents IPv6 and community values from becoming labels.
FIELD = re.compile(r"(?:^|[ \t]{2,})([A-Za-z][A-Za-z. -]*?)[ \t]+:[ \t]*", re.MULTILINE)
NETWORK = re.compile(r"^\s*Network\s+:\s*", re.MULTILINE)


def _path(block: str) -> dict:
    matches = list(FIELD.finditer(block))
    fields = {
        match[1].strip(): " ".join(
            block[match.end() : matches[i + 1].start() if i + 1 < len(matches) else None].split()
        )
        for i, match in enumerate(matches)
    }
    # A complete detail contains these labels even when their values are empty.
    required = {
        "Network",
        "Nexthop",
        "Peer",
        "Metric",
        "Local Pref",
        "Weight",
        "Best",
        "Valid",
        "AS-Path",
        "Communities",
        "Extd. Communities",
    }
    if not required.issubset(fields) or fields["Best"] not in ("Yes", "No"):
        raise ValueError("Incomplete AOS-CX path")
    as_path = parse_as_path(fields["AS-Path"], strict=True)
    communities = parse_communities(fields["Communities"])
    return {
        "prefix": str(ip_network(fields["Network"])),
        "next_hop": str(ip_address(fields["Nexthop"])),
        "peer_rid": str(ip_address(fields["Peer"])),
        # The peer's router ID is not present; Originator ID has different semantics.
        "source_rid": "",
        "as_path": as_path,
        "as_set_origin": as_path_ends_in_set(fields["AS-Path"]),
        "communities": communities,
        "ext_communities": parse_communities(fields["Extd. Communities"]),
        "med": int(fields["Metric"]),
        "local_preference": int(fields["Local Pref"]),
        "weight": int(fields["Weight"]),
        "active": fields["Best"] == "Yes",
        "age": -1,
        "rpki_state": RPKIState.UNVERIFIED,
    }


def parse_aoscx(text: str, vrf: str = "default") -> BGPRouteTable:
    """Reject the entire response if any detail block is incomplete or unfamiliar."""
    starts = list(NETWORK.finditer(text))
    if not starts:
        raise ValueError("Not AOS-CX prefix detail")
    routes = [
        _path(text[start.start() : starts[i + 1].start() if i + 1 < len(starts) else None])
        for i, start in enumerate(starts)
    ]
    return BGPRouteTable(vrf=vrf, count=len(routes), routes=routes, winning_weight="high")


class BGPRoutePluginAOSCX(StructuredBGPPlugin):
    """Select the structured AOS-CX prefix directive only."""

    _hyperglass_builtin: bool = PrivateAttr(True)
    join_responses: t.ClassVar[bool] = True
    platforms: t.Sequence[str] = ("aruba_aoscx",)
    directives: t.Sequence[str] = ("__hyperglass_aruba_aoscx_bgp_route_table__",)

    @classmethod
    def parse_response(cls, response: str, *, vrf: str, **_: t.Any) -> BGPRouteTable:
        """Parse the AOS-CX prefix detail."""
        return parse_aoscx(response, vrf)
