"""Parser for MikroTik RouterOS (ROS v6/v7) – structured in Huawei style."""

# Standard Library
import re
import typing as t

# Third Party
from pydantic import ConfigDict

# Project
from hyperglass.log import log
from hyperglass.util import parse_as_path, parse_communities, as_path_ends_in_set
from hyperglass.settings import Settings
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


def remove_prefix(text: str, prefix: str) -> str:
    """Remove a matching prefix."""
    if text.startswith(prefix):
        return text[len(prefix) :]
    return text


# Regex to find key=value pairs. The key can contain dots and hyphens.
# The value can be quoted or a single word.
TOKEN_RE = re.compile(r'([a-zA-Z0-9_.-]+)=(".*?"|\S+)')

# Regex to find flags at the beginning of a line (e.g., "Ab   dst-address=...").
# RouterOS 6 prints the route index first (e.g., "0 ADb  dst-address=...").
# Include filtered/disabled/unreachable flags so those routes split into their own entries.
FLAGS_RE = re.compile(r"^\s*(?:\d+\s+)?([DXUuIAFfcmsroivmyH\+b]+)\s+")


class MikrotikBase(HyperglassModel, extra="ignore"):
    """Base model for MikroTik parsing models (ignores unknown fields)."""


class MikrotikPaths(MikrotikBase):
    """Count paths by selection state."""

    available: int = 0
    best: int = 0
    select: int = 0
    best_external: int = 0
    add_path: int = 0


class MikrotikRouteEntry(MikrotikBase):
    """MikroTik Route Entry."""

    model_config = ConfigDict(validate_assignment=False)

    prefix: str
    gateway: str = ""
    distance: int = 0
    scope: int = 0
    target_scope: int = 0
    as_path: t.List[int] = []
    # The AS path ends in an AS_SET.
    as_set_origin: bool = False
    communities: t.List[str] = []
    large_communities: t.List[str] = []
    ext_communities: t.List[str] = []
    local_preference: int = 100
    metric: int = 0  # MED
    origin: str = ""
    belongs_to: str = ""  # BGP session identifier
    is_active: bool = False
    is_filtered: bool = False
    rpki_state: int = RPKIState.UNVERIFIED

    @property
    def next_hop(self) -> str:
        """Return the route gateway."""
        return self.gateway

    @property
    def age(self) -> int:
        """Mark unavailable route age."""
        # MikroTik output does not provide route age, returning -1 to indicate unavailable.
        return -1

    @property
    def weight(self) -> int:
        """Return the route distance."""
        return self.distance

    @property
    def med(self) -> int:
        """Return the route metric."""
        return self.metric

    @property
    def active(self) -> bool:
        """Return the route selection state."""
        return self.is_active

    @property
    def all_communities(self) -> t.List[str]:
        """Combine standard and large communities; extended ones stay in `ext_communities`."""
        return self.communities + self.large_communities

    @property
    def source_rid(self) -> str:
        """Extract the IP/IPv6 address from belongs-to field.

        Examples:
            belongs-to="bgp-IP-196.60.96.109" -> "196.60.96.109"
            belongs-to="bgp-IPv6-2001:43f8:6d0::11:141" -> "2001:43f8:6d0::11:141"
        """
        if not self.belongs_to:
            return ""

        # Remove bgp-IP- or bgp-IPv6- prefix
        if self.belongs_to.startswith("bgp-IP-"):
            return self.belongs_to[7:]  # len("bgp-IP-") = 7
        if self.belongs_to.startswith("bgp-IPv6-"):
            return self.belongs_to[9:]  # len("bgp-IPv6-") = 9

        return ""

    @property
    def peer_rid(self) -> str:
        """Return the peer gateway."""
        return self.gateway


def _extract_paths(lines: t.List[str]) -> MikrotikPaths:
    """Count available/best paths.

    Prefers the RouterOS v7 ``contribution=active`` marker (which sits on the same
    line as ``dst-address``) and falls back to the legacy ``A`` flag for ROS v6.
    """
    available = 0
    best = 0
    for raw in lines:
        if ("dst-address=" in raw) or (" dst=" in f" {raw} "):
            available += 1
            if "contribution=active" in raw:
                best += 1
            elif "contribution=" not in raw:
                m = FLAGS_RE.match(raw)
                if m and "A" in set(m.group(1)):
                    best += 1
    return MikrotikPaths(available=available, best=best, select=best)


