"""Test BGP community extraction."""

# Third Party
import pytest

# Local
from ..validation import is_community, parse_communities


@pytest.mark.parametrize(
    "value,expected",
    (
        # Standard, large and plain 32-bit communities.
        ("65000:1 65000:2", ["65000:1", "65000:2"]),
        ("65000:1:2", ["65000:1:2"]),
        ("4294967041", ["4294967041"]),
        # Well-known names as the vendors print them (FRR, Cisco, Junos, OpenBGPD).
        (
            "65000:1 no-export no-advertise local-AS no-peer blackhole graceful-shutdown",
            [
                "65000:1",
                "no-export",
                "no-advertise",
                "local-AS",
                "no-peer",
                "blackhole",
                "graceful-shutdown",
            ],
        ),
        ("no-export-subconfed llgr-stale", ["no-export-subconfed", "llgr-stale"]),
        ("NO_EXPORT NO_EXPORT_SUBCONFED", ["NO_EXPORT", "NO_EXPORT_SUBCONFED"]),
        # Extended communities keep the vendor's type prefix and spelling.
        ("RT:65000:1 SoO:65000:2", ["RT:65000:1", "SoO:65000:2"]),
        ("rt:65000:1 target:192.0.2.1:100", ["rt:65000:1", "target:192.0.2.1:100"]),
        ("target:2001:db8::1:100", ["target:2001:db8::1:100"]),
        # Huawei and Comware wrap values in angle brackets and separate with commas.
        ("<64501:20508>, <65001:1000>, no-export", ["64501:20508", "65001:1000", "no-export"]),
        ("RT <64501 : 1>", ["RT:64501:1"]),
        ("RT <64501 : 1>, SoO <192.0.2.1 : 7>", ["RT:64501:1", "SoO:192.0.2.1:7"]),
        ("RT<64501 : 1>", ["RT:64501:1"]),
        ("RT<64501:1>", ["RT:64501:1"]),
        ("<1 : 2>", ["1:2"]),
        ("<65000:1> <1 : 2>", ["65000:1", "1:2"]),
        # A name before a bracketed community is not a type prefix.
        ("internet <65000:1>", ["internet", "65000:1"]),
        ("no-export <65000:1>", ["no-export", "65000:1"]),
        (" : ", []),
        # MikroTik separates with commas only.
        ("65000:1,65000:2:3,no-export", ["65000:1", "65000:2:3", "no-export"]),
        # Junos prefixes large communities.
        ("large:65000:1:2", ["65000:1:2"]),
        # Placeholders and truncation markers are not communities.
        ("none", []),
        ("(null)", []),
        ("65000:1 ...", ["65000:1"]),
        ("", []),
        (None, []),
    ),
)
def test_parse_community_text(value, expected):
    assert parse_communities(value) == expected


def test_parse_community_list():
    assert parse_communities(["65000:1", "large:65000:1:2", "no-export", ""]) == [
        "65000:1",
        "65000:1:2",
        "no-export",
    ]


@pytest.mark.parametrize(
    "value,expected",
    (
        ("noExport", "no-export"),
        ("noAdvertise", "no-advertise"),
        ("localAs", "local-AS"),
        ("noPeer", "no-peer"),
        ("gracefulShutdown", "graceful-shutdown"),
        ("acceptown", "accept-own"),
        ("acceptownnexthop", "accept-own-nexthop"),
        ("llgrStale", "llgr-stale"),
        ("noLlgr", "no-llgr"),
        ("routeFilterTranslatedV4", "route-filter-translated-v4"),
        ("routeFilterV4", "route-filter-v4"),
        ("routeFilterTranslatedV6", "route-filter-translated-v6"),
        ("routeFilterV6", "route-filter-v6"),
        ("blackhole", "blackhole"),
    ),
)
def test_frr_json_names_use_the_cli_spelling(value, expected):
    """FRR's JSON list spells well-known communities differently from its CLI."""
    assert parse_communities([value]) == [expected]


def test_no_value_contains_a_comma():
    """The `name` community mode joins a community and its name with a comma."""
    assert all("," not in c for c in parse_communities("65000:1,65000:2, no-export"))


def test_list_elements_are_not_split():
    """A list holds values the device already separated (Junos, Arista, FRR, OpenBGPD)."""
    assert parse_communities([" 65000:1 ", "unknown iana 30c", "none", "large:1:2:3"]) == [
        "65000:1",
        "unknown iana 30c",
        "1:2:3",
    ]


@pytest.mark.parametrize(
    "value,expected",
    (
        ("65000:2 65000:1 65000:2", ["65000:2", "65000:1"]),
        (["65000:1", "65000:1"], ["65000:1"]),
        ("target:2001:db8::1:100 target:2001:db8::1:100", ["target:2001:db8::1:100"]),
        # Duplicates that only appear once the spelling is normalised.
        (["large:65000:1:2", "65000:1:2"], ["65000:1:2"]),
        (["noExport", "no-export"], ["no-export"]),
        ("<65000:1>, 65000:1", ["65000:1"]),
        ("RT <64501 : 1> RT:64501:1", ["RT:64501:1"]),
    ),
)
def test_duplicates_are_dropped_in_first_seen_order(value, expected):
    """Communities are a set (RFC 1997, RFC 4360, RFC 8092): a repeat adds nothing (#654)."""
    assert parse_communities(value) == expected


@pytest.mark.parametrize(
    "value",
    (
        "65000:1",
        "65000:1:2",
        "4294967041",
        "large:65000:1:2",
        "RT:65000:1",
        "target:2001:db8::1:100",
        "no-export",
        "local-AS",
        "NO_EXPORT_SUBCONFED",
        "noExport",
        "gshut",
    ),
)
def test_is_community(value):
    assert is_community(value)


@pytest.mark.parametrize("value", ("Path", "Id", "update:Mon", "Last", "", "kbytes*"))
def test_is_not_community(value):
    assert not is_community(value)
