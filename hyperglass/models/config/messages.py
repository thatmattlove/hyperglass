"""Validate error message configuration variables."""

# Third Party
from pydantic import Field, ConfigDict

# Project
from hyperglass.log import log

# Local
from ..main import HyperglassModel

# Accepted so existing configs still load, but no code displays them. Removal is planned for 4.0.
DEPRECATED_MESSAGES = ("feature_not_enabled", "invalid_query", "invalid_field", "no_response")


class Messages(HyperglassModel):
    """Validation model for params.messages."""

    model_config = ConfigDict(
        title="Messages",
        description="Customize almost all user-facing UI & API messages.",
        json_schema_extra={"level": 2},
    )

    no_input: str = Field(
        "{field} must be specified.",
        title="No Input",
        description="Displayed when no a required field is not specified. `{field}` may be used to display the `display_name` of the field that was omitted.",
    )
    target_not_allowed: str = Field(
        "{target} is not allowed.",
        title="Target Not Allowed",
        description="Displayed when a query target is implicitly denied by a configured rule. `{target}` will be used to display the denied query target.",
    )
    feature_not_enabled: str = Field(
        "{feature} is not enabled.",
        title="Feature Not Enabled",
        description="Deprecated: accepted but not displayed, and removed in 4.0. Displayed when a query type is submitted that is not supported or disabled. The hyperglass UI performs validation of supported query types prior to submitting any requests, so this is primarily relevant to the hyperglass API. `{feature}` may be used to display the disabled feature.",
    )
    invalid_input: str = Field(
        "{target} is not valid.",
        title="Invalid Input",
        description="Displayed when a query target's value is invalid in relation to the corresponding query type. `{target}` may be used to display the invalid target.",
    )
    too_many_targets: str = Field(
        "A query can include at most {limit} targets.",
        title="Too Many Targets",
        description="Displayed when a query includes more targets than `max_targets` allows. `{limit}` is that number.",
    )
    invalid_query: str = Field(
        "{target} is not a valid {query_type} target.",
        title="Invalid Query",
        description="Deprecated: accepted but not displayed, and removed in 4.0. Displayed when a query target's value is invalid in relation to the corresponding query type. `{target}` and `{query_type}` may be used to display the invalid target and corresponding query type.",
    )
    invalid_field: str = Field(
        "{input} is an invalid {field}.",
        title="Invalid Field",
        description="Deprecated: accepted but not displayed, and removed in 4.0. Displayed when a query field contains an invalid or unsupported value. `{input}` and `{field}` may be used to display the invalid input value and corresponding field name.",
    )
    general: str = Field(
        "Something went wrong.",
        title="General Error",
        description="Displayed when generalized errors occur. Seeing this error message may indicate a bug in hyperglass, as most other errors produced are highly contextual. If you see this in the wild, try enabling [debug mode](/fixme) and review the logs to pinpoint the source of the error.",
    )
    not_found: str = Field(
        "{type} '{name}' not found.",
        title="Not Found",
        description="Displayed when an object property does not exist in the configuration. `{type}` corresponds to a user-friendly name of the object type (for example, 'Device'), `{name}` corresponds to the object name that was not found.",
    )
    request_timeout: str = Field(
        "Request timed out.",
        title="Request Timeout",
        description="Displayed when the [request_timeout](/fixme) time expires.",
    )
    connection_error: str = Field(
        "Error connecting to {device_name}: {error}",
        title="Displayed when hyperglass is unable to connect to a configured device. Usually, this indicates a configuration error. `{device_name}` and `{error}` may be used to display the device in question and the specific connection error.",
    )
    authentication_error: str = Field(
        "Authentication error occurred.",
        title="Authentication Error",
        description="Displayed when hyperglass is unable to authenticate to a configured device. Usually, this indicates a configuration error.",
    )
    device_command_error: str = Field(
        "The device rejected the query command.",
        title="Device Command Error",
        description="Displayed when the device rejects a command or its syntax.",
    )
    no_response: str = Field(
        "No response.",
        title="No Response",
        description="Deprecated: accepted but not displayed, and removed in 4.0. Displayed when hyperglass can connect to a device, but no output able to be read. Seeing this error may indicate a bug in hyperglas or one of its dependencies. If you see this in the wild, try enabling [debug mode](/fixme) and review the logs to pinpoint the source of the error.",
    )
    no_output: str = Field(
        "The query completed, but no matching results were found.",
        title="No Output",
        description="Displayed when hyperglass can connect to a device and execute a query, but the response is empty.",
    )
    rate_limited: str = Field(
        "Too many requests. Please try again later.",
        title="Rate Limited",
        description="Displayed when a client, or all clients together, sent more queries than [query_limit](/configuration/config/query-limit) allows.",
    )
    share_result_expired: str = Field(
        "This result is no longer cached. Run the query again to share it.",
        title="Share Result Expired",
        description="Returned with HTTP 404 when a [share](/configuration/config/share) is requested for a query result that is no longer in the cache.",
    )
    share_pending: str = Field(
        "This result is still being completed. Try again in a moment.",
        title="Share Pending",
        description="Returned with HTTP 409 when a [share](/configuration/config/share) is requested for a result whose enrichment is still running.",
    )
    share_not_allowed: str = Field(
        "This result can't be shared.",
        title="Share Not Allowed",
        description="Returned with HTTP 403 when a [share](/configuration/config/share) is requested for a result of a directive with `retain: false`.",
    )
    share_too_large: str = Field(
        "This result is too large to share.",
        title="Share Too Large",
        description="Returned with HTTP 413 when a [share](/configuration/config/share) would be larger than `share.max_size`.",
    )
    share_unavailable: str = Field(
        "Sharing is unavailable right now. Please try again later.",
        title="Share Unavailable",
        description="Returned with HTTP 503 when `share.max_entries` [shares](/configuration/config/share) exist, or when Redis is full (`maxmemory` with `noeviction`).",
    )
    share_not_found: str = Field(
        "This shared result does not exist or has expired.",
        title="Share Not Found",
        description="Returned with HTTP 404 when a [share](/configuration/config/share) does not exist, has expired or was deleted, or when a delete request has the wrong token.",
    )
    share_invalid_expiry: str = Field(
        "Choose one of the offered times to keep the shared result.",
        title="Share Invalid Expiry",
        description="Returned with HTTP 400 when a [share](/configuration/config/share) request's `expiresIn` is not one of `share.timeout_choices`.",
    )
    share_unsupported: str = Field(
        "This shared result was saved in a format this version can't show.",
        title="Share Unsupported",
        description="Returned with HTTP 422 when a [share](/configuration/config/share) was stored in a snapshot version this version of Hyperglass doesn't read.",
    )

    def warn_deprecated(self) -> "Messages":
        """Warn once per deprecated message the operator sets explicitly.

        Called from `Params` only. `UIParameters` revalidates messages from a full
        dump, which marks every key as set, so a model validator here would warn
        for keys the operator never wrote.
        """
        for key in DEPRECATED_MESSAGES:
            if key in self.model_fields_set:
                log.bind(key=f"messages.{key}").warning(
                    "Deprecated config key 'messages.{}' is ignored and will be removed in 4.0", key
                )
        return self

    def has(self, attr: str) -> bool:
        """Determine if message type exists in Messages model."""
        return attr in self.model_dump().keys()

    def __getitem__(self, attr: str) -> str:
        """Make messages subscriptable."""

        if not self.has(attr):
            raise KeyError(f"'{attr}' does not exist on Messages model")
        return getattr(self, attr)
