"""Data Models for Parsing Juniper XML Response."""

# Standard Library
import typing as t

# Third Party
from pydantic import ConfigDict, field_validator, model_validator

# Project
from hyperglass.log import log
from hyperglass.util import (
    parse_asn,
    parse_as_path,
    deep_convert_keys,
    parse_communities,
    split_communities,
    as_path_ends_in_set,
)
from hyperglass.constants import RPKIState
from hyperglass.models.data.bgp_route import BGPRouteTable

# Local
from ..main import HyperglassModel

RPKI_STATE_MAP = {
    "invalid": RPKIState.INVALID,
    "valid": RPKIState.VALID,
    "unknown": RPKIState.UNKNOWN,
    "unverified": RPKIState.UNVERIFIED,
}


def _merge_blocks(value: t.Any) -> t.Dict[str, t.Any]:
    """Merge an element that Junos may repeat into one dict.

    Junos emits a second `<bgp-path-attributes>` block for attributes such as
    Only-to-Customer (RFC 9234, `<attr-otc>`), so xmltodict yields a list.
    Each block carries different child elements, so merge them in order.
    """
    if isinstance(value, t.Dict):
        return value
    merged: t.Dict[str, t.Any] = {}
    if isinstance(value, t.List):
        for block in value:
            if isinstance(block, t.Dict):
                merged.update(block)
    return merged


class JuniperBase(HyperglassModel, extra="ignore"):
    """Base Juniper model."""

    def __init__(self, **kwargs: t.Any) -> None:
        """Convert all `-` keys to `_`.

        Default camelCase alias generator will still be used.
        """
        rebuilt = deep_convert_keys(kwargs, lambda k: k.replace("-", "_"))
        super().__init__(**rebuilt)


class JuniperRouteTableEntry(JuniperBase):
    """Parse Juniper rt-entry data."""

    model_config = ConfigDict(validate_assignment=False)

    active_tag: bool
    preference: int
    age: int
    local_preference: int
    metric: int = 0
    as_path: t.List[int] = []
    as_set_origin: bool = False
    validation_state: int = 3
    next_hop: str
    peer_rid: str
    peer_as: t.Optional[int] = None
    source_as: int
    source_rid: str
    communities: t.List[str] = None

    @model_validator(mode="before")
    def validate_optional_flags(cls, values: t.Dict[str, t.Any]):
        """Flatten & rename keys prior to validation."""
        next_hops = []
        nh = None

        # Handle Juniper's 'Router' Next Hop Type
        if "nh" in values:
            nh = values.pop("nh")

        # Handle Juniper's 'Indirect' Next Hop Type
        if "protocol_nh" in values:
            nh = values.pop("protocol_nh")

        # Force the next hops to be a list
        if isinstance(nh, t.Dict):
            nh = [nh]

        if nh is not None:
            next_hops.extend(nh)

        # Extract the 'to:' value from the next-hop
        selected_next_hop = ""
        for hop in next_hops:
            if "selected_next_hop" in hop:
                selected_next_hop = hop.get("to", "")
                break
            if hop.get("to") is not None:
                selected_next_hop = hop["to"]
                break

        values["next_hop"] = selected_next_hop

        _path_attr = _merge_blocks(values.get("bgp_path_attributes"))
        _path_attr_agg = _path_attr.get("attr_aggregator", {}).get("attr_value", {})
        values["as_path"] = _path_attr.get("attr_as_path_effective", {}).get("attr_value", "")
        values["as_set_origin"] = as_path_ends_in_set(values["as_path"])
        # Aggregator AS: used as the origin only when the AS path is empty.
        values["source_as"] = _path_attr_agg.get("aggr_as_number", 0)
        values["source_rid"] = _path_attr_agg.get("aggr_router_id", "")
        values["peer_rid"] = values.get("peer_id", "")

        return values

    @field_validator("validation_state", mode="before")
    def validate_rpki_state(cls, value):
        """Convert string RPKI state to standard integer mapping."""
        return RPKI_STATE_MAP.get(value, RPKIState.UNVERIFIED)

    @field_validator("active_tag", mode="before")
    def validate_active_tag(cls, value):
        """Convert active-tag from string/null to boolean."""
        if value == "*":
            value = True
        else:
            value = False
        return value

    @field_validator("age", mode="before")
    def validate_age(cls, value):
        """Get age as seconds."""
        if not isinstance(value, dict):
            try:
                value = int(value)
            except ValueError as err:
                raise ValueError(f"Age field is in an unexpected format. Got: {value}") from err
        else:
            value = value.get("@junos:seconds", 0)
        return int(value)

    @field_validator("as_path", mode="before")
    def validate_as_path(cls, value):
        """Remove origin flags from AS_PATH and convert asdot ASNs."""
        return parse_as_path(value)

    @field_validator("peer_as", mode="before")
    def validate_optional_peer_as(cls, value):
        """Keep an absent peer ASN unknown, without deriving it from the route path."""
        if value in (None, ""):
            return None
        return cls.validate_asn(value)

    @field_validator("source_as", mode="before")
    def validate_asn(cls, value):
        """Convert asplain or asdot ASNs to integers."""
        asn = parse_asn(value)
        if asn is None:
            raise ValueError(f"Invalid ASN: {value}")
        return asn

    @field_validator("communities", mode="before")
    def validate_communities(cls, value):
        """Flatten the community list; `parse_communities` drops Junos' `large:` prefix.

        Junos lists extended communities (`target:65000:1`) in the same list;
        `bgp_table` moves them to `ext_communities`.
        """
        flat = []
        blocks = value if isinstance(value, t.List) else [value]
        for block in blocks:
            if not isinstance(block, t.Dict):
                continue
            community = block.get("community", [])
            if isinstance(community, str):
                community = [community]
            flat.extend(community)
        return parse_communities(flat)


