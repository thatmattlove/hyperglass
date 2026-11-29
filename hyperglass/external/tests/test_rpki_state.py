"""`rpki_state` and `rpki_states` share one implementation and one RPKI state encoding (#639)."""

# Standard Library
import pickle
from unittest.mock import Mock

# Third Party
import pytest

# Project
from hyperglass.state import use_state
from hyperglass.external import rpki
from hyperglass.constants import RPKIState

PAIRS = [
    ("1.1.1.0/24", 13335),
    ("103.21.244.0/24", "13335"),
    ("2606:4700::/32", 13335),
    ("2001:db8::/32", "64496"),
]


def test_state_values_are_stable():
    """The integers are serialized to the API and UI and cached in Redis."""
    assert {state.name: int(state) for state in RPKIState} == {
        "INVALID": 0,
        "VALID": 1,
        "UNKNOWN": 2,
        "UNVERIFIED": 3,
    }


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("invalid", RPKIState.INVALID),
        ("Valid", RPKIState.VALID),
        ("not-found", RPKIState.UNKNOWN),
        ("NotFound", RPKIState.UNKNOWN),
        ("unknown", RPKIState.UNKNOWN),
        ("something-else", RPKIState.UNVERIFIED),
    ],
)
def test_normalize_state(raw, expected):
    assert rpki._normalize_state(raw) is expected


@pytest.fixture
def cloudflare(monkeypatch):
    """Answer Cloudflare queries from a per-prefix table without opening sockets."""
    answers = {
        "1.1.1.0/24": "valid",
        "103.21.244.0/24": "invalid",
        "2606:4700::/32": "valid",
        "2001:db8::/32": "NotFound",
    }

    def post(_self, _path, data):
        prefix = data["query"].split('prefix: "')[1].split('"')[0]
        if prefix not in answers:
            raise RuntimeError("timed out")
        return {"data": {"validation": {"state": answers[prefix]}}}

    monkeypatch.setattr(rpki.BaseExternal, "_test", Mock(return_value=True))
    monkeypatch.setattr(rpki.BaseExternal, "_post", post)
    return answers


def test_single_and_batch_agree(cloudflare):
    pairs = PAIRS + [("2001:db8:1::/48", 64496)]  # The last lookup fails.
    batch = rpki.rpki_states(pairs)
    use_state("cache").delete(rpki.CACHE_KEY)
    for prefix, asn in pairs:
        assert rpki.rpki_state(prefix, asn) == batch[(str(prefix), str(asn))]
    assert list(batch.values()) == [
        RPKIState.VALID,
        RPKIState.INVALID,
        RPKIState.VALID,
        RPKIState.UNKNOWN,
        RPKIState.UNVERIFIED,
    ]


def test_single_delegates_to_batch(monkeypatch):
    batch = Mock(return_value={("2001:db8::/32", "64496"): RPKIState.VALID})
    monkeypatch.setattr(rpki, "rpki_states", batch)
    state = rpki.rpki_state("2001:db8::/32", 64496, "routinator", "https://r.test")
    assert state is RPKIState.VALID
    batch.assert_called_once_with(
        [("2001:db8::/32", 64496)], backend="routinator", rpki_server_url="https://r.test"
    )


def test_states_are_enum_members_and_cache_holds_plain_ints(cloudflare):
    first = rpki.rpki_states(PAIRS)
    cached = rpki.rpki_states(PAIRS)
    assert first == cached
    assert all(type(state) is RPKIState for state in [*first.values(), *cached.values()])
    cache = use_state("cache")
    raw = cache.instance.hgetall(cache.key(rpki.CACHE_KEY))
    assert {type(pickle.loads(value)) for value in raw.values()} == {int}  # noqa: S301


@pytest.mark.parametrize("call", ["single", "batch"])
def test_unknown_backend_raises_before_any_lookup(monkeypatch, call):
    """Config only allows known backends, so anything else is a programming error."""
    post = Mock()
    get = Mock()
    monkeypatch.setattr(rpki.BaseExternal, "_post", post)
    monkeypatch.setattr(rpki.httpx, "get", get)
    monkeypatch.setattr(rpki.httpx, "Client", Mock(side_effect=AssertionError("HTTP client")))
    with pytest.raises(ValueError, match="Unknown RPKI backend: bogus"):
        if call == "single":
            rpki.rpki_state("2001:db8::/32", 64496, backend="bogus")
        else:
            rpki.rpki_states([("2001:db8::/32", 64496)], backend="bogus")
    post.assert_not_called()
    get.assert_not_called()
