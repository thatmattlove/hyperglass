"""Test state hooks."""

# Standard Library
import typing as t

# Third Party
import pytest

if t.TYPE_CHECKING:
    # Project
    from hyperglass.state import HyperglassState

# Project
from hyperglass.models.ui import UIParameters
from hyperglass.models.directive import Directives
from hyperglass.models.config.params import Params
from hyperglass.models.config.devices import Devices

# Local
from ..hooks import use_state
from ..store import HyperglassState

STATE_ATTRS = (
    ("params", Params),
    ("devices", Devices),
    ("ui_params", UIParameters),
    ("directives", Directives),
    (None, HyperglassState),
)


@pytest.fixture
def devices():
    return [
        {
            "name": "test1",
            "address": "127.0.0.1",
            "credential": {"username": "", "password": ""},
            "platform": "juniper",
            "attrs": {"source4": "192.0.2.1", "source6": "2001:db8::1"},
            "directives": ["juniper_bgp_route"],
        }
    ]


@pytest.fixture
def directives():
    return [
        {
            "juniper_bgp_route": {
                "name": "BGP Route",
                "field": {"description": "test"},
            }
        }
    ]


@pytest.fixture
def state(
    seeded_state,
    directives: t.Sequence[t.Dict[str, t.Any]],
    devices: t.Sequence[t.Dict[str, t.Any]],
) -> "HyperglassState":
    """Test fixture to initialize Redis store."""
    return seeded_state(*devices, directives=directives)


def test_use_state_caching(state):
    first = None
    for attr, model in STATE_ATTRS:
        for i in range(0, 5):
            instance = use_state(attr)
            if i == 0:
                first = instance
            assert isinstance(instance, model), (
                f"{instance!r} is not an instance of '{model.__name__}'"
            )
            assert instance == first, f"{instance!r} is not equal to {first!r}"


def test_set_map_items_if_rejects_stale_generation(state):
    """Only the worker for the current cache generation may update query output."""
    cache = state.redis
    key = "query.test-generation"
    cache.set_map_item(key, "enrichment_generation", "current")
    cache.set_map_item(key, "output", {"value": "initial"})
    cache.expire(key, expire_in=60)
    initial_ttl = cache.instance.ttl(cache.key(key))

    assert cache.set_map_items_if(
        key,
        expected_item="enrichment_generation",
        expected_value="current",
        values={"output": {"value": "updated"}},
    )
    assert cache.get_map(key, "output") == {"value": "updated"}
    assert 0 < cache.instance.ttl(cache.key(key)) <= initial_ttl

    assert not cache.set_map_items_if(
        key,
        expected_item="enrichment_generation",
        expected_value="stale",
        values={"output": {"value": "stale"}},
    )
    assert cache.get_map(key, "output") == {"value": "updated"}
