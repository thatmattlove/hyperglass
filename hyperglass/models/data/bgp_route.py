"""Device-Agnostic Parsed Response Data Model."""

# Standard Library
import re
import typing as t
from ipaddress import ip_network
from contextlib import contextmanager
from contextvars import ContextVar

# Third Party
from pydantic import ValidationInfo, field_validator, model_validator

# Project
from hyperglass.state import use_state
from hyperglass.constants import RPKIState
from hyperglass.external.rpki import rpki_state, rpki_states
from hyperglass.external.ip_enrichment import TargetDetail

# Local
from ..main import HyperglassModel

WinningWeight = t.Literal["low", "high"]

# While set, BGPRoute leaves external RPKI validation to the enclosing table,
# which validates all of its routes in one batch.
_DEFER_RPKI: ContextVar[bool] = ContextVar("defer_rpki", default=False)


@contextmanager
def defer_rpki() -> t.Iterator[None]:
    """Defer external RPKI validation of routes built here to their BGPRouteTable."""
    token = _DEFER_RPKI.set(True)
    try:
        yield
    finally:
        _DEFER_RPKI.reset(token)


# RFC 6811 section 2: a route whose AS path ends in an AS_SET has the origin NONE,
# which matches no VRP. Such a route is looked up with AS 0, which no route can
# originate (RFC 7607), and `_origin_state` turns a match into Invalid.
NONE_ORIGIN = 0


def _rpki_target(
    prefix: str, as_path: t.List[int], value: int, as_set_origin: bool = False
) -> t.Union[t.Tuple[str, int], int]:
    """Return the (prefix, origin ASN) pair to validate externally, or the final state."""
    if len(as_path) == 0:
        # Internal route, i.e. AS_PATH length 0: not validated.
        return RPKIState.UNVERIFIED
    try:
        net = ip_network(prefix)
    except ValueError:
        return RPKIState.UNVERIFIED
    # Only do external RPKI lookups for global prefixes.
    if not net.is_global:
        return value
    if as_set_origin:
        return (prefix, NONE_ORIGIN)
    # Last ASN in path is the origin.
    return (prefix, as_path[-1])


def _origin_state(state: int, as_set_origin: bool) -> int:
    """Return the RPKI state of a route from the state of its looked-up pair.

    A route with the origin NONE is Invalid when any VRP covers its prefix and
    NotFound otherwise (RFC 6811 section 2). The lookup with AS 0 is Valid only
    for an AS 0 VRP, which covers the prefix but is no match for NONE.
    """
    if as_set_origin and state == RPKIState.VALID:
        return RPKIState.INVALID
    return state


class BGPRoute(HyperglassModel):
    """Post-parsed BGP route."""

    prefix: str
    active: bool
    age: int
    weight: int
    med: int
    local_preference: int
    as_path: t.List[int]
    # The AS path ends in an AS_SET, so the route has no single origin AS.
    as_set_origin: bool = False
    # Standard and large communities. `structured.communities` filters these.
    communities: t.List[str]
    # Extended communities (RFC 4360), such as route targets, as the device prints them.
    ext_communities: t.List[str] = []
    next_hop: str
    source_as: int = 0
    source_rid: str
    peer_rid: str
    rpki_state: int
    filtered: bool = False

    # IP enrichment data (optional)
    next_hop_asn: t.Optional[str] = None
    next_hop_org: t.Optional[str] = None
    next_hop_country: t.Optional[str] = None

    @field_validator("communities")
    def validate_communities(cls, value):
        """Filter returned communities against configured policy.

        A repeated community is listed once, in first-seen order: the attribute
        is a set (RFC 1997, RFC 4360, RFC 8092), and parsers that join several
        community lists or lines can repeat a value.

        Actions:
            permit: only permit matches
            deny: only deny matches
            name: append configured names without dropping unmatched communities
        """

        value = list(dict.fromkeys(value))
        (structured := use_state("params").structured)

        def _permit(comm):
            """Only allow matching patterns."""
            valid = False
            for pattern in structured.communities.items:
                if re.match(pattern, comm):
                    valid = True
                    break
            return valid

        def _deny(comm):
            """Allow any except matching patterns."""
            valid = True
            for pattern in structured.communities.items:
                if re.match(pattern, comm):
                    valid = False
                    break
            return valid

        if structured.communities.mode == "name":
            names = structured.communities.names
            return [f"{comm},{names[comm]}" if comm in names else comm for comm in value]

        func_map = {"permit": _permit, "deny": _deny}
        func = func_map[structured.communities.mode]

        return [c for c in value if func(c)]

    @field_validator("ext_communities")
    def validate_ext_communities(cls, value: t.List[str]) -> t.List[str]:
        """List each extended community once, in first-seen order."""
        return list(dict.fromkeys(value))

    @field_validator("source_as", mode="before")
    def validate_source_as(cls, value: t.Optional[int], info: ValidationInfo) -> int:
        """Use the origin AS: the last ASN in the AS path.

        This is the same origin that RPKI validation checks (`_rpki_target`), so
        "Origin" means the same thing on every platform. A route with an empty AS
        path was originated inside this network: keep a local ASN the parser
        supplied (for example, the router's own AS), otherwise use `primary_asn`.
        A parser passes `None` when the device output holds no AS path at all;
        the origin is then unknown and is reported as 0. A path that ends in an
        AS_SET has no single origin AS (RFC 6811 section 2), so its origin is
        unknown too.
        """
        if info.data.get("as_set_origin"):
            return 0
        as_path = info.data.get("as_path") or []
        if as_path:
            return as_path[-1]
        if value is None:
            return 0
        if value:
            return value
        return int(use_state("params").primary_asn)

    @field_validator("rpki_state")
    def validate_rpki_state(cls, value, info: ValidationInfo):
        """If external RPKI validation is enabled, get validation state."""

        (structured := use_state("params").structured)

        if structured.rpki.mode == "router":
            # If router validation is enabled, return the value as-is.
            return value

        if structured.rpki.mode == "external":
            if _DEFER_RPKI.get():
                # The enclosing BGPRouteTable validates in one batch.
                return value
            # If external validation is enabled, validate the prefix & asn
            # with the configured RPKI backend.
            as_set_origin = info.data.get("as_set_origin", False)
            target = _rpki_target(
                info.data.get("prefix", ""), info.data.get("as_path", []), value, as_set_origin
            )
            # An after-validator's return value is not coerced again, so return
            # a plain int rather than an RPKIState member.
            if isinstance(target, int):
                return int(target)
            state = rpki_state(
                prefix=target[0],
                asn=target[1],
                backend=structured.rpki.backend,
                rpki_server_url=structured.rpki.rpki_server_url,
            )
            return int(_origin_state(state, as_set_origin))

        return value

    @property
    def as_path_summary(self) -> str:
        """Summary of AS path."""
        if not self.as_path:
            return "Unknown"
        return " -> ".join([f"AS{asn}" for asn in self.as_path])


