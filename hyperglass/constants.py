"""Constant definitions used throughout the application."""

# Standard Library
import typing as t
from enum import IntEnum

__name__ = "hyperglass"
__version__ = "3.0.0rc3"
__author__ = "Matt Love and the Hyperglass contributors"
__copyright__ = "Copyright 2024 Matthew Love, 2024-2026 The Hyperglass contributors"
__license__ = "BSD 3-Clause Clear License"

# Compatibility metadata retained for existing API consumers.
__upstream_version__ = "2.0.4"
__upstream_url__ = "https://github.com/hyperglass-community/hyperglass"

METADATA = (__name__, __version__, __author__, __copyright__, __license__)

MIN_PYTHON_VERSION = (3, 11)

MIN_NODE_VERSION = (22, 13)


class RPKIState(IntEnum):
    """RPKI origin validation state of a route.

    The integer values are part of the API contract: they are serialized to
    the UI (which maps them to the `web.text.rpki_*` labels) and cached in
    Redis, so they must never change.
    """

    INVALID = 0
    VALID = 1
    # No ROA covers the prefix (RFC 6811 NotFound).
    UNKNOWN = 2
    # Not validated: no RPKI data, an internal route, or a failed lookup.
    UNVERIFIED = 3


# Most ASNs one AS path enrichment request can carry. The UI sends at most this many,
# and the backend refuses a longer list.
AS_PATH_ENRICHMENT_MAX_ASNS = 64

# Link the UI opens for an ASN. `{asn}` is replaced with the AS number.
ASN_LINK_URL = "https://bgp.tools/as/{asn}"

# Traceroute colour bands in the UI. A round-trip time in milliseconds below the first
# value shows green, below the second yellow, and red otherwise.
TRACEROUTE_RTT_THRESHOLDS = (50, 200)

# Packet loss of 0% shows green, below this percentage yellow, and red otherwise.
TRACEROUTE_LOSS_THRESHOLD = 50


# Platform families: the device platform keys of one vendor's operating systems. Plugins,
# drivers and checks reference these instead of repeating the keys.
JUNIPER_PLATFORMS = ("juniper", "juniper_junos")
HUAWEI_PLATFORMS = ("huawei", "huawei_vrpv8")
MIKROTIK_PLATFORMS = ("mikrotik_routeros", "mikrotik_switchos")
CISCO_PLATFORMS = ("cisco_ios", "cisco_xr", "cisco_nxos")

# Platforms that take a prefix query target as `<address> <prefix length>`.
TARGET_FORMAT_SPACE = HUAWEI_PLATFORMS

# Additional parsers become supported with their directives and tests.
SUPPORTED_STRUCTURED_OUTPUT = (
    "frr",
    "juniper",
    "arista_eos",
    "juniper_junos",
    "huawei",
    "huawei_vrpv8",
    "mikrotik_routeros",
    "mikrotik_switchos",
    "cisco_ios",
    "cisco_xr",
    "cisco_nxos",
    "bird",
    "openbgpd",
    "vyos",
    "arrcus_arcos",
    "aruba_aoscx",
    "cumulus_linux",
    "dell_force10",
    "dell_os10",
    "extreme_exos",
    "fortinet",
    "hp_comware",
    "ipinfusion_ocnos",
    "paloalto_panos",
    "sonic",
    "nokia_sros",
    "vyos_1_3",
    "tnsr",
    "extreme_vsp",
)

CONFIG_EXTENSIONS = ("py", "yaml", "yml", "json", "toml")

STATUS_CODE_MAP = {"warning": 400, "error": 400, "danger": 500}

DNS_OVER_HTTPS = {
    "google": "https://dns.google/resolve",
    "cloudflare": "https://cloudflare-dns.com/dns-query",
    "server": "/api/dns",
}

