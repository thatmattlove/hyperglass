"""Session handler for Microsoft Teams API."""

# Standard Library
import typing as t

# Project
from hyperglass.models.webhook import Webhook

# Local
from ._hook import WebhookBase


class MSTeams(WebhookBase, name="MSTeams"):
    """MS Teams webhook session handler."""

    destination = "MS Teams"
    parse_response = False

    def _format(self: "MSTeams", payload: Webhook) -> t.Dict[str, t.Any]:
        return payload.msteams()
