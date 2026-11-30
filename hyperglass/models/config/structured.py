"""Structured data configuration variables."""

# Standard Library
import typing as t

# Third Party
from pydantic import (
    Field,
    PositiveInt,
    PositiveFloat,
    ValidationInfo,
    field_validator,
    model_validator,
)

# Local
from ..main import HyperglassModel

StructuredCommunityMode = t.Literal["permit", "deny", "name"]
StructuredRPKIMode = t.Literal["router", "external"]
StructuredRPKIBackend = t.Literal["cloudflare", "routinator"]
StructuredIpEnrichmentMode = t.Literal["inline", "async"]


class StructuredCommunities(HyperglassModel):
    """Control structured data response for BGP communities."""

    mode: StructuredCommunityMode = "deny"
    items: t.List[str] = []
    names: t.Dict[str, str] = {}

    @field_validator("names")
    def validate_names(cls, value: t.Dict[str, str], info: ValidationInfo) -> t.Dict[str, str]:
        """Require at least one community mapping when mode is 'name'."""
        if info.data and info.data.get("mode") == "name" and not value:
            raise ValueError(
                "When using mode 'name', at least one community mapping must be provided in 'names'"
            )
        return value


class StructuredRpki(HyperglassModel):
    """Control structured data response for RPKI state."""

    mode: StructuredRPKIMode = "router"
    backend: StructuredRPKIBackend = "cloudflare"
    rpki_server_url: str = ""

    @model_validator(mode="after")
    def validate_routinator_url(self) -> "StructuredRpki":
        """Require a server URL when the routinator backend is selected."""
        if self.backend == "routinator" and not self.rpki_server_url:
            raise ValueError(
                "structured.rpki.rpki_server_url is required when backend is 'routinator'"
            )
        return self


class StructuredReverseDns(HyperglassModel):
    """Bound the PTR lookups that fill in missing traceroute hop names."""

    workers: PositiveInt = 4
    """PTR lookups in flight at once, per worker process."""

    max_addresses: PositiveInt = 32
    """Most distinct hop addresses looked up for one traceroute."""

    lookup_timeout: PositiveFloat = 1.0
    """Seconds allowed for one PTR lookup."""

    query_timeout: PositiveFloat = 2.0
    """Seconds allowed for all PTR lookups of one traceroute."""


class StructuredIpEnrichment(HyperglassModel):
    """Control IP enrichment for structured data responses using real-time BGP.tools lookups."""

    mode: StructuredIpEnrichmentMode = "inline"
    """Run enrichment before the response or asynchronously after it is returned."""

    enrich_traceroute: bool = False
    """Enable ASN/org/IP enrichment for traceroute hops using real-time BGP.tools data."""

    enrich_bgproute: bool = False
    """Enable ASN/org enrichment for BGP routes. Enrichment is inline by default and can be
    deferred with ``mode: async``. When false, enrichment is lazy-loaded when viewing the AS Path."""

    whois_host: str = Field("bgp.tools", min_length=1)
    """WHOIS server for ASN, prefix and organisation lookups, including `/api/aspath/enrich`."""

    whois_port: int = Field(43, ge=1, le=65535)
    """TCP port of the WHOIS server."""

    whois_timeout: PositiveFloat = 10.0
    """Seconds allowed for a single-address WHOIS lookup."""

    whois_bulk_timeout: PositiveFloat = 15.0
    """Seconds allowed for a bulk WHOIS lookup."""

    reverse_dns: StructuredReverseDns = StructuredReverseDns()


class Structured(HyperglassModel):
    """Control structured data responses."""

    communities: StructuredCommunities = StructuredCommunities()
    rpki: StructuredRpki = StructuredRpki()
    ip_enrichment: StructuredIpEnrichment = StructuredIpEnrichment()

    # Global opt-outs. Unset (None) or true leaves each device's own
    # `structured_output` setting in charge; false returns text on every device.
    enable_for_traceroute: t.Optional[bool] = None
    enable_for_bgp_route: t.Optional[bool] = None

    def enabled_for(self, kind: str) -> bool:
        """Return whether the global settings allow structured output for a query kind.

        This is the only place the `enable_for_*` flags are read. Whether a query on a
        device returns structured output is `Query.device.structured_output`, which
        combines this with the device's own setting; plugins trust that.
        """
        flag = {
            "traceroute": self.enable_for_traceroute,
            "bgp_route": self.enable_for_bgp_route,
            "bgp_routestr": self.enable_for_bgp_route,
        }.get(kind)
        return flag is not False

    def defers_enrichment(self) -> bool:
        """Return whether any query can finish its enrichment after the response.

        Only then can a response be `pending`, and only then does the UI poll
        `GET /api/query/{query_id}/enrichment`. Matches `is_async_enrichment_enabled`.
        """
        config = self.ip_enrichment
        return (config.enrich_traceroute and self.enabled_for("traceroute")) or (
            config.mode == "async" and config.enrich_bgproute and self.enabled_for("bgp_route")
        )

    def is_async_enrichment_enabled(self, output: t.Any) -> bool:
        """Return whether an output should be enriched after the initial response."""
        config = self.ip_enrichment
        # Project
        from hyperglass.models.data.bgp_route import BGPRouteTable
        from hyperglass.models.data.traceroute import TracerouteResult

        is_bgp_output = isinstance(output, BGPRouteTable) or (
            isinstance(output, dict) and isinstance(output.get("routes"), list)
        )
        is_traceroute_output = isinstance(output, TracerouteResult) or (
            isinstance(output, dict) and isinstance(output.get("hops"), list)
        )
        hops = output.get("hops", []) if isinstance(output, dict) else getattr(output, "hops", [])
        missing_hostname = any(
            (
                (hop.get("ip_address") and not hop.get("hostname"))
                if isinstance(hop, dict)
                else (hop.ip_address and not hop.hostname)
            )
            for hop in hops
        )

        return (
            config.mode == "async"
            and is_bgp_output
            and config.enrich_bgproute
            and self.enabled_for("bgp_route")
        ) or (
            is_traceroute_output
            and config.enrich_traceroute
            and self.enabled_for("traceroute")
            and (config.mode == "async" or missing_hostname)
        )
