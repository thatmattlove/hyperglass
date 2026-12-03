"""Test ASN parsing utilities."""

# Third Party
import pytest

# Local
from ..validation import parse_asn, parse_as_path, as_path_ends_in_set


@pytest.mark.parametrize(
    "value,expected",
    (
        ("65000", 65000),
        (65000, 65000),
        ("4259840100", 4259840100),
        ("65000.100", 4259840100),
        ("1.0", 65536),
        ("0.65535", 65535),
        ("65535.65535", 4294967295),
        ("65536.0", None),
        ("1.65536", None),
        ("4294967296", None),
        ("I", None),
        ("{", None),
        ("(65527)", None),
        ("1.2.3", None),
    ),
)
def test_parse_asn(value, expected):
    assert parse_asn(value) == expected


def test_parse_as_path_mixed():
    assert parse_as_path("1299 65000.100 13335 I") == [1299, 4259840100, 13335]
    assert parse_as_path(["174", 13335, "1.10"]) == [174, 13335, 65546]
    assert parse_as_path("") == []


def test_parse_as_path_confederation_and_sets():
    assert parse_as_path("(65527) 1299 13335 I") == [1299, 13335]
    assert parse_as_path("(65527 65528) 64500 ?") == [64500]
    # FRR and OpenBGPD print a confederation set in square brackets; Junos prints its
    # own local AS there. Neither is part of the received path.
    assert parse_as_path("[64500 64501] 1299 I") == [1299]
    assert parse_as_path("[65000] 1299 13335 I") == [1299, 13335]
    assert parse_as_path("(65527 [65528 65529]) 1299 I") == [1299]
    assert parse_as_path("1299 {64500,64501}") == [1299, 64500, 64501]


@pytest.mark.parametrize(
    "value,expected",
    (
        ("", []),
        ("65000 1.10", [65000, 65546]),
        ("200,100", [200, 100]),
        ("(65001 65002) 64500", [64500]),
        ("(65001 65002)", []),
        ("64500 {1 2}", [64500, 1, 2]),
        ("64500 {1,2}", [64500, 1, 2]),
        ("[65001 65002] 64500", [64500]),
        ("({65001 65002}) 64500", [64500]),
        (["65000", 13335], [65000, 13335]),
    ),
)
def test_parse_as_path_strict_accepts_segments(value, expected):
    assert parse_as_path(value, strict=True) == expected


@pytest.mark.parametrize(
    "value",
    (
        "64500 i",
        "64500 bogus",
        "(65001 bogus) 64500",
        "64500 {1 2",
        "64500 1 2}",
        "(65001 64500",
        "65001) 64500",
        "64500 65536.0",
        ["64500", "x"],
    ),
)
def test_parse_as_path_strict_rejects_unknown_tokens(value):
    with pytest.raises(ValueError):
        parse_as_path(value, strict=True)


def test_parse_as_path_list_has_no_segments():
    """A list is already split into ASNs, so delimiter items are not segments."""
    assert parse_as_path(["(", 1, ")", 2]) == [1, 2]
    with pytest.raises(ValueError):
        parse_as_path(["(", 1, ")", 2], strict=True)


@pytest.mark.parametrize(
    "value,expected",
    [
        ("65000 64999 {13335 64512} I", True),
        ("64500 {1,2}", True),
        ("65000 {64999 64998} 13335 {64512 64513} ?", True),
        ("(65001) 64500 {1.10 2}", True),
        # A set before the last segment leaves a single origin.
        ("65000 {64999 64998} 13335 I", False),
        ("65000 64999 13335 I", False),
        # Confederation segments are never the end of the path.
        ("64500 {1 2} (65001)", True),
        ("(65001 65002)", False),
        ("[65001 65002] 222", False),
        ("", False),
        ("Local", False),
        # A list has no segments.
        (["64500", "{1", "2}"], False),
        ([64500, 1, 2], False),
    ],
)
def test_as_path_ends_in_set(value, expected):
    """RFC 6811 section 2: a path that ends in an AS_SET has no single origin (#701)."""
    assert as_path_ends_in_set(value) is expected
