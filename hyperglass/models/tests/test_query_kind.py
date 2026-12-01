"""Built-in directive ids resolve to one query kind through one parser."""

# Third Party
import pytest

# Project
from hyperglass.constants import SUPPORTED_QUERY_TYPES, builtin_query_kind
from hyperglass.defaults.directives import init_builtin_directives


@pytest.mark.parametrize(
    ("directive_id", "expected"),
    (
        ("__hyperglass_frr_bgp_route__", "bgp_route"),
        ("__hyperglass_cisco_ios_bgp_route_table__", "bgp_route"),
        ("__hyperglass_juniper_bgp_aspath__", "bgp_aspath"),
        ("__hyperglass_frr_bgp_community_table__", "bgp_community"),
        ("__hyperglass_arista_eos_ping__", "ping"),
        ("__hyperglass_vyos_traceroute__", "traceroute"),
        # Ids without the built-in prefix are custom directives.
        ("ping", None),
        ("bgp_route", None),
        ("private_bgp_route__", None),
        ("private_traceroute_table__", None),
        # The prefix alone does not make a kind.
        ("__hyperglass_frr_show_version__", None),
    ),
)
def test_builtin_query_kind(directive_id: str, expected) -> None:
    """Accept only prefixed built-in ids that end in a supported kind."""
    assert builtin_query_kind(directive_id) == expected


def test_every_builtin_directive_has_a_query_kind() -> None:
    """Every shipped built-in resolves to a supported kind."""
    for directive in init_builtin_directives():
        assert directive.query_kind in SUPPORTED_QUERY_TYPES, directive.id
