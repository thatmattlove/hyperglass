"""User-facing/Public exceptions."""

# Standard Library
from typing import TYPE_CHECKING, Any, Dict, Optional

# Local
from ._common import PublicHyperglassError

if TYPE_CHECKING:
    # Project
    from hyperglass.models.api.query import Query
    from hyperglass.models.config.devices import Device


def _strip_device_settings(error: str) -> str:
    """Remove the netmiko "Device settings:" line, which contains the device IP and port."""
    if "Device settings:" not in error:
        return error
    lines = error.split("\n")
    return "\n".join(
        line for line in lines if not line.strip().startswith("Device settings:")
    ).strip()


class ScrapeError(
    PublicHyperglassError,
    template="connection_error",
    level="danger",
):
    """Raised when an SSH driver error occurs."""

    def __init__(self, *, error: BaseException, device: "Device"):
        """Initialize parent error with sanitized error message."""
        error_str = _strip_device_settings(str(error))

        # If the error is empty after sanitization, provide a generic message
        if not error_str or error_str.isspace():
            error_str = "Connection error occurred"

        super().__init__(
            error=error_str, device=device.name, device_name=device.name, proxy=device.proxy
        )


class AuthError(PublicHyperglassError, template="authentication_error", level="danger"):
    """Raised when authentication to a device fails."""

    def __init__(self, *, error: BaseException, device: "Device"):
        """Initialize parent error with sanitized error message."""
        error_str = _strip_device_settings(str(error))

        # If the error is empty after sanitization, provide a generic message
        if not error_str or error_str.isspace():
            error_str = "Authentication failed"

        super().__init__(
            error=error_str, device=device.name, device_name=device.name, proxy=device.proxy
        )


class RestError(PublicHyperglassError, template="connection_error", level="danger"):
    """Raised upon a rest API client error."""

    def __init__(self, *, error: BaseException, device: "Device"):
        """Initialize parent error with sanitized error message."""
        error_str = _strip_device_settings(str(error))

        # If the error is empty after sanitization, provide a generic message
        if not error_str or error_str.isspace():
            error_str = "REST API connection error"

        super().__init__(error=error_str, device=device.name, device_name=device.name)


class DeviceTimeout(PublicHyperglassError, template="request_timeout", level="danger"):
    """Raised when the connection to a device times out."""

    def __init__(self, *, error: BaseException, device: "Device"):
        """Initialize parent error with sanitized error message."""
        error_str = _strip_device_settings(str(error))

        # If the error is empty after sanitization, provide a generic message
        if not error_str or error_str.isspace():
            error_str = "Connection timed out"

        super().__init__(
            error=error_str, device=device.name, device_name=device.name, proxy=device.proxy
        )


class NotFound(PublicHyperglassError, template="not_found"):
    """Raised when an object is not found."""

    def __init__(self, type: str, name: str, **kwargs: Dict[str, str]) -> None:
        """Initialize parent error."""
        super().__init__(type=type, name=name, **kwargs)


class QueryLocationNotFound(NotFound):
    """Raised when a query location is not found."""

    def __init__(self, location: Any, **kwargs: Dict[str, Any]) -> None:
        """Initialize a NotFound error for a query location."""
        # Project
        from hyperglass.state import use_state

        (text := use_state("params").web.text)

        super().__init__(type=text.query_location, name=str(location), **kwargs)


class QueryTypeNotFound(NotFound):
    """Raised when a query type is not found."""

    def __init__(self, query_type: Any, **kwargs: Dict[str, Any]) -> None:
        """Initialize a NotFound error for a query type."""
        # Project
        from hyperglass.state import use_state

        (text := use_state("params").web.text)
        super().__init__(type=text.query_type, name=str(query_type), **kwargs)


class DeviceNotFound(NotFound):
    """Raised when a device requested by ID does not exist."""

    def __init__(self, device_id: str, **kwargs: Dict[str, Any]) -> None:
        """Initialize a NotFound error for a device, which the UI calls a location."""
        # Project
        from hyperglass.state import use_state

        (text := use_state("params").web.text)
        super().__init__(type=text.query_location, name=device_id, **kwargs)

    @property
    def status_code(self) -> int:
        """Return HTTP 404, Not Found."""
        return 404