def _process_kv(route: dict, key: str, val: str):  # noqa: C901 - vendor field dispatch
    """Process a key-value pair and update the route dictionary."""
    # Normalize quoted values
    if val.startswith('"') and val.endswith('"'):
        val = val[1:-1]

    if key in ("dst-address", "dst"):
        route["prefix"] = val
    elif key in ("gateway", "nexthop"):
        # Extract only the IP from gateway (e.g., 168.254.0.2%vlan-2000)
        route["gateway"] = val.split("%")[0]
    elif key == "distance":
        route["distance"] = int(val) if val.isdigit() else route.get("distance", 0)
    elif key == "scope":
        route["scope"] = int(val) if val.isdigit() else route.get("scope", 0)
    elif key in ("target-scope", "target_scope"):
        route["target_scope"] = int(val) if val.isdigit() else route.get("target_scope", 0)

    # v7 keys (with dot)
    elif key in (".as-path", "as-path", "bgp-as-path"):
        if val and val.lower() != "none":
            route["as_path"] = [n for n in parse_as_path(val) if n >= 1]
            route["as_set_origin"] = as_path_ends_in_set(val)
    elif key in (".origin", "origin", "bgp-origin"):
        route["origin"] = val
    elif key in (".med", "med", "bgp-med"):
        route["metric"] = int(val) if val.isdigit() else 0
    elif key in (".local-pref", "local-pref", "bgp-local-pref"):
        route["local_preference"] = int(val) if val.isdigit() else 100
    elif key in (".communities", "communities", "bgp-communities"):
        if val and val.lower() != "none":
            route["communities"] = parse_communities(val)
    elif key in (".large-communities", "large-communities", "bgp-large-communities"):
        if val and val.lower() != "none":
            route["large_communities"] = parse_communities(val)
    elif key in (".ext-communities", "ext-communities", "bgp-ext-communities"):
        if val and val.lower() != "none":
            route["ext_communities"] = parse_communities(val)
    elif key == "rpki":
        clean_val = val.strip().strip('"').lower()
        route["rpki_state"] = RPKI_STATE_MAP.get(clean_val, RPKIState.UNVERIFIED)
    elif key == "belongs-to":
        route["belongs_to"] = val
    elif key == "contribution":
        # ROS v7 selection state: active | candidate | filtered. This is the
        # authoritative active/filtered signal (see _parse_route_block); the
        # legacy flag column is only used as a fallback for ROS v6.
        route["contribution"] = val.strip().lower()


def _extract_route_entries(lines: t.List[str]) -> t.List[MikrotikRouteEntry]:
    """Extract route entries from a list of lines."""
    routes: t.List[MikrotikRouteEntry] = []
    current_route_lines = []

    for line in lines:
        stripped_line = line.strip()
        # A new route entry starts with flags or is a continuation line.
        # An empty line signifies the end of the previous block.
        if not stripped_line and current_route_lines:
            # Process the completed route block
            route_data = _parse_route_block(current_route_lines)
            if route_data:
                routes.append(route_data)
            current_route_lines = []
        elif stripped_line:
            # Check if this line is the start of a new entry
            if FLAGS_RE.match(stripped_line) and current_route_lines:
                route_data = _parse_route_block(current_route_lines)
                if route_data:
                    routes.append(route_data)
                current_route_lines = [stripped_line]
            else:
                current_route_lines.append(stripped_line)

    # Process any remaining lines
    if current_route_lines:
        route_data = _parse_route_block(current_route_lines)
        if route_data:
            routes.append(route_data)

    return routes


