"""RPKI backend selection must survive a warm cache (#22)."""

# Standard Library
from unittest.mock import Mock

# Project
from hyperglass.external import rpki


def test_cache_separates_routinator_servers_and_cloudflare(monkeypatch):
    post = Mock(return_value={"data": {"validation": {"state": "valid"}}})
    monkeypatch.setattr(rpki.BaseExternal, "_test", Mock(return_value=True))
    monkeypatch.setattr(rpki.BaseExternal, "_post", post)
    responses = [
        Mock(json=lambda: {"validated_route": {"validity": {"state": "invalid"}}}),
        Mock(json=lambda: {"validated_route": {"validity": {"state": "not-found"}}}),
    ]
    get = Mock(side_effect=responses)
    client = Mock(get=get)
    client.__enter__ = Mock(return_value=client)
    client.__exit__ = Mock(return_value=False)
    monkeypatch.setattr(rpki.httpx, "Client", Mock(return_value=client))
    assert rpki.rpki_state("1.1.1.0/24", 13335, "cloudflare") == 1
    assert rpki.rpki_state("1.1.1.0/24", 13335, "routinator", "https://one.test") == 0
    assert rpki.rpki_state("1.1.1.0/24", 13335, "routinator", "https://two.test") == 2
    assert rpki.rpki_state("1.1.1.0/24", 13335, "routinator", "https://one.test/") == 0
    assert rpki.rpki_state("1.1.1.0/24", 13335, "cloudflare") == 1
    assert post.call_count == 1
    assert get.call_count == 2