class BGPRouteTable(HyperglassModel):
    """Post-parsed BGP route table."""

    vrf: str
    count: int = 0
    routes: t.List[BGPRoute]
    winning_weight: WinningWeight
    asn_organizations: t.Dict[str, t.Dict[str, str]] = {}  # ASN -> {name, country}

    @model_validator(mode="wrap")
    @classmethod
    def validate_rpki_batch(cls, data: t.Any, handler: t.Callable[[t.Any], t.Any]) -> t.Any:
        """Validate external RPKI state for all routes in one batch.

        One table triggers one batch: (prefix, origin ASN) pairs are
        deduplicated and uncached pairs are looked up concurrently.
        """
        if isinstance(data, BGPRouteTable):
            # Assignment re-validation; routes are already resolved.
            return handler(data)

        with defer_rpki():
            table = handler(data)
            structured = use_state("params").structured
            if structured.rpki.mode == "external":
                targets = [
                    _rpki_target(r.prefix, r.as_path, r.rpki_state, r.as_set_origin)
                    for r in table.routes
                ]
                states = rpki_states(
                    (target for target in targets if not isinstance(target, int)),
                    backend=structured.rpki.backend,
                    rpki_server_url=structured.rpki.rpki_server_url,
                )
                for route, target in zip(table.routes, targets):
                    if isinstance(target, int):
                        route.rpki_state = target
                    else:
                        state = states[(str(target[0]), str(target[1]))]
                        route.rpki_state = _origin_state(state, route.as_set_origin)
        return table

    def __init__(self, **kwargs):
        """Sort routes by prefix after validation."""
        super().__init__(**kwargs)
        self.routes = sorted(self.routes, key=lambda r: r.prefix)

    def __add__(self: "BGPRouteTable", other: "BGPRouteTable") -> "BGPRouteTable":
        """Merge another BGP table instance with this instance."""
        if isinstance(other, BGPRouteTable):
            self.routes = sorted([*self.routes, *other.routes], key=lambda r: r.prefix)
            self.count = len(self.routes)
        return self

    async def enrich_with_ip_enrichment(self):
        """Enrich BGP routes with next-hop information from IP enrichment."""
        # Project
        from hyperglass.external.ip_enrichment import network_info

        # Extract unique next-hop IPs that need enrichment
        next_hops_to_lookup = set()
        for route in self.routes:
            if route.next_hop and not route.next_hop_asn:  # Only lookup if not already enriched
                next_hops_to_lookup.add(route.next_hop)

        if not next_hops_to_lookup:
            return

        # Bulk lookup next-hop information
        network_data = await network_info(*list(next_hops_to_lookup))

        # Enrich routes with the retrieved data
        for route in self.routes:
            if route.next_hop in network_data:
                data: TargetDetail = network_data[route.next_hop]
                # Handle ASN formatting
                asn_raw = data.get("asn")
                if asn_raw and asn_raw != "None":
                    route.next_hop_asn = f"AS{asn_raw}"
                else:
                    route.next_hop_asn = None

                route.next_hop_org = data.get("org") if data.get("org") != "None" else None
                route.next_hop_country = (
                    data.get("country") if data.get("country") != "None" else None
                )

    async def enrich_as_path_organizations(self):
        """Enrich AS path ASNs with organization names using bulk lookup."""
        # Project
        from hyperglass.log import log
        from hyperglass.external.ip_enrichment import lookup_asns_bulk

        _log = log.bind(source="bgp_asn_enrichment")

        # Collect all unique ASNs from AS paths
        all_asns = set()
        for route in self.routes:
            all_asns.update(route.as_path)

        if not all_asns:
            _log.debug("No AS paths found to enrich")
            return

        # Convert to strings and bulk lookup
        asn_strings = [str(asn) for asn in all_asns]

        try:
            asn_data = await lookup_asns_bulk(asn_strings)
            # Store the ASN organization mapping for use by frontend
            self.asn_organizations = asn_data
        except Exception as e:
            _log.error(f"Failed to lookup ASN organizations: {e}")
            self.asn_organizations = {}
