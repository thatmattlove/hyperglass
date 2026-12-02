"""Shared session handler for webhook providers."""

# Standard Library
import typing as t
from urllib.parse import parse_qsl

# Project
from hyperglass.log import log
from hyperglass.models.webhook import Webhook

# Local
from ._base import BaseExternal

if t.TYPE_CHECKING:
    # Project
    from hyperglass.models.config.logging import Http


class WebhookBase(BaseExternal, name="WebhookBase"):
    """Apply the `logging.http` settings to a webhook session.

    A provider sets `destination`, `parse_response` and `_format`.
    """

    destination: t.ClassVar[str] = "Webhook"
    parse_response: t.ClassVar[bool] = True

    def __init__(self: "WebhookBase", config: "Http") -> None:
        """Initialize the session from the scheme, host and port of `logging.http.host`."""
        super().__init__(
            base_url=f"{config.host.scheme}://{config.host.host}:{config.host.port}",
            config=config,
            verify_ssl=config.verify_ssl,
            timeout=config.timeout,
            parse=self.parse_response,
            auth=config.request_auth(),
        )

    def _format(self: "WebhookBase", payload: Webhook) -> t.Dict[str, t.Any]:
        """Render the webhook payload in the provider's format."""
        raise NotImplementedError

    def _request_params(self: "WebhookBase") -> t.Dict[str, str]:
        """Merge the query string of `logging.http.host` with `logging.http.params`.

        Teams Workflows URLs carry their signature in the query string, so it must be kept.
        """
        params = dict(parse_qsl(self.config.host.query or "", keep_blank_values=True))
        params.update(self.config.params)
        return params

    async def send(self: "WebhookBase", query: t.Dict[str, t.Any]) -> t.Any:
        """POST a webhook for a query with the configured headers and URL parameters."""
        payload = Webhook(**query)
        log.bind(destination=self.destination, host=self.config.host.host, payload=payload).debug(
            "Sending request"
        )
        return await self._apost(
            endpoint=self.config.host.path or "",
            headers=self.config.request_headers(),
            params=self._request_params(),
            data=self._format(payload),
        )