def _parse_route_block(block: t.List[str]) -> t.Optional[MikrotikRouteEntry]:
    """Parse a single route block and return a MikrotikRouteEntry."""
    if not block:
        return None

    full_block_text = " ".join(block)
    if "dst-address=" not in full_block_text and " dst=" not in f" {full_block_text} ":
        return None

    # RouterOS wraps long output at the terminal width, splitting unquoted
    # comma-separated lists (.communities / .large-communities) across physical
    # lines. Joining with a space above turns the wrap into ", " inside the list;
    # collapse it back so the whole list is captured as a single token. RouterOS
    # never emits ", " within a route value otherwise, so this is safe.
    full_block_text = re.sub(r",\s+", ",", full_block_text)

    rd = {
        "prefix": "",
        "gateway": "",
        "distance": 20,
        "scope": 30,
        "target_scope": 10,
        "as_path": [],
        "communities": [],
        "large_communities": [],
        "ext_communities": [],
        "local_preference": 100,
        "metric": 0,
        "origin": "",
        "belongs_to": "",
        "is_active": False,
        "is_filtered": False,
        "rpki_state": RPKIState.UNVERIFIED,
    }

    # Find all key=value tokens in the entire block
    for k, v in TOKEN_RE.findall(full_block_text):
        _process_kv(rd, k, v)

    # Determine active/filtered state. Prefer the ROS v7 "contribution" marker,
    # which always appears in the key=value data (robust to comment lines and to
    # the flag column being wrapped/stripped). Fall back to the legacy flag
    # column ("A" active; F/U/X filtered) for ROS v6, which has no contribution.
    contribution = rd.pop("contribution", "")
    m = FLAGS_RE.match(block[0])
    flags = m.group(1) if m else ""
    if contribution:
        rd["is_active"] = contribution == "active"
        rd["is_filtered"] = contribution == "filtered"
    elif flags:
        flag_set = set(flags)
        if "A" in flag_set:
            rd["is_active"] = True
            rd["is_filtered"] = False
        else:
            rd["is_filtered"] = bool(flag_set & {"F", "f", "U", "u", "X", "x"})

    if rd["prefix"]:
        try:
            if Settings.debug:
                log.bind(parser="MikrotikBGPTable").debug(
                    "Parsed MikroTik route entry: "
                    "prefix={prefix} flags={flags} active={active} filtered={filtered} "
                    "next_hop={next_hop} as_path={as_path} rpki_state={rpki_state}",
                    prefix=rd["prefix"],
                    flags=flags or None,
                    active=rd["is_active"],
                    filtered=rd["is_filtered"],
                    next_hop=rd["gateway"] or None,
                    as_path=rd["as_path"],
                    rpki_state=rd["rpki_state"],
                )
            return MikrotikRouteEntry(**rd)
        except Exception as e:
            log.warning(f"Failed to create MikroTik route entry ({rd.get('prefix', '?')}: {e}")
    return None


class MikrotikBGPRouteTable(BGPRouteTable):
    """Canonical MikroTik BGP Route Table."""

    # No custom __init__ needed; inherit from BGPRouteTable (which should be a Pydantic model)


class MikrotikBGPTable(MikrotikBase):
    """MikroTik BGP Table in canonical format."""

    local_router_id: str = ""
    local_as_number: int = 0
    paths: MikrotikPaths = MikrotikPaths()
    routes: t.List[MikrotikRouteEntry] = []

    @classmethod
    def parse_text(cls, text: str) -> "MikrotikBGPTable":
        """Parse a RouterOS BGP table."""
        _log = log.bind(parser="MikrotikBGPTable")
        inst = cls()

        lines = text.splitlines()
        if not lines:
            return inst

        # Filter out command echoes and header lines
        lines = [ln for ln in lines if not ln.strip().startswith((">", "Flags:", "[", "#"))]

        inst.paths = _extract_paths(lines)
        inst.routes = _extract_route_entries(lines)

        _log.debug(f"Parsed {len(inst.routes)} MikroTik routes")
        return inst

    def bgp_table(self, vrf: str = "default") -> BGPRouteTable:
        """Convert routes to the shared model."""
        routes = []
        for route in self.routes:
            route_data = {
                "prefix": route.prefix,
                "active": route.active,
                "age": route.age,
                "weight": route.weight,
                "med": route.med,
                "local_preference": route.local_preference,
                "as_path": route.as_path,
                "as_set_origin": route.as_set_origin,
                "communities": route.all_communities,
                "ext_communities": route.ext_communities,
                "next_hop": route.next_hop,
                "source_rid": route.source_rid,
                "peer_rid": route.peer_rid,
                "rpki_state": route.rpki_state,
                "filtered": route.is_filtered,
            }
            # BGPRouteTable validates the routes, RPKI included, in one batch.
            routes.append(route_data)
        return MikrotikBGPRouteTable(
            vrf=vrf,
            count=len(routes),
            routes=routes,
            winning_weight="low",
        )


