"""Test Redis key names."""

# Standard Library
import re

# Third Party
import pytest
from pydantic import ValidationError

# Project
from hyperglass.models.share import ShareRequest

# Local
from .. import keys
from ..redis import RedisManager
from ..recovery import LOCK_KEY, REQUIRED_KEYS

DIGEST = "0" * 64


@pytest.fixture
def manager() -> RedisManager:
    return RedisManager(instance=None, namespace="hyperglass.state")


@pytest.mark.parametrize(
    ("name", "stored"),
    (
        (keys.PARAMS, "hyperglass.state.params"),
        (keys.DIRECTIVES, "hyperglass.state.directives"),
        (keys.DEVICES, "hyperglass.state.devices"),
        (keys.UI_PARAMS, "hyperglass.state.ui_params"),
        (keys.GENERATION, "hyperglass.state.generation"),
        (keys.plugins("input"), "hyperglass.state.plugins.input"),
        (keys.plugins("output"), "hyperglass.state.plugins.output"),
        (keys.PLUGINS_READY, "hyperglass.state.plugins.ready"),
        (keys.REBUILD_LOCK, "hyperglass.state.rebuild.lock"),
        (keys.query(DIGEST), f"hyperglass.state.query.{DIGEST}"),
    ),
)
def test_stored_key_names(manager, name, stored):
    """The stored names stay those written before the names were defined in one place."""
    assert manager.key(name) == stored


@pytest.mark.parametrize(
    ("name", "tuple_form"),
    (
        (keys.PLUGINS_READY, ("plugins", "ready")),
        (keys.plugins("input"), ("plugins", "input")),
        (keys.plugins("output"), ("plugins", "output")),
        (keys.REBUILD_LOCK, ("rebuild", "lock")),
    ),
)
def test_dotted_and_tuple_spellings_match(manager, name, tuple_form):
    assert manager.key(name) == manager.key(tuple_form)


def test_recovery_uses_the_named_keys():
    assert REQUIRED_KEYS == (
        keys.PARAMS,
        keys.DIRECTIVES,
        keys.DEVICES,
        keys.UI_PARAMS,
        keys.GENERATION,
        keys.plugins("input"),
        keys.plugins("output"),
        keys.PLUGINS_READY,
    )
    assert LOCK_KEY == keys.REBUILD_LOCK


def test_query_id_pattern_matches_query_key():
    assert re.fullmatch(keys.QUERY_ID_PATTERN, keys.query(DIGEST))
    assert not re.fullmatch(keys.QUERY_ID_PATTERN, keys.query("not-a-digest"))
    assert ShareRequest(queryId=keys.query(DIGEST)).query_id == keys.query(DIGEST)
    with pytest.raises(ValidationError):
        ShareRequest(queryId=f"x{keys.query(DIGEST)}")
