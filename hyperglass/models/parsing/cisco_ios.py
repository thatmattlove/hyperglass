"""Parse Cisco IOS, IOS XE, IOS-XR and NX-OS `show bgp` text output."""

# Standard Library
import re
import typing as t
from datetime import UTC, datetime
from ipaddress import ip_network

# Project
from hyperglass.log import log
from hyperglass.util import parse_as_path, parse_communities, as_path_ends_in_set
from hyperglass.constants import RPKIState
from hyperglass.models.data import BGPRouteTable

ENTRY = re.compile(r"^BGP routing table entry for (?P<prefix>[^\s,]+)")
NEXT_HOP = re.compile(r"^ {4}(?P<next_hop>\S+).* from (?P<peer>\S+) \((?P<rid>[^)]+)\)")
UPDATED = re.compile(r"Updated on (?P<time>\w{3} +\d+ \d{4} \d\d:\d\d:\d\d) (?P<tz>\S+)")
RPKI_DETAIL = re.compile(
    r"(?:RPKI State|Origin-AS validity:) (?P<state>valid|invalid|not found|not-found)"
)
RPKI_STATES = {
    "valid": RPKIState.VALID,
    "invalid": RPKIState.INVALID,
    "not found": RPKIState.UNKNOWN,
    "not-found": RPKIState.UNKNOWN,
    "V": RPKIState.VALID,
    "I": RPKIState.INVALID,
    "N": RPKIState.UNKNOWN,
}
# IOS and IOS XE print `Extended Community:`, IOS-XR `Extended community:` and NX-OS
# `Extcommunity:`.
EXT_COMMUNITY = re.compile(r"^(?:Extended [Cc]ommunity|Extcommunity):(?P<values>.*)$")
# A detail line that starts with its own label, such as `Last update: `. A wrapped
# community value has no space after its colon, such as `65000:1` or `RT:65000:1`.
LABEL = re.compile(r"^[A-Za-z][\w -]*:(?:\s|$)")
# NX-OS starts each path of a detail entry with its type and prints the AS path below it.
NXOS_PATH = re.compile(r"^ {2}Path type: ")
NXOS_AS_PATH = re.compile(r"^ {2}AS-Path: (?P<path>[^,]*)")
# A summary-table path starts with a status code; footer lines such as `Processed` do not.
# A path that is not valid has no `*`, so its first code can be a path type (`i`, `e`),
# an IOS path flag (`m`, `b`, `f`, `a`, `c`, `t`, `L`) or an NX-OS one (`c`, `l`, `a`, `I`).
STATUS_CODES = "*>sdhrSxVINieclmbfatL"
# Status-column offset and status-code RPKI letters per platform. IOS prints a path's
# status one character right of the header. NX-OS uses `I` for an injected path and
# IOS-XR uses `N` for a next-hop discard, so only IOS status codes carry RPKI state.
TABLE_LAYOUT = {
    "cisco_ios": {"shift": 1, "rpki": True},
    "cisco_xr": {"shift": 0, "rpki": False},
    "cisco_nxos": {"shift": 0, "rpki": False},
}
# An empty result is a normal answer; any other `%` line is a command error. IOS-XR
# prints the message with `%%`.
NOT_FOUND = ("% Network not in table", "%% Network not in table")


def _new_route(prefix: str) -> t.Dict[str, t.Any]:
    return {
        "prefix": prefix,
        "active": False,
        "age": 0,
        "weight": 0,
        "med": 0,
        "local_preference": 100,
        "as_path": [],
        "communities": [],
        "ext_communities": [],
        "next_hop": "",
        "source_rid": "",
        "peer_rid": "",
        # IOS prints a validation state only when the router validates origins.
        "rpki_state": RPKIState.UNVERIFIED,
    }


def _classful(network: str) -> str:
    """Add the classful length IOS omits from some IPv4 networks."""
    if "/" in network or ":" in network:
        return network
    first = int(network.split(".")[0])
    length = 8 if first < 128 else 16 if first < 192 else 24
    return str(ip_network(f"{network}/{length}", strict=False))