class MikrotikTracerouteTable(MikrotikBase):
    """MikroTik Traceroute Table."""

    target: str
    source: str
    hops: t.List["MikrotikTracerouteHop"] = []
    max_hops: int = 30
    packet_size: int = 60

    @classmethod
    def parse_text(  # noqa: C901 - vendor traceroute state machine
        cls, text: str, target: str, source: str
    ) -> "MikrotikTracerouteTable":
        """Parse a cleaned MikroTik traceroute table.

        The input is expected to be a single, clean traceroute table that has already
        been processed by the garbage cleaner to remove paging artifacts and duplicates.

        Expected format:
        ADDRESS                          LOSS SENT    LAST     AVG    BEST   WORST STD-DEV STATUS
        197.157.67.233                     0%    3   0.4ms     0.2     0.1     0.4     0.1
                                         100%    3 timeout
        41.78.188.153                      0%    3 210.8ms   210.8   210.8   210.9       0
        """
        _log = log.bind(parser="MikrotikTracerouteTable")

        _log.debug(
            "Parsing cleaned MikroTik traceroute table",
            target=target,
            source=source,
            lines=len(text.splitlines()),
        )

        lines = text.strip().split("\n")
        hops = []
        hop_number = 1

        # Find the table header to start parsing from
        header_found = False
        data_start_index = 0
        has_index_column = False

        for i, line in enumerate(lines):
            if "ADDRESS" in line and "LOSS" in line and "SENT" in line:
                header_found = True
                data_start_index = i + 1
                # Some RouterOS versions prefix each row with a hop-index column,
                # so the header begins with "#" (e.g. "# ADDRESS LOSS SENT ...").
                # Detect it here so the data rows can drop that leading column.
                header_tokens = line.split()
                has_index_column = bool(header_tokens) and header_tokens[0] == "#"
                break

        if not header_found:
            _log.warning("No traceroute table header found in cleaned output")
            return MikrotikTracerouteTable(target=target, source=source, hops=[])

        # Parse data rows
        for i in range(data_start_index, len(lines)):
            line = lines[i].strip()

            # Skip empty lines
            if not line:
                continue

            # Stop at any remaining paging markers (shouldn't happen with cleaned input)
            if "-- [Q quit|C-z pause]" in line:
                break

            try:
                # Parse data line
                parts = line.split()
                # Drop the leading hop-index column when present (e.g. "0  1.2.3.4 ...").
                if has_index_column and parts and re.fullmatch(r"\d+", parts[0]):
                    parts = parts[1:]
                if len(parts) < 3:
                    continue

                # Check if this is a timeout line (starts with percentage)
                if parts[0].endswith("%"):
                    # Timeout hop: "100% 3 timeout". A row with no address never
                    # got a reply, so it is unanswered whatever LOSS says: RouterOS
                    # prints an in-flight probe as "0% 1 0ms" with no address.
                    ip_address = None
                    loss_pct = 100
                    sent_count = int(parts[1])
                    last_rtt = None
                    avg_rtt = None
                    best_rtt = None
                    worst_rtt = None
                else:
                    # Normal hop: "197.157.67.233 0% 3 0.4ms 0.2 0.1 0.4 0.1"
                    ip_address = parts[0]
                    if len(parts) < 7:
                        continue

                    loss_pct = int(parts[1].rstrip("%"))
                    sent_count = int(parts[2])

                    # Parse RTT values
                    def parse_rtt(rtt_str: str) -> t.Optional[float]:
                        if rtt_str in ("timeout", "-", "0ms", "*"):
                            return None
                        rtt_clean = re.sub(r"ms$", "", rtt_str)
                        try:
                            return float(rtt_clean)
                        except ValueError:
                            return None

                    last_rtt = parse_rtt(parts[3])
                    avg_rtt = parse_rtt(parts[4])
                    best_rtt = parse_rtt(parts[5])
                    worst_rtt = parse_rtt(parts[6])

                hop = MikrotikTracerouteHop(
                    hop_number=hop_number,
                    ip_address=ip_address,
                    hostname=None,  # MikroTik doesn't do reverse DNS by default
                    loss_pct=loss_pct,
                    sent_count=sent_count,
                    last_rtt=last_rtt,
                    avg_rtt=avg_rtt,
                    best_rtt=best_rtt,
                    worst_rtt=worst_rtt,
                )

                hops.append(hop)
                hop_number += 1

            except (ValueError, IndexError) as e:
                _log.debug("Failed to parse traceroute data line", line=line, error=str(e))
                continue

        result = MikrotikTracerouteTable(target=target, source=source, hops=hops)
        _log.info("Parsed cleaned traceroute table", hops=len(hops))
        return result

    def traceroute_result(self):
        """Convert to TracerouteResult format."""
        # Project
        from hyperglass.log import log
        from hyperglass.models.data.traceroute import TracerouteHop, TracerouteResult

        _log = log.bind(parser="MikrotikTracerouteTable")

        converted_hops = []
        for hop in self.hops:
            # Handle truncated IP addresses
            ip_address = hop.ip_address
            display_ip = None

            if hop.ip_address and hop.ip_address.endswith("..."):
                # For truncated IPs, store for display but set ip_address to None for validation
                display_ip = hop.ip_address
                ip_address = None

            created_hop = TracerouteHop(
                hop_number=hop.hop_number,
                ip_address=ip_address,  # None for truncated IPs
                display_ip=display_ip,  # Truncated IP for display
                hostname=hop.hostname,
                # Set RTT values to ensure avg_rtt property returns MikroTik's AVG value
                # Since avg_rtt = (rtt1 + rtt2 + rtt3) / 3, we set all to the MikroTik AVG
                rtt1=hop.avg_rtt,  # Set to AVG so computed average is correct
                rtt2=hop.avg_rtt,  # Set to AVG so computed average is correct
                rtt3=hop.avg_rtt,  # Set to AVG so computed average is correct
                # MikroTik-specific statistics (preserve original values)
                loss_pct=hop.loss_pct,
                sent_count=hop.sent_count,
                last_rtt=hop.last_rtt,  # Preserve LAST value
                best_rtt=hop.best_rtt,  # Preserve BEST value
                worst_rtt=hop.worst_rtt,  # Preserve WORST value
                # BGP enrichment fields will be populated by enrichment plugin
                # For truncated IPs, these will remain None/empty
                asn=None,
                org=None,
                prefix=None,
                country=None,
                rir=None,
                allocated=None,
            )

            converted_hops.append(created_hop)

        return TracerouteResult(
            target=self.target,
            source=self.source,
            hops=converted_hops,
            max_hops=self.max_hops,
            packet_size=self.packet_size,
            raw_output=None,  # Will be set by the plugin
        )


class MikrotikTracerouteHop(MikrotikBase):
    """Individual MikroTik traceroute hop."""

    hop_number: int
    ip_address: t.Optional[str] = None
    hostname: t.Optional[str] = None

    # MikroTik-specific statistics
    loss_pct: t.Optional[int] = None
    sent_count: t.Optional[int] = None
    last_rtt: t.Optional[float] = None
    avg_rtt: t.Optional[float] = None
    best_rtt: t.Optional[float] = None
    worst_rtt: t.Optional[float] = None

    @property
    def is_timeout(self) -> bool:
        """Check if this hop is a timeout."""
        return self.ip_address is None or self.loss_pct == 100
