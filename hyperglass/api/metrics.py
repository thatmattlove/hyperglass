"""Prometheus metrics.

Label values are restricted to validated identifiers (device and directive
IDs) and exception class names, never raw request input, so a client cannot
inflate label cardinality by submitting arbitrary locations or query types.
"""

# Standard Library
import re
import typing as t
import functools

# Third Party
from litestar import Request
from redis.exceptions import TimeoutError as RedisTimeoutError
from redis.exceptions import ConnectionError as RedisConnectionError
from prometheus_client import Gauge, Counter, Histogram
from litestar.exceptions import HTTPException
from litestar.plugins.prometheus import PrometheusConfig, PrometheusController

# Project
from hyperglass.log import log
from hyperglass.constants import __version__
from hyperglass.exceptions import HyperglassError

# Local
from .middleware import skip_state_recovery

if t.TYPE_CHECKING:
    # Project
    from hyperglass.models.api import Query
    from hyperglass.models.config.metrics import Metrics

__all__ = (
    "QUERY_METRICS_OPT",
    "UNKNOWN",
    "create_metrics",
    "error_reason",
    "record_query_cache",
    "record_query_duration",
    "record_query_error",
    "record_query_success",
    "record_share",
    "record_structured_fallback",
    "set_query_labels",
)

# Redis being unreachable is temporary, so `unavailable_handler` answers these with 503
# and they are counted as `service_unavailable`. Other Redis errors, such as a command
# error, are bugs: they stay 500 and `internal_error`.
REDIS_UNAVAILABLE = (RedisConnectionError, RedisTimeoutError)

# Route handler `opt` key marking a handler whose failures count as query errors.
QUERY_METRICS_OPT = "query_metrics"

# Key under `request.state` holding the labels of the query being handled.
_QUERY_LABELS_KEY = "hyperglass_query_labels"

# Key under `request.state` set once a request's failure has been recorded.
_QUERY_ERROR_RECORDED_KEY = "hyperglass_query_error_recorded"

# Label value for failures raised before the query is validated, when the
# device and query type are not yet known (or not trusted).
UNKNOWN = "unknown"

# Device queries routinely take several seconds, so the default
# prometheus_client buckets (which top out at 10s) are too coarse.
_QUERY_DURATION_BUCKETS = (0.25, 0.5, 1, 2, 3, 5, 7.5, 10, 15, 20, 30, 45, 60, 90)

QUERIES = Counter(
    "hyperglass_queries",
    "Queries handled, by outcome.",
    ("device", "query_type", "status"),
)
QUERY_ERRORS = Counter(
    "hyperglass_query_errors",
    "Failed queries, by failure reason.",
    ("device", "query_type", "reason"),
)
QUERY_CACHE = Counter(
    "hyperglass_query_cache",
    "Query cache lookups, by result (hit, miss or bypass).",
    ("result",),
)
QUERY_DURATION = Histogram(
    "hyperglass_query_duration_seconds",
    "Time spent executing successful queries against devices (cache misses and bypasses).",
    ("device", "query_type"),
    buckets=_QUERY_DURATION_BUCKETS,
)
SHARES = Counter(
    "hyperglass_share_requests",
    "Share API requests, by operation (create, read or delete) and result.",
    ("operation", "result"),
)
STRUCTURED_FALLBACKS = Counter(
    "hyperglass_structured_fallbacks",
    "Structured replies that could not be parsed and were returned as text, by platform.",
    ("platform",),
)
BUILD_INFO = Gauge(
    "hyperglass_build_info",
    "hyperglass build information.",
    ("version",),
    multiprocess_mode="max",
)
BUILD_INFO.labels(__version__).set(1)


_F = t.TypeVar("_F", bound=t.Callable[..., None])


def _never_raise(func: _F) -> _F:
    """Make a metrics helper best-effort.

    A metrics failure, such as an unwritable multiprocess directory, must not fail
    the query or the error response that is being recorded.
    """

    @functools.wraps(func)
    def wrapper(*args: t.Any, **kwargs: t.Any) -> None:
        try:
            func(*args, **kwargs)
        except Exception as error:  # noqa: BLE001 - metrics are best-effort
            log.bind(metric=func.__name__, error=str(error)).debug("Failed to record metric")

    return t.cast(_F, wrapper)


