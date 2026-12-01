"""Provide an isolated Redis store for backend tests."""

# Standard Library
import typing as t

# Third Party
import pytest
import fakeredis

# Project
from hyperglass.state import keys, manager, recovery, use_state
from hyperglass.plugins import InputPluginManager
from hyperglass.state.hooks import _use_state
from hyperglass.configuration import init_ui_params
from hyperglass.models.directive import Directives
from hyperglass.defaults.directives import init_builtin_directives
from hyperglass.models.config.params import Params
from hyperglass.models.config.devices import Devices

if t.TYPE_CHECKING:
    # Project
    from hyperglass.state import HyperglassState
    from hyperglass.plugins import InputPlugin


@pytest.fixture(autouse=True)
def isolated_redis(monkeypatch):
    """Keep tests independent of local Redis services and application state."""
    server = fakeredis.FakeServer()
    # Each test gets an empty Redis, so readiness found by an earlier test is stale.
    monkeypatch.setattr(recovery, "_ready_until", 0.0)
    monkeypatch.setattr(recovery, "_ready_check", None)
    monkeypatch.setattr(recovery, "_last_failure", None)
    _use_state.cache_clear()
    monkeypatch.setattr(manager, "Redis", lambda **kwargs: fakeredis.FakeRedis(server=server))
    state = use_state()
    state.redis.set(keys.PARAMS, Params())
    state.redis.set(keys.DIRECTIVES, init_builtin_directives())
    # An empty plugin registry, registered and ready: plugin managers treat a missing one as
    # lost state.
    state.redis.set(keys.plugins("input"), [])
    state.redis.set(keys.plugins("output"), [])
    state.redis.set(keys.PLUGINS_READY, True)
    yield
    _use_state.cache_clear()


@pytest.fixture
def seeded_state() -> t.Callable[..., "HyperglassState"]:
    """Return a factory that seeds the isolated store as a configured start would.

    The factory writes `params` (keyword arguments to `Params`) and `directives` (a
    `Directives` instance, entries for `Directives.new`, or the built-ins when omitted)
    first, because devices and UI parameters read them while validating. It then
    registers any input `plugins`, and writes `devices` with the UI parameters built
    from them. It returns the state.

    `isolated_redis` gives every test an empty store and a cleared state cache, so the
    factory needs neither a cache clear before seeding nor a teardown.
    """

    def seed(
        *devices: t.Dict[str, t.Any],
        params: t.Optional[t.Dict[str, t.Any]] = None,
        directives: t.Union[None, Directives, t.Sequence[t.Dict[str, t.Any]]] = None,
        plugins: t.Sequence[t.Type["InputPlugin"]] = (),
    ) -> "HyperglassState":
        state = use_state()
        _params = Params(**(params or {}))
        if directives is None:
            _directives = init_builtin_directives()
        elif isinstance(directives, Directives):
            _directives = directives
        else:
            _directives = Directives.new(*directives)

        with state.cache.pipeline() as pipeline:
            pipeline.set(keys.PARAMS, _params)
            pipeline.set(keys.DIRECTIVES, _directives)

        for plugin in plugins:
            InputPluginManager().register(plugin)

        if devices:
            _devices = Devices(*devices)
            with state.cache.pipeline() as pipeline:
                pipeline.set(keys.DEVICES, _devices)
                pipeline.set(keys.UI_PARAMS, init_ui_params(params=_params, devices=_devices))

        return state

    return seed
