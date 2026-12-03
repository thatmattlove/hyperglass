"""Redis key names for hyperglass state.

Every name here is relative: `RedisManager.key` prefixes it with the state namespace
(`hyperglass.state`), so `PARAMS` is stored as `hyperglass.state.params`.
"""

__all__ = (
    "DEVICES",
    "DIRECTIVES",
    "GENERATION",
    "PARAMS",
    "PLUGINS_READY",
    "QUERY_ID_PATTERN",
    "REBUILD_LOCK",
    "REDIS_ATTRS",
    "UI_PARAMS",
    "plugins",
    "query",
)

PARAMS = "params"
DIRECTIVES = "directives"
DEVICES = "devices"
UI_PARAMS = "ui_params"

# Changes on every configuration load, so a consumer can tell a rebuilt store apart.
GENERATION = "generation"

# Deleted when configuration or the plugin registry starts loading, and set once every
# plugin is registered.
PLUGINS_READY = "plugins.ready"

# Held by the process rebuilding lost state.
REBUILD_LOCK = "rebuild.lock"

# Cached query results. The key is also the query id the API returns to clients.
_QUERY_PREFIX = "hyperglass.query."
QUERY_ID_PATTERN = r"hyperglass\.query\.[0-9a-f]{64}"

# `use_state` attribute names that return the `RedisManager` itself.
REDIS_ATTRS = ("cache", "redis")


def plugins(_type: str) -> str:
    """Key of the plugin registry for a plugin type (`input` or `output`)."""
    return f"plugins.{_type}"


def query(digest: str) -> str:
    """Key of a cached query result, from the query's digest."""
    return f"{_QUERY_PREFIX}{digest}"