def _age(match: t.Match) -> int:
    # Only a UTC timestamp converts to an age without the device's time zone rules.
    if match.group("tz") != "UTC":
        return 0
    updated = datetime.strptime(match.group("time"), "%b %d %Y %H:%M:%S").replace(tzinfo=UTC)
    return max(int((datetime.now(UTC) - updated).total_seconds()), 0)


def _set_as_path(route: t.Dict[str, t.Any], value: str) -> None:
    route["as_path"] = parse_as_path(value)
    route["as_set_origin"] = as_path_ends_in_set(value)


def _apply_attributes(route: t.Dict[str, t.Any], line: str) -> None:
    for field in (part.strip() for part in line.split(",")):
        key, _, value = field.partition(" ")
        if key == "metric":
            route["med"] = int(value)
        elif key == "localpref":
            route["local_preference"] = int(value)
        elif key == "weight":
            route["weight"] = int(value)
        elif key == "MED" and value.isdigit():
            route["med"] = int(value)
        elif key == "best":
            route["active"] = True


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def _apply_path_line(route: t.Dict[str, t.Any], line: str) -> t.Optional[str]:
    """Apply one path detail line, and return the community field it fills, if any."""
    stripped = line.strip()
    field = None
    next_hop = NEXT_HOP.match(line)
    if next_hop:
        route["next_hop"] = next_hop.group("next_hop")
        route["peer_rid"] = next_hop.group("peer")
        route["source_rid"] = next_hop.group("rid")
    elif stripped.startswith("Origin "):
        _apply_attributes(route, stripped)
    elif stripped.startswith("Community: "):
        field = "communities"
        route[field].extend(parse_communities(stripped.removeprefix("Community: ")))
    elif stripped.startswith("Large Community: "):
        field = "communities"
        route[field].extend(parse_communities(stripped.removeprefix("Large Community: ")))
    elif match := EXT_COMMUNITY.match(stripped):
        field = "ext_communities"
        route[field].extend(parse_communities(match.group("values")))
    if match := UPDATED.search(stripped):
        route["age"] = _age(match)
    if match := RPKI_DETAIL.search(stripped):
        route["rpki_state"] = RPKI_STATES[match.group("state")]
    return field


def parse_detail(output: str) -> t.List[t.Dict[str, t.Any]]:
    """Convert `show bgp <afi> unicast <prefix>` path detail to standard route fields."""
    routes = []
    prefix = ""
    route = None
    wrap: t.Optional[t.Tuple[str, int]] = None
    for line in output.splitlines():
        entry = ENTRY.match(line)
        if entry:
            prefix = _classful(entry.group("prefix"))
            route = None
            continue
        if not prefix:
            continue
        # Each path starts with its AS path, or `Local`, indented by two spaces.
        if re.match(r"^ {2}(Local|[\d({\[])", line):
            route, wrap = _new_route(prefix), None
            routes.append(route)
            _set_as_path(route, line.split(", ")[0])
            continue
        if NXOS_PATH.match(line):
            route, wrap = _new_route(prefix), None
            routes.append(route)
            route["active"] = "is best path" in line
            continue
        if route is not None and (match := NXOS_AS_PATH.match(line)):
            _set_as_path(route, match.group("path"))
            continue
        if route is None:
            wrap = None
        else:
            stripped = line.strip()
            # IOS and NX-OS wrap a long community list onto further, deeper-indented lines.
            if wrap and stripped and _indent(line) > wrap[1] and not LABEL.match(stripped):
                route[wrap[0]].extend(parse_communities(stripped))
                continue
            field = _apply_path_line(route, line)
            wrap = (field, _indent(line)) if field else None
    return routes


def _apply_table_columns(route: t.Dict[str, t.Any], line: str, col: t.Dict[str, int]) -> None:
    """Read the next hop, metrics and AS path from one summary-table line."""
    metric_start = col["next_hop"]
    if len(line) > metric_start and not line[metric_start].isspace():
        route["next_hop"] = line[metric_start:].split()[0]
        metric_start += len(route["next_hop"])
    if len(line) <= col["path"]:
        return
    metric = line[metric_start : col["metric"]].strip()
    locprf = line[col["metric"] : col["locprf"]].strip()
    weight = line[col["locprf"] : col["weight"]].strip()
    route["med"] = int(metric) if metric else 0
    route["local_preference"] = int(locprf) if locprf else 100
    route["weight"] = int(weight) if weight else 0
    # The last path token is the origin code.
    path_tokens = line[col["path"] :].rsplit(maxsplit=1)
    _set_as_path(route, path_tokens[0] if path_tokens else "")


