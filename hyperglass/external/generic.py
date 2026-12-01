"""Session handler for Generic HTTP API endpoint."""

# Standard Library
import typing as t

# Project
from hyperglass.models.webhook import Webhook

# Local
from ._hook import WebhookBase


class GenericHook(WebhookBase, name="Generic"):
    """Generic HTTP webhook session handler."""

    destination = "Generic HTTP"

    def _format(self: "GenericHook", payload: Webhook) -> t.Dict[str, t.Any]:
        return payload.export_dict()