# The route table's columns: the header, the route field and the alignment. A shown
# column's header is the `web.text` key of its label, which also labels the field in the
# copied text. `None` hides the column: the table and the copied text both leave it out,
# so its header is a plain label that is never rendered, and isn't configurable.
PARSED_RESPONSE_FIELDS = (
    ("route_prefix", "prefix", "left"),
    ("Active", "active", None),
    ("route_rpki_state", "rpki_state", "center"),
    ("route_as_path", "as_path", "left"),
    ("route_next_hop", "next_hop", "left"),
    ("Origin", "source_as", None),
    ("route_weight", "weight", "center"),
    ("route_local_preference", "local_preference", "center"),
    ("route_med", "med", "center"),
    ("route_communities", "communities", "center"),
    ("route_ext_communities", "ext_communities", "center"),
    ("route_originator", "source_rid", "right"),
    ("route_peer", "peer_rid", "right"),
    ("route_age", "age", "right"),
)

SUPPORTED_QUERY_FIELDS = ("query_location", "query_type", "query_target", "query_vrf")
SUPPORTED_QUERY_TYPES = (
    "bgp_route",
    "bgp_community",
    "bgp_aspath",
    "ping",
    "traceroute",
)


def builtin_query_kind(directive_id: str) -> t.Optional[str]:
    """Return the query kind of a built-in directive id, or None for any other id.

    A built-in id has the form `__hyperglass_<platform>_<kind>__`, with an optional
    `_table` before the closing underscores.
    """
    if directive_id.startswith("__hyperglass_"):
        for kind in SUPPORTED_QUERY_TYPES:
            if directive_id.endswith((f"_{kind}__", f"_{kind}_table__")):
                return kind
    return None


FUNC_COLOR_MAP = {
    "primary": "cyan",
    "secondary": "blue",
    "success": "green",
    "warning": "yellow",
    "error": "orange",
    "danger": "red",
}

TRANSPORT_REST = ("frr_legacy", "bird_legacy")

SCRAPE_HELPERS = {
    "arista": "arista_eos",
    "ios": "cisco_ios",
    "juniper_junos": "juniper",
    "junos": "juniper",
    "mikrotik": "mikrotik_routeros",
    "tsnr": "tnsr",
    "arcos": "arrcus_arcos",
}

# Connection drivers a device may set with `driver`. The `SupportedDriver` config type
# and the driver allowlist are both derived from this tuple.
SUPPORTED_DRIVERS = ("netmiko", "hyperglass_http_client")

DRIVER_MAP = {
    "bird": "netmiko",
    "frr": "netmiko",
    "openbgpd": "netmiko",
    "sonic": "netmiko",
    "vyos_1_3": "netmiko",
    "tnsr": "netmiko",
    "arrcus_arcos": "netmiko",
    "http": "hyperglass_http_client",
}

# Platforms with their own built-in directives that use another Netmiko device type.
NETMIKO_DEVICE_TYPES = {
    "vyos_1_3": "vyos",
    # Netmiko has no TNSR driver. Its generic driver finds the `tnsr#` prompt per command and
    # sends no paging command.
    "tnsr": "generic",
}

LINUX_PLATFORMS = (
    "frr",
    "bird",
    "openbgpd",
    "sonic",
    "arrcus_arcos",
)

# Platforms whose commands a POSIX shell parses: Netmiko's `linux_ssh` family, VyOS
# operational mode, and TNSR's `dataplane shell`. Command arguments are quoted on these
# platforms. Netmiko's `_ssh` aliases name the same device types, so each is included.
_SHELL_PLATFORMS = (
    *LINUX_PLATFORMS,
    "linux",
    "cumulus_linux",
    "corelight_linux",
    "edgecore_sonic",
    "f5_linux",
    "ovs_linux",
    "opengear_linux",
    "zpe_nodegrid",
    "cisco_apic",
    "vyos",
    "vyos_1_3",
    "brocade_vyos",
    "vyatta_vyos",
    "ubiquiti_edgerouter",
    "tnsr",
)
SHELL_PLATFORMS = frozenset((*_SHELL_PLATFORMS, *(f"{p}_ssh" for p in _SHELL_PLATFORMS)))