class TooManyTargets(PublicHyperglassError, template="too_many_targets"):
    """Raised when a query includes more targets than `max_targets`."""

    def __init__(self, *, limit: int) -> None:
        """Name the configured limit in the message."""
        super().__init__(limit=limit)


class InputInvalid(PublicHyperglassError, template="invalid_input"):
    """Raised when input validation fails."""

    def __init__(
        self, *, error: Optional[Any] = None, target: str, **kwargs: Dict[str, Any]
    ) -> None:
        """Initialize parent error."""

        kwargs = {"target": target, "error": str(error), **kwargs}

        super().__init__(**kwargs)


class InputNotAllowed(PublicHyperglassError, template="target_not_allowed"):
    """Raised when input validation fails due to a configured check."""

    def __init__(
        self, *, error: Optional[str] = None, query: "Query", **kwargs: Dict[str, Any]
    ) -> None:
        """Initialize parent error."""

        kwargs = {
            "query_type": query.query_type,
            "target": query.query_target,
            "error": str(error),
            **kwargs,
        }

        super().__init__(**kwargs)


class ResponseEmpty(PublicHyperglassError, template="no_output"):
    """Raised when hyperglass can connect to the device but the response is empty."""

    def __init__(
        self, *, error: Optional[str] = None, query: "Query", **kwargs: Dict[str, Any]
    ) -> None:
        """Initialize parent error."""

        kwargs = {
            "query_type": query.query_type,
            "target": query.query_target,
            "error": str(error),
            **kwargs,
        }

        super().__init__(**kwargs)


class DeviceCommandError(PublicHyperglassError, template="device_command_error"):
    """Raised when a device rejects a query command."""


class RateLimited(PublicHyperglassError, template="rate_limited", level="warning"):
    """Raised when a client, or all clients together, are over a request quota."""

    def __init__(self, *, retry_after: int) -> None:
        """Initialize parent error with the seconds to wait before retrying."""
        self._retry_after = retry_after
        super().__init__()

    @property
    def status_code(self) -> int:
        """Return HTTP 429, Too Many Requests."""
        return 429

    @property
    def headers(self) -> Dict[str, str]:
        """Tell the client when the quota is renewed."""
        return {"Retry-After": str(self._retry_after)}


class ShareError(PublicHyperglassError):
    """Base class of the errors the share routes return (#559).

    Share responses must not be stored by a browser or a proxy, errors included: a
    later request for the same share can have another answer.
    """

    _status_code = 400

    @property
    def status_code(self) -> int:
        """Return the HTTP status of this error."""
        return self._status_code

    @property
    def headers(self) -> Dict[str, str]:
        """Keep the response out of caches."""
        return {"Cache-Control": "no-store"}


class ShareResultExpired(ShareError, template="share_result_expired", level="warning"):
    """Raised when the query result to share is no longer cached."""

    _status_code = 404


class SharePending(ShareError, template="share_pending", level="warning"):
    """Raised when the query result to share is still being enriched."""

    _status_code = 409


class ShareNotAllowed(ShareError, template="share_not_allowed", level="warning"):
    """Raised when the query result to share comes from a directive with `retain: false`."""

    _status_code = 403


class ShareTooLarge(ShareError, template="share_too_large", level="warning"):
    """Raised when a snapshot would be larger than `share.max_size`."""

    _status_code = 413


class ShareUnavailable(ShareError, template="share_unavailable", level="danger"):
    """Raised when `share.max_entries` shares exist."""

    _status_code = 503


class ShareNotFound(ShareError, template="share_not_found", level="warning"):
    """Raised for a missing, expired, deleted, invalid or hidden share, or a wrong token."""

    _status_code = 404


class ShareInvalidExpiry(ShareError, template="share_invalid_expiry", level="warning"):
    """Raised when a share request asks for a time that is not offered."""

    _status_code = 400


class ShareUnsupported(ShareError, template="share_unsupported", level="warning"):
    """Raised for a share stored in a snapshot version this version can't read."""

    _status_code = 422
