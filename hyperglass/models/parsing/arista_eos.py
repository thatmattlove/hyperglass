"""Data Models for Parsing Arista JSON Response."""

# Standard Library
import typing as t
from datetime import UTC, datetime

# Third Party
from pydantic import Field, ConfigDict, field_validator

# Project
from hyperglass.log import log
from hyperglass.util import parse_asn, parse_as_path, parse_communities, as_path_ends_in_set
from hyperglass.constants import RPKIState
from hyperglass.models.data import BGPRouteTable

# Local
from ..main import HyperglassModel

RPKI_STATE_MAP = {
    "invalid": RPKIState.INVALID,
    "valid": RPKIState.VALID,
    "notFound": RPKIState.UNKNOWN,
    "notValidated": RPKIState.UNVERIFIED,
}

WINNING_WEIGHT = "high"


def _alias_generator(field: str) -> str:
    caps = "".join(x for x in field.title() if x.isalnum())
    return caps[0].lower() + caps[1:]


class _AristaBase(HyperglassModel):
    """Base Model for Arista validation."""

    model_config = ConfigDict(extra="ignore", alias_generator=_alias_generator)


class AristaAsPathEntry(_AristaBase):
    """Validation model for Arista asPathEntry."""

    as_path_type: str = "External"
    as_path: t.Optional[str] = ""


class AristaPeerEntry(_AristaBase):
    """Validation model for Arista peerEntry."""

    peer_router_id: str
    peer_addr: str


class AristaRouteType(_AristaBase):
    """Validation model for Arista routeType."""

    origin: str
    suppressed: bool
    valid: bool
    active: bool
    origin_validity: t.Optional[str] = "notVerified"


class AristaRouteDetail(_AristaBase):
    """Validation for Arista routeDetail."""

    origin: str
    label_stack: t.List = []
    ext_community_list: t.List[str] = []
    ext_community_list_raw: t.List[t.Union[str, int]] = []
    community_list: t.List[str] = []
    large_community_list: t.List[str] = []


class AristaRoutePath(_AristaBase):
    """Validation model for Arista bgpRoutePaths."""

    as_path_entry: AristaAsPathEntry
    med: int = 0
    # Locally originated routes have no local preference; 100 is the BGP default.
    local_preference: int = 100
    weight: int
    peer_entry: AristaPeerEntry
    reason_not_bestpath: str
    timestamp: int = Field(default_factory=lambda: int(datetime.now(UTC).timestamp()))
    next_hop: str
    route_type: AristaRouteType
    route_detail: t.Optional[AristaRouteDetail] = None


class AristaRouteEntry(_AristaBase):
    """Validation model for Arista bgpRouteEntries."""

    total_paths: int = 0
    bgp_advertised_peer_groups: t.Dict = {}
    mask_length: int
    bgp_route_paths: t.List[AristaRoutePath] = []


class AristaBGPTable(_AristaBase):
    """Validation model for Arista bgpRouteEntries data."""

    router_id: str
    vrf: str
    bgp_route_entries: t.Dict[str, AristaRouteEntry]
    # The raw value is a string, in asplain or asdot notation.
    asn: int

    @field_validator("asn", mode="before")
    def validate_asn(cls, value):
        """Convert asplain or asdot local ASN to an integer."""
        asn = parse_asn(value)
        if asn is None:
            raise ValueError(f"Invalid ASN: {value}")
        return asn

    @staticmethod
    def _get_route_age(timestamp: int) -> int:
        now = datetime.now(UTC)
        now_timestamp = int(now.timestamp())
        return now_timestamp - timestamp

    @staticmethod
    def _get_as_path(as_path: str) -> t.List[int]:
        return parse_as_path(as_path)

    def bgp_table(self: "AristaBGPTable") -> "BGPRouteTable":
        """Convert the Arista-formatted fields to standard parsed data model."""
        routes = []
        count = 0
        for prefix, entries in self.bgp_route_entries.items():
            count += entries.total_paths

            for route in entries.bgp_route_paths:
                as_path = self._get_as_path(route.as_path_entry.as_path)
                rpki_state = RPKI_STATE_MAP.get(
                    route.route_type.origin_validity, RPKIState.UNVERIFIED
                )

                # BGP AS Path and BGP Community queries do not include the routeDetail
                # block. Therefore, we must verify it exists before including its data.
                communities = []
                ext_communities = []
                if route.route_detail is not None:
                    ext_communities = parse_communities(route.route_detail.ext_community_list)
                    communities = parse_communities(
                        [
                            *route.route_detail.community_list,
                            *route.route_detail.large_community_list,
                        ]
                    )

                routes.append(
                    {
                        "prefix": prefix,
                        "active": route.route_type.active,
                        "age": self._get_route_age(route.timestamp),
                        "weight": route.weight,
                        "med": route.med,
                        "local_preference": route.local_preference,
                        "as_path": as_path,
                        "as_set_origin": as_path_ends_in_set(route.as_path_entry.as_path),
                        "communities": communities,
                        "ext_communities": ext_communities,
                        "next_hop": route.next_hop,
                        # Origin for an empty (iBGP or local) AS path; BGPRoute uses
                        # the last ASN in the path otherwise.
                        "source_as": self.asn,
                        "source_rid": route.peer_entry.peer_router_id,
                        "peer_rid": route.peer_entry.peer_router_id,
                        "rpki_state": rpki_state,
                    }
                )

        serialized = BGPRouteTable(
            vrf=self.vrf,
            count=count,
            routes=routes,
            winning_weight=WINNING_WEIGHT,
        )

        log.bind(platform="arista_eos", response=repr(serialized)).debug("Serialized response")
        return serialized
