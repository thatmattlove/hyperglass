"""Check the requests the shared HTTP verb methods send, with a mocked HTTP transport."""

# Standard Library
import json
import asyncio
import inspect

# Third Party
import httpx
import pytest

# Project
from hyperglass.constants import __version__
from hyperglass.exceptions.private import ExternalError
from hyperglass.models.config.logging import Http

# Local
from .. import _base
from ..webhooks import Webhook
from ..http_client import HTTPClient

VERBS = ("get", "post", "put", "delete", "patch", "head")


@pytest.fixture
def transport(monkeypatch):
    """Route the sync and async clients through one mock transport and record the requests."""
    state = {"requests": [], "status": 200, "error": None}
    real_client, real_async_client = httpx.Client, httpx.AsyncClient

    def handler(request: httpx.Request) -> httpx.Response:
        state["requests"].append(request)
        if state["error"] is not None:
            raise state["error"]
        return httpx.Response(state["status"], json={"ok": True})

    def client(**kwargs):
        return real_client(transport=httpx.MockTransport(handler), **kwargs)

    def async_client(**kwargs):
        return real_async_client(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(_base.httpx, "Client", client)
    monkeypatch.setattr(_base.httpx, "AsyncClient", async_client)
    return state


def _call(client: HTTPClient, verb: str, is_async: bool, *args, **kwargs):
    if is_async:

        async def run():
            return await getattr(client, f"a{verb}")(*args, **kwargs)

        return asyncio.run(run())
    return getattr(client, verb)(*args, **kwargs)


@pytest.mark.parametrize("is_async", (False, True))
@pytest.mark.parametrize("verb", VERBS)
def test_verb_sends_method_headers_params_and_body(transport, verb, is_async):
    client = HTTPClient(base_url="https://api.example.net/")
    response = _call(
        client,
        verb,
        is_async,
        "/v1/items/",
        headers={"x-custom": "one"},
        params={"a": 1, "b": None},
        data={"key": "value"},
    )

    request = transport["requests"][0]
    assert request.method == verb.upper()
    assert str(request.url) == "https://api.example.net/v1/items?a=1"
    assert request.headers["user-agent"] == f"hyperglass/{__version__}"
    assert request.headers["x-custom"] == "one"
    assert json.loads(request.content) == {"key": "value"}
    assert isinstance(response, httpx.Response)


@pytest.mark.parametrize("is_async", (False, True))
def test_positional_arguments_keep_their_order(transport, is_async):
    client = HTTPClient(base_url="https://api.example.net")
    _call(client, "post", is_async, "/x", {"x-custom": "one"}, {"a": "1"}, {"k": "v"}, 3)

    request = transport["requests"][0]
    assert request.headers["x-custom"] == "one"
    assert request.url.params["a"] == "1"
    assert json.loads(request.content) == {"k": "v"}
    assert request.extensions["timeout"]["read"] == 3


@pytest.mark.parametrize("is_async", (False, True))
def test_error_status_raises_external_error(transport, is_async):
    transport["status"] = 503
    client = HTTPClient(base_url="https://api.example.net")
    with pytest.raises(ExternalError) as exc_info:
        _call(client, "get", is_async, "/x")
    assert "SERVICE UNAVAILABLE" in str(exc_info.value)


@pytest.mark.parametrize("is_async", (False, True))
def test_transport_error_raises_external_error(transport, is_async):
    transport["error"] = httpx.ConnectError("refused")
    client = HTTPClient(base_url="https://api.example.net")
    with pytest.raises(ExternalError):
        _call(client, "get", is_async, "/x")


@pytest.mark.parametrize("is_async", (False, True))
def test_unsupported_method_raises_external_error(transport, is_async):
    client = HTTPClient(base_url="https://api.example.net")
    request = client._arequest if is_async else client._request
    with pytest.raises(ExternalError):
        result = request("TRACE", "/x")
        if is_async:
            asyncio.run(result)
    assert transport["requests"] == []


@pytest.mark.parametrize(
    ("provider", "parse"), (("generic", True), ("msteams", False), ("slack", False))
)
def test_webhook_provider_parse_setting(provider, parse):
    hook = Webhook(Http(provider=provider, host="https://hooks.example.net/hook"))
    assert hook.parse is parse


P = inspect.Parameter


@pytest.mark.parametrize("verb", (*VERBS, *(f"a{v}" for v in VERBS)))
def test_verb_signature_and_docstring(verb):
    method = getattr(HTTPClient, verb)
    params = [(p.name, p.kind, p.default) for p in inspect.signature(method).parameters.values()]
    assert params == [
        ("self", P.POSITIONAL_OR_KEYWORD, P.empty),
        ("endpoint", P.POSITIONAL_OR_KEYWORD, P.empty),
        ("headers", P.POSITIONAL_OR_KEYWORD, None),
        ("params", P.POSITIONAL_OR_KEYWORD, None),
        ("data", P.POSITIONAL_OR_KEYWORD, None),
        ("timeout", P.POSITIONAL_OR_KEYWORD, None),
    ]
    assert method.__doc__
    assert inspect.iscoroutinefunction(method) is verb.startswith("a")


def test_request_arguments_after_endpoint_are_keyword_only():
    for request in (HTTPClient._request, HTTPClient._arequest):
        kinds = {p.name: p.kind for p in inspect.signature(request).parameters.values()}
        assert kinds["method"] == kinds["endpoint"] == P.POSITIONAL_OR_KEYWORD
        assert all(
            kind == P.KEYWORD_ONLY
            for name, kind in kinds.items()
            if name not in ("self", "method", "endpoint")
        )


class _Override(HTTPClient):
    def _request(self, method, endpoint, **kwargs):
        return ("sync", method, endpoint, kwargs)

    async def _arequest(self, method, endpoint, **kwargs):
        return ("async", method, endpoint, kwargs)


@pytest.mark.parametrize("is_async", (False, True))
def test_subclass_request_override_is_used(transport, is_async):
    client = _Override(base_url="https://api.example.net")
    result = _call(client, "get", is_async, "/x", params={"a": "1"})

    assert result[:3] == ("async" if is_async else "sync", "GET", "/x")
    assert result[3]["params"] == {"a": "1"}
    assert transport["requests"] == []
