"""Read ArcOS OpenConfig BGP loc-rib JSON from ConfD `show | display json`."""

# Standard Library
import json
import typing as t
from ipaddress import ip_address, ip_network

# Third Party
from pydantic import PrivateAttr

# Project
from hyperglass.util import is_community, parse_as_path, parse_communities, as_path_ends_in_set
from hyperglass.constants import RPKIState
from hyperglass.models.data import BGPRouteTable
from hyperglass.exceptions.private import ParsingError

# Local
from .._output import OutputPlugin


def _json_payload(text: str) -> t.Any:
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end <= start:
            start, end = text.find("["), text.rfind("]")
        if start < 0 or end <= start:
            raise ValueError("Not ArcOS OpenConfig JSON") from None
        return json.loads(text[start : end + 1])


def _walk(obj: t.Any) -> t.Iterator[dict]:
    if isinstance(obj, dict):
        yield obj
        for value in obj.values():
            yield from _walk(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from _walk(value)


def _first_key(node: dict, *names: str) -> t.Any:
    lower = {str(key).lower(): value for key, value in node.items()}
    for name in names:
        if name in node:
            return node[name]
        if name.lower() in lower:
            return lower[name.lower()]
    return None


def _merged_state(node: dict) -> dict:
    state = node.get("state")
    if isinstance(state, dict):
        return {**state, **{key: value for key, value in node.items() if key != "state"}}
    return dict(node)


def _segment_members(node: t.Any) -> t.Optional[list]:
    """Return a node's own AS path members, or None if it lists none."""
    if not isinstance(node, dict):
        return None
    members = _first_key(node, "member", "members")
    if isinstance(members, (str, int)):
        members = [members]
    if isinstance(members, list) and members and not isinstance(members[0], dict):
        return members
    return None


def _segments(obj: t.Any, kind: str = "") -> t.Iterator[t.Tuple[str, list]]:
    """Yield each AS path segment's type and members.

    OpenConfig may put the type beside the members, on the enclosing segment, or in
    its `config` or `state`, so a segment inherits the type of the node it is in.
    A segment's members are read from one place only, so a segment that repeats
    them is counted once: the segment itself when it lists them, else its `state`,
    else its `config`.
    """
    if isinstance(obj, list):
        for value in obj:
            yield from _segments(value, kind)
        return
    if not isinstance(obj, dict):
        return
    nodes = [obj, *(obj[key] for key in ("config", "state") if isinstance(obj.get(key), dict))]
    kind = next(
        (
            str(value).upper()
            for node in nodes
            if (value := _first_key(node, "type", "as-path-type"))
        ),
        kind,
    )
    members = _segment_members(obj)
    if members is not None:
        yield kind, members
        skip = {"config", "state"}
    elif _segment_members(obj.get("state")) is not None:
        skip = {"config"}
    else:
        skip = set()
    for key, value in obj.items():
        if key not in skip:
            yield from _segments(value, kind)


def _as_members(node: dict) -> t.Tuple[t.List[int], bool]:
    """Return the AS path and whether it ends in an AS_SET."""
    raw = _first_key(node, "as-path", "as_path")
    if raw is None:
        raw = node
    members: t.List = []
    found = False
    as_set_origin = False
    for kind, segment in _segments(raw):
        found = True
        # Confederation segments are internal, as in `parse_as_path`; AS_SET
        # members are kept like sequence members.
        if "CONFED" not in kind and segment:
            members.extend(segment)
            as_set_origin = kind.endswith("AS_SET")
    if found:
        return parse_as_path(members, strict=True), as_set_origin
    if isinstance(raw, list) and raw and not isinstance(raw[0], dict):
        return parse_as_path(raw, strict=True), False
    if isinstance(raw, str):
        return parse_as_path(raw, strict=True), as_path_ends_in_set(raw)
    return [], False


def _communities(node: dict, *names: str) -> t.List[str]:
    """Read the values of the `community` leaves, or of the leaves in `names`.

    OpenConfig keeps extended communities in separate `ext-community` leaves.
    """
    names = names or ("community", "communities")
    found: t.List[str] = []
    for candidate in _walk(node):
        value = _first_key(candidate, *names)
        if isinstance(value, list):
            found.extend(parse_communities(item for item in value if not isinstance(item, dict)))
        elif isinstance(value, str):
            # Only a string made of communities, not some other `community` leaf.
            values = parse_communities(value)
            if all(map(is_community, values)):
                found.extend(values)
    # Nested `config` and `state` copies can repeat a community; `BGPRoute`
    # lists each community once, in first-seen order.
    return found


def _next_hop(node: dict) -> str:
    value = _first_key(node, "next-hop", "nexthop", "next_hop")
    if value is None:
        raise ValueError("Missing next-hop")
    return str(ip_address(str(value).split("/")[0]))


def _int_field(node: dict, default: int, *names: str) -> int:
    value = _first_key(node, *names)
    if value in (None, ""):
        return default
    return int(value)


def _attr_sets(tree: t.Any) -> dict[int, dict]:
    sets: dict[int, dict] = {}
    for node in _walk(tree):
        index = _first_key(node, "index")
        if index is None:
            continue
        if _first_key(node, "next-hop", "nexthop", "as-path", "local-pref", "med") is None:
            state = node.get("state")
            if not isinstance(state, dict):
                continue
        try:
            idx = int(index)
        except (TypeError, ValueError):
            continue
        merged = _merged_state(node)
        current = sets.get(idx, {})
        for key, value in merged.items():
            if key not in current or current[key] in (None, "", [], {}):
                current[key] = value
        sets[idx] = current
    return sets


def _route_nodes(tree: t.Any) -> t.List[dict]:
    attributes = _attr_sets(tree)
    routes = []
    for node in _walk(tree):
        prefix = _first_key(node, "prefix")
        if not isinstance(prefix, str):
            continue
        try:
            ip_network(prefix)
        except ValueError:
            continue
        merged = _merged_state(node)
        index = _first_key(merged, "attr-index", "attr_index")
        if index is not None:
            extra = attributes.get(int(index), {})
            merged = {**extra, **merged}
        has_route = any(
            _first_key(merged, name) is not None
            for name in (
                "valid-route",
                "next-hop",
                "nexthop",
                "as-path",
                "local-pref",
                "med",
                "attr-index",
            )
        )
        if not has_route:
            continue
        routes.append(merged)
    return routes


def _path(node: dict) -> dict:
    prefix = str(ip_network(_first_key(node, "prefix")))
    as_path, as_set_origin = _as_members(node)
    origin = _first_key(node, "origin")
    peer = ""
    if origin not in (None, "", "IGP", "EGP", "INCOMPLETE"):
        try:
            peer = str(ip_address(str(origin).split("/")[0]))
        except ValueError:
            peer = ""
    valid = _first_key(node, "valid-route", "valid_route")
    return {
        "prefix": prefix,
        "next_hop": _next_hop(node),
        "peer_rid": peer,
        "source_rid": peer,
        "as_path": as_path,
        "as_set_origin": as_set_origin,
        "communities": _communities(node),
        "ext_communities": _communities(node, "ext-community", "ext-communities"),
        "med": _int_field(node, 0, "med", "metric"),
        "local_preference": _int_field(node, 100, "local-pref", "local_pref", "local-preference"),
        "weight": 0,
        "active": valid is not False,
        "age": -1,
        "rpki_state": RPKIState.UNVERIFIED,
    }


def parse_arcos(text: str, target: str, vrf: str = "default") -> BGPRouteTable:
    """Extract only the exact target prefix; reject unfamiliar or incomplete data."""
    want = str(ip_network(target, strict=False))
    tree = _json_payload(text)
    if not isinstance(tree, (dict, list)) or not any(
        isinstance(node.get("loc-rib"), dict) for node in _walk(tree)
    ):
        raise ValueError("Missing ArcOS loc-rib")
    routes = []
    seen: set[tuple] = set()
    incomplete = False
    for node in _route_nodes(tree):
        prefix = _first_key(node, "prefix")
        try:
            if str(ip_network(str(prefix))) != want:
                continue
        except (TypeError, ValueError):
            continue
        try:
            path = _path(node)
        except (TypeError, ValueError, KeyError):
            incomplete = True
            continue
        key = (path["prefix"], path["next_hop"], tuple(path["as_path"]), path["active"])
        if key in seen:
            continue
        seen.add(key)
        routes.append(path)
    if incomplete:
        raise ValueError("Incomplete ArcOS path")
    return BGPRouteTable(vrf=vrf, count=len(routes), routes=routes, winning_weight="high")


class BGPRoutePluginArcOS(OutputPlugin):
    """Filter the full BGP instance for both ArcOS BGP Route directives."""

    _hyperglass_builtin: bool = PrivateAttr(True)
    platforms: t.Sequence[str] = ("arrcus_arcos",)
    directives: t.Sequence[str] = (
        "__hyperglass_arrcus_arcos_bgp_route__",
        "__hyperglass_arrcus_arcos_bgp_route_table__",
    )

    def process(self, *, output, query):
        """Return matching routes only, never raw instance data or parser failures."""
        try:
            text = output if isinstance(output, str) else "\n".join(output)
            table = parse_arcos(text, query.query_target, query.device.vrf or "default")
        except (ValueError, KeyError, TypeError) as error:
            raise ParsingError("Error parsing ArcOS response data") from error
        if query.device.structured_output:
            return table
        if not table.routes:
            return ("No route found.",)
        # Render validated route fields only; never stringify the device JSON.
        return tuple(
            "\n".join(
                (
                    f"Prefix: {route.prefix}",
                    f"Next hop: {route.next_hop}",
                    f"AS path: {' '.join(str(asn) for asn in route.as_path)}",
                    f"Local preference: {route.local_preference}",
                    f"MED: {route.med}",
                    f"Active: {route.active}",
                )
            )
            for route in table.routes
        )