def _start_path(
    line: str,
    status: str,
    col: t.Dict[str, int],
    layout: t.Dict[str, t.Any],
    prefix: str,
) -> t.Tuple[t.Dict[str, t.Any], str, t.Optional[t.Dict[str, int]]]:
    """Start a summary-table path at a status code.

    Return the route, its prefix and the columns for the rest of the line, or no columns
    when the path continues on the next line. Further paths of a prefix leave the network
    blank.
    """
    network = line[col["network"] :].split()
    has_network = bool(network) and not line[col["network"]].isspace()
    if has_network:
        prefix = _classful(network[0])
    route = _new_route(prefix)
    route["active"] = ">" in status
    if layout["rpki"]:
        route["rpki_state"] = next(
            (RPKI_STATES[c] for c in status if c in "VIN"), RPKIState.UNVERIFIED
        )
    end = col["network"] + len(network[0]) if has_network else 0
    if end < col["next_hop"]:
        return route, prefix, col
    if len(network) == 1:
        # IOS moves the rest of a long network's path onto the next line.
        return route, prefix, None
    # NX-OS keeps it on one line and pushes every later column right.
    overflow = end + 1 - col["next_hop"]
    return (
        route,
        prefix,
        {name: index if name == "network" else index + overflow for name, index in col.items()},
    )


def parse_table(output: str, platform: str = "cisco_ios") -> t.List[t.Dict[str, t.Any]]:
    """Convert the `show bgp <afi> unicast` summary table to standard route fields.

    The summary table carries no communities. IOS moves a long network onto its own
    line. Its continuation aligns with the header on IOL or one character right on IOSv.
    NX-OS keeps the line and shifts the later columns right. A line that starts with a
    status code sits one character right of the header on IOS.
    """
    layout = TABLE_LAYOUT[platform]
    routes = []
    columns = None
    prefix = ""
    route = None
    for line in output.splitlines():
        if line.lstrip().startswith("Network") and "Next Hop" in line:
            columns = {
                "network": line.index("Network"),
                "next_hop": line.index("Next Hop"),
                "metric": line.index("Metric") + len("Metric"),
                "locprf": line.index("LocPrf") + len("LocPrf"),
                "weight": line.index("Weight") + len("Weight"),
                "path": line.index("Path"),
            }
            continue
        if columns is None or not line.strip():
            continue
        status = line[: columns["network"] + layout["shift"]]
        if status.strip() and status.strip()[0] not in STATUS_CODES:
            continue
        # IOSv retains the status-row offset on wrapped paths; IOL aligns to the header.
        indentation = len(line) - len(line.lstrip())
        shifted_continuation = indentation == columns["next_hop"] + layout["shift"]
        shift = layout["shift"] if status.strip() or shifted_continuation else 0
        col = {name: index + shift for name, index in columns.items()}
        if status.strip():
            route, prefix, col = _start_path(line, status, col, layout, prefix)
            routes.append(route)
            if col is None:
                continue
        if route is not None:
            _apply_table_columns(route, line, col)
    return routes


def parse_cisco_ios_routes(output: str, platform: str = "cisco_ios") -> t.List[t.Dict[str, t.Any]]:
    """Convert one Cisco `show bgp` response, in either form, to standard route fields."""
    for line in output.splitlines():
        stripped = line.strip()
        if stripped.startswith("%") and stripped not in NOT_FOUND:
            raise ValueError(f"Cisco command error: {stripped}")
    if "BGP routing table entry for" in output:
        return parse_detail(output)
    return parse_table(output, platform)


def cisco_ios_bgp_table(
    routes: t.List[t.Dict[str, t.Any]], platform: str = "cisco_ios", vrf: str = "default"
) -> BGPRouteTable:
    """Combine parsed Cisco routes into one standard BGP table."""
    serialized = BGPRouteTable(
        vrf=vrf,
        count=len(routes),
        routes=routes,
        winning_weight="high",
    )

    log.bind(platform=platform, response=repr(serialized)).debug("Serialized response")
    return serialized
