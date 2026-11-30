"""Test RPKI data fetching."""

# Third Party
import pytest

# Project
from hyperglass.constants import RPKIState

# Local
from ..rpki import rpki_state

TEST_STATES = (
    ("103.21.244.0/24", 13335, RPKIState.INVALID),
    ("1.1.1.0/24", 13335, RPKIState.VALID),
    ("192.0.2.0/24", 65000, RPKIState.UNKNOWN),
)


@pytest.mark.dependency()
def test_rpki():
    for prefix, asn, expected in TEST_STATES:
        result = rpki_state(prefix, asn)
        assert result == expected, (
            f"RPKI State for '{prefix}' via AS{asn} is {result!r} instead of {expected!r}"
        )
