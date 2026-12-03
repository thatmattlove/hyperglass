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
from hyperglass.models.data import bgp_route
from hyperglass.models.config.params import Params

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
    cache = use_state("cache")
    cache.delete(rpki.CACHE_KEY)
    assert cache.instance.hgetall(cache.key(rpki.CACHE_KEY)) == {}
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
    monkeypatch.setattr(rpki.BaseExternal, "_post", post)
    monkeypatch.setattr(rpki.httpx, "Client", Mock(side_effect=AssertionError("HTTP client")))
    with pytest.raises(ValueError, match="Unknown RPKI backend: bogus"):
        if call == "single":
            rpki.rpki_state("2001:db8::/32", 64496, backend="bogus")
        else:
            rpki.rpki_states([("2001:db8::/32", 64496)], backend="bogus")
    post.assert_not_called()


def _seed(prefix, asn, raw):
    cache = use_state("cache")
    item = rpki._cache_item(prefix, asn, "cloudflare", "")
    cache.instance.hset(cache.key(rpki.CACHE_KEY), item, raw)
    return cache, item


def test_cached_plain_int_is_read_as_enum(monkeypatch):
    """Entries written before RPKIState existed hold a pickled int."""
    post = Mock(side_effect=AssertionError("cache miss"))
    monkeypatch.setattr(rpki.BaseExternal, "_post", post)
    _seed("2001:db8::/32", 64496, pickle.dumps(1))
    assert rpki.rpki_state("2001:db8::/32", 64496) is RPKIState.VALID


@pytest.mark.parametrize(
    "raw",
    [
        pytest.param(pickle.dumps(7), id="out-of-range"),
        pytest.param(pickle.dumps("valid"), id="not-an-int"),
        pytest.param(b"not a pickle", id="unpicklable"),
    ],
)
def test_bad_cached_value_is_looked_up_again(cloudflare, raw):
    cache, item = _seed("2606:4700::/32", 13335, raw)
    assert rpki.rpki_state("2606:4700::/32", 13335) is RPKIState.VALID
    stored = cache.instance.hget(cache.key(rpki.CACHE_KEY), item)
    assert pickle.loads(stored) == 1  # noqa: S301


@pytest.mark.parametrize(
    ("prefix", "as_path", "expected"),
    [
        pytest.param("2606:4700::/32", [64500, 13335], 1, id="ipv6-lookup"),
        pytest.param("1.1.1.0/24", [64500, 13335], 1, id="ipv4-lookup"),
        pytest.param("2606:4700::/32", [], 3, id="internal-route"),
        pytest.param("not-a-prefix", [64500], 3, id="bad-prefix"),
    ],
)
def test_standalone_route_holds_a_plain_int(monkeypatch, cloudflare, prefix, as_path, expected):
    """An after-validator's return value is not coerced again, so it must be an int."""
    params = Params()
    params.structured.rpki.mode = "external"
    monkeypatch.setattr(bgp_route, "use_state", lambda _: params)
    route = bgp_route.BGPRoute(
        prefix=prefix,
        active=True,
        age=0,
        weight=0,
        med=0,
        local_preference=100,
        as_path=as_path,
        communities=[],
        next_hop="2001:db8::1",
        source_as=64500,
        source_rid="192.0.2.1",
        peer_rid="192.0.2.1",
        rpki_state=0,
    )
    assert route.rpki_state == expected
    assert type(route.rpki_state) is int


def _as_set_route(prefix: str, rpki_state: int = 3) -> dict:
    return {
        "prefix": prefix,
        "active": True,
        "age": 0,
        "weight": 0,
        "med": 0,
        "local_preference": 100,
        "as_path": [65000, 64999, 13335, 64512],
        "as_set_origin": True,
        "communities": [],
        "next_hop": "192.0.2.1",
        "source_as": 0,
        "source_rid": "192.0.2.1",
        "peer_rid": "192.0.2.1",
        "rpki_state": rpki_state,
    }


# A route whose AS path ends in an AS_SET has the origin NONE, which matches no VRP
# (RFC 6811 section 2): Invalid when a VRP covers the prefix, else NotFound (#701).
AS_SET_CASES = [
    # A VRP covers the prefix; the lookup with AS 0 matches an AS 0 VRP only.
    pytest.param("1.1.1.0/24", RPKIState.INVALID, id="covered-match"),
    pytest.param("103.21.244.0/24", RPKIState.INVALID, id="covered-no-match"),
    pytest.param("8.8.8.0/24", RPKIState.UNKNOWN, id="not-covered"),
]


def _queried_asns(cloudflare_post: Mock) -> set:
    return {
        call.kwargs["data"]["query"].split("asn: ")[1].split(")")[0]
        for call in cloudflare_post.call_args_list
    }


@pytest.fixture
def cloudflare_post(monkeypatch, cloudflare):
    """Record the Cloudflare queries the `cloudflare` fixture answers."""
    cloudflare["8.8.8.0/24"] = "NotFound"
    post = Mock(wraps=rpki.BaseExternal._post)
    monkeypatch.setattr(
        rpki.BaseExternal, "_post", lambda self, path, data: post(self, path, data=data)
    )
    return post


@pytest.mark.parametrize(("prefix", "expected"), AS_SET_CASES)
def test_standalone_as_set_route_is_never_valid(monkeypatch, cloudflare_post, prefix, expected):
    params = Params()
    params.structured.rpki.mode = "external"
    monkeypatch.setattr(bgp_route, "use_state", lambda _: params)
    route = bgp_route.BGPRoute(**_as_set_route(prefix))
    assert route.rpki_state == expected
    assert type(route.rpki_state) is int
    # The last member of the set is never validated as the origin.
    assert _queried_asns(cloudflare_post) == {"0"}


def test_as_set_routes_in_a_table_are_never_valid(monkeypatch, cloudflare_post):
    params = Params()
    params.structured.rpki.mode = "external"
    monkeypatch.setattr(bgp_route, "use_state", lambda _: params)
    routes = [_as_set_route(case.values[0]) for case in AS_SET_CASES]
    table = bgp_route.BGPRouteTable(vrf="default", routes=routes, winning_weight="low")
    states = {route.prefix: route.rpki_state for route in table.routes}
    assert states == {case.values[0]: case.values[1] for case in AS_SET_CASES}
    assert _queried_asns(cloudflare_post) == {"0"}


def test_as_set_route_in_router_mode_keeps_the_device_state(monkeypatch):
    params = Params()
    params.structured.rpki.mode = "router"
    monkeypatch.setattr(bgp_route, "use_state", lambda _: params)
    route = bgp_route.BGPRoute(**_as_set_route("1.1.1.0/24", rpki_state=RPKIState.INVALID))
    assert route.rpki_state == RPKIState.INVALID
