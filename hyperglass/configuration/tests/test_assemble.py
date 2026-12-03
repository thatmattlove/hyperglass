"""Startup and onboarding assemble directives with one function."""

# Standard Library
import pickle

# Third Party
import pytest

# Project
from hyperglass import configuration
from hyperglass.state import use_state
from hyperglass.models.directive import Directives
from hyperglass.defaults.directives import init_builtin_directives
from hyperglass.models.config.devices import Devices

PING = "__hyperglass_juniper_ping__"


def devices() -> Devices:
    return Devices(
        {
            "name": "test",
            "address": "192.0.2.1",
            "platform": "juniper",
            "credential": {"username": "test", "password": "test"},
            "attrs": {"source4": "192.0.2.1", "source6": "2001:db8::1"},
        }
    )


@pytest.fixture
def no_files(monkeypatch):
    monkeypatch.setattr(configuration, "init_files", lambda: None)
    monkeypatch.setattr(configuration, "init_ui_params", lambda **kwargs: {})
    # No directives file.
    monkeypatch.setattr(configuration.validate, "load_config", lambda *args, **kwargs: {})


def test_assembled_directives_hold_the_shared_builtins(no_files):
    """The function does not copy, so an in-process caller must copy the result."""
    shared = {directive.id: directive for directive in init_builtin_directives()}
    assembled = configuration.validate.assemble_directives()
    assert all(directive is shared[directive.id] for directive in assembled)


def test_startup_does_not_need_a_copy_of_the_builtins(no_files):
    """Startup only writes the built-ins to Redis, so it never changes the shared objects."""
    shared = init_builtin_directives()
    before = [pickle.dumps(directive) for directive in shared]
    configuration.init_user_config(
        params=use_state("params"),
        directives=Directives(),
        devices=devices(),
    )
    assert [pickle.dumps(directive) for directive in shared] == before

    # Every consumer reads a copy from Redis. Validating a query there sets rule state on
    # the copy only.
    (cached,) = use_state("directives").filter(PING)
    (original,) = shared.filter(PING)
    before_query = [rule._passed for rule in original.rules]
    assert cached is not original
    cached.validate_target("192.0.2.1")
    assert any(rule._passed for rule in cached.rules)
    assert [rule._passed for rule in original.rules] == before_query


def test_startup_reads_the_directives_file_once(no_files, monkeypatch):
    """Assembling the directives keeps the single read from #450."""
    calls = []
    read = configuration.validate.init_directives
    monkeypatch.setattr(
        configuration.validate, "init_directives", lambda: calls.append(1) or read()
    )
    configuration.init_user_config(params=use_state("params"), devices=devices())
    assert len(calls) == 1
