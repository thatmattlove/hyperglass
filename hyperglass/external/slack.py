"""Session handler for Slack API."""

# Standard Library
import typing as t

# Project
from hyperglass.models.webhook import Webhook

# Local
from ._hook import WebhookBase


class SlackHook(WebhookBase, name="Slack"):
    """Slack webhook session handler."""

    destination = "Slack"
    parse_response = False

    def _format(self: "SlackHook", payload: Webhook) -> t.Dict[str, t.Any]:
        return payload.slack()