class JuniperRouteTable(JuniperBase):
    """Validation model for Juniper rt data."""

    rt_destination: str
    rt_prefix_length: int
    rt_entry_count: int
    rt_announced_count: int
    rt_entry: t.List[JuniperRouteTableEntry]

    @field_validator("rt_entry_count", mode="before")
    def validate_entry_count(cls, value):
        """Flatten & convert entry-count to integer."""
        return int(value.get("#text"))


class JuniperBGPTable(JuniperBase):
    """Validation model for route-table data."""

    table_name: str
    destination_count: int
    total_route_count: int
    active_route_count: int
    hidden_route_count: int
    rt: t.List[JuniperRouteTable]

    def bgp_table(self: "JuniperBGPTable") -> "BGPRouteTable":
        """Convert the Juniper-specific fields to standard parsed data model."""
        vrf_parts = self.table_name.split(".")
        if len(vrf_parts) == 2:
            vrf = "default"
        else:
            vrf = vrf_parts[0]

        routes = []
        count = 0
        for table in self.rt:
            count += table.rt_entry_count
            prefix = "/".join(str(i) for i in (table.rt_destination, table.rt_prefix_length))
            for route in table.rt_entry:
                communities, ext_communities = split_communities(route.communities)
                routes.append(
                    {
                        "prefix": prefix,
                        "active": route.active_tag,
                        "age": route.age,
                        "weight": route.preference,
                        "med": route.metric,
                        "local_preference": route.local_preference,
                        "as_path": route.as_path,
                        "as_set_origin": route.as_set_origin,
                        "communities": communities,
                        "ext_communities": ext_communities,
                        "next_hop": route.next_hop,
                        "source_as": route.source_as,
                        "source_rid": route.source_rid,
                        "peer_rid": route.peer_rid,
                        "rpki_state": route.validation_state,
                    }
                )

        serialized = BGPRouteTable(vrf=vrf, count=count, routes=routes, winning_weight="low")
        log.bind(platform="juniper", response=repr(serialized)).debug("Serialized response")
        return serialized