def _snake_case(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def error_reason(exc: BaseException) -> str:
    """Get a bounded, snake_case failure reason from an exception."""
    if isinstance(exc, HyperglassError):
        return _snake_case(type(exc).__name__)
    if isinstance(exc, REDIS_UNAVAILABLE):
        # Answered with 503 by `unavailable_handler`: the server works, Redis does not.
        return "service_unavailable"
    if isinstance(exc, HTTPException):
        if exc.status_code < 500:
            return "invalid_request"
        if exc.status_code == 503:
            # Raised by the request hook while configuration state is unavailable.
            return "service_unavailable"
    return "internal_error"


@_never_raise
def set_query_labels(request: Request, query: "Query") -> None:
    """Attach the validated query's labels to the request for error reporting."""
    request.state[_QUERY_LABELS_KEY] = (query.device.id, query.query_type)


def _query_labels(request: Request) -> t.Tuple[str, str]:
    return request.state.get(_QUERY_LABELS_KEY, (UNKNOWN, UNKNOWN))


@_never_raise
def record_query_cache(result: t.Literal["hit", "miss", "bypass"]) -> None:
    """Record a query cache lookup; `bypass` is a forced run that skipped a cached result."""
    QUERY_CACHE.labels(result).inc()


@_never_raise
def record_query_duration(request: Request, seconds: t.Optional[float]) -> None:
    """Record the device execution time of a successful query.

    `seconds` is `None` when the query was answered from the cache; nothing is recorded then.
    """
    if seconds is not None:
        QUERY_DURATION.labels(*_query_labels(request)).observe(seconds)


@_never_raise
def record_query_success(request: Request) -> None:
    """Record a successful query."""
    QUERIES.labels(*_query_labels(request), "success").inc()


@_never_raise
def record_share(operation: t.Literal["create", "read", "delete"], result: str) -> None:
    """Record the result of a share request; `result` is one of a fixed set per operation."""
    SHARES.labels(operation, result).inc()


@_never_raise
def record_structured_fallback(platform: str) -> None:
    """Record a structured reply returned as text because it could not be parsed."""
    STRUCTURED_FALLBACKS.labels(platform).inc()


@_never_raise
def record_query_error(request: Request, exc: BaseException) -> None:
    """Record a failed query, if the failing route handles queries."""
    # Errors raised before routing (e.g. 404s) have no route handler.
    route_handler = request.scope.get("route_handler")
    if route_handler is None or not route_handler.opt.get(QUERY_METRICS_OPT, False):
        return
    # An exception handler that fails, e.g. reading params while Redis is down,
    # is followed by another handler call for the same request: count it once.
    if request.state.get(_QUERY_ERROR_RECORDED_KEY, False):
        return
    request.state[_QUERY_ERROR_RECORDED_KEY] = True
    device, query_type = _query_labels(request)
    QUERIES.labels(device, query_type, "error").inc()
    QUERY_ERRORS.labels(device, query_type, error_reason(exc)).inc()


def create_metrics(
    config: "Metrics", *, exclude: t.Sequence[str] = ()
) -> t.Tuple[PrometheusConfig, t.Type[PrometheusController]]:
    """Create the HTTP metrics middleware config and the metrics endpoint controller."""
    prometheus_config = PrometheusConfig(
        app_name="hyperglass",
        prefix="hyperglass_http",
        # Label by route template, not raw path, so per-ID routes like
        # /api/devices/{id} don't explode cardinality.
        group_path=True,
        exclude=[f"^{re.escape(path)}$" for path in (config.path, *exclude)],
    )
    controller = type(
        "MetricsController",
        (PrometheusController,),
        {
            "path": config.path,
            "include_in_schema": False,
            # Metrics are most useful while Redis is down, so scraping must not
            # wait on the app-wide state recovery hook, which reads Redis.
            "before_request": skip_state_recovery,
        },
    )
    return prometheus_config, controller
