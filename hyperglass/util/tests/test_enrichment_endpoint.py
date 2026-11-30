"""Tests for when `GET /api/query/{query_id}/enrichment` is registered."""

# Standard Library
import typing as t

# Third Party
import pytest
from litestar.testing import TestClient

# Project
from hyperglass.settings import Settings
from hyperglass.models.config.params import Params

PATH = "/api/query/hyperglass.query." + "0" * 64 + "/enrichment"


def build_client(monkeypatch, structured: t.Dict[str, t.Any]) -> TestClient:
    """Build an app from the given `structured` settings, with fully populated state.

    `hyperglass.api` reads state when it is imported, so it is imported here, after
    the autouse fixture in conftest.py has seeded the isolated store.
    """
    # Project
    from hyperglass.state import recovery, use_state

    monkeypatch.setattr(Settings, "disable_ui", True)
    state = use_state()

    def initialize():
        for key in recovery.REQUIRED_KEYS:
            state.cache.set(key, [] if key.startswith("plugins.") else None)
        state.cache.set("params", Params(structured=structured))

    monkeypatch.setattr(recovery, "_initialize", initialize)
    initialize()

    # Project
    from hyperglass.api import create_app

    return TestClient(app=create_app())


@pytest.mark.parametrize(
    "structured",
    (
        {},
        {"ip_enrichment": {"enrich_bgproute": True}},
        {"ip_enrichment": {"enrich_traceroute": True}, "enable_for_traceroute": False},
        {
            "ip_enrichment": {"enrich_bgproute": True, "mode": "async"},
            "enable_for_bgp_route": False,
        },
    ),
    ids=("default", "bgp-inline", "traceroute-opted-out", "bgp-async-opted-out"),
)
def test_not_registered_without_deferred_enrichment(monkeypatch, structured):
    with build_client(monkeypatch, structured) as client:
        assert client.get(PATH).status_code == 404


@pytest.mark.parametrize(
    "structured",
    (
        {"ip_enrichment": {"enrich_traceroute": True}},
        {"ip_enrichment": {"enrich_bgproute": True, "mode": "async"}},
    ),
    ids=("traceroute", "bgp-async"),
)
def test_registered_with_deferred_enrichment(monkeypatch, structured):
    with build_client(monkeypatch, structured) as client:
        response = client.get(PATH)
    assert response.status_code == 200
    assert response.json() == {"status": "not_found"}
