"""Several targets in one query, for a directive with `multiple` (#576)."""

# Standard Library
import typing as t

# Third Party
import pytest
from pydantic import ValidationError

# Project
from hyperglass.state import use_state
from hyperglass.models.ui import UIDirective
from hyperglass.models.api import Query
from hyperglass.models.directive import Directive
from hyperglass.exceptions.public import InputInvalid, TooManyTargets
from hyperglass.exceptions.private import InputValidationError
from hyperglass.models.config.params import Params

# Local
from .._construct import Construct
from .test_construct import state, params  # noqa: F401

# The pattern rule comes first: an IP rule refuses a target that isn't an IP address.
RULES = [
    {"condition": "^65000:[0-9]+$", "command": "show bgp community {target}"},
    {"condition": "192.0.2.0/24", "command": "show route {target}"},
    {"condition": "2001:db8::/32", "command": "show route ipv6 {target}"},
]


@pytest.fixture
def devices():
    return [
        {
            "name": "router",
            "address": "127.0.0.1",
            "credential": {"username": "", "password": ""},
            "platform": "juniper",
            "directives": ["several", "one"],
        }
    ]


@pytest.fixture
def directives():
    return [
        {
            "several": {
                "name": "Several",
                "field": {"description": "Targets"},
                "multiple": True,
                "multiple_separator": " | ",
                "rules": RULES,
            },
            "one": {
                "name": "One",
                "field": {"description": "Target"},
                "rules": RULES,
            },
        }
    ]


def _query(target: t.Union[t.List[str], str], query_type: str = "several") -> Query:
    return Query(queryLocation="router", queryTarget=target, queryType=query_type)


def _commands(target: t.Union[t.List[str], str], query_type: str = "several") -> t.List[str]:
    query = _query(target, query_type)
    return Construct(device=query.device, query=query).queries()


@pytest.mark.usefixtures("state")
@pytest.mark.parametrize(
    "target, command",
    (
        (["65000:1", "65000:2"], "show bgp community 65000:1 | 65000:2"),
        (["192.0.2.1", "192.0.2.0/25"], "show route 192.0.2.1 | 192.0.2.0/25"),
        (["2001:db8::1", "2001:db8:1::/48"], "show route ipv6 2001:db8::1 | 2001:db8:1::/48"),
    ),
)
def test_targets_are_joined_in_one_command(target, command):
    assert _commands(target) == [command]


@pytest.mark.usefixtures("state")
def test_one_target_in_a_list():
    assert _commands(["2001:db8::1"]) == ["show route ipv6 2001:db8::1"]


@pytest.mark.usefixtures("state")
@pytest.mark.parametrize(
    "target",
    (
        ["65000:1", "64999:1"],
        ["192.0.2.1", "198.51.100.1"],
        ["2001:db8::1", "2001:db9::1"],
        ["192.0.2.1", "::1"],
    ),
)
def test_invalid_target_among_valid_ones(target):
    with pytest.raises(InputInvalid):
        _query(target)


@pytest.mark.usefixtures("state")
def test_targets_must_match_the_same_rule():
    """One command runs, so it can't be both rules' commands."""
    with pytest.raises(InputInvalid, match="same rule"):
        _query(["192.0.2.1", "2001:db8::1"])


@pytest.mark.usefixtures("state")
def test_target_list_over_the_default_limit_is_refused():
    with pytest.raises(TooManyTargets, match="at most 10 targets"):
        _query([f"65000:{i}" for i in range(1, 12)])


@pytest.mark.usefixtures("state")
def test_target_list_at_the_default_limit_is_one_command():
    targets = [f"65000:{i}" for i in range(1, 11)]
    assert _commands(targets) == ["show bgp community " + " | ".join(targets)]


@pytest.mark.usefixtures("state")
def test_configured_limit_is_what_the_backend_refuses():
    use_state().cache.set("params", Params(max_targets=2))
    with pytest.raises(TooManyTargets, match="at most 2 targets"):
        _query(["65000:1", "65000:2", "65000:3"])
    assert _commands(["65000:1", "65000:2"]) == ["show bgp community 65000:1 | 65000:2"]


def test_max_targets_is_exported_and_bounded():
    assert Params().max_targets == 10
    assert Params().frontend()["max_targets"] == 10
    assert Params(max_targets=4).frontend()["max_targets"] == 4
    with pytest.raises(ValidationError):
        Params(max_targets=0)
    with pytest.raises(ValidationError):
        Params(max_targets=101)


@pytest.mark.usefixtures("state")
def test_directive_without_multiple_keeps_one_target():
    assert _commands(["192.0.2.1"], "one") == ["show route 192.0.2.1"]
    with pytest.raises(InputInvalid):
        _query(["192.0.2.1", "192.0.2.2"], "one")


@pytest.mark.usefixtures("state")
def test_cache_key_uses_every_target():
    first = _query(["65000:1"])
    both = _query(["65000:1", "65000:2"])
    reordered = _query(["65000:2", "65000:1"])
    assert len({first.digest(), both.digest(), reordered.digest()}) == 3
    assert both.digest() == _query(["65000:1", "65000:2"]).digest()


def test_empty_list_is_refused():
    directive = Directive(id="x", name="X", field=None, multiple=True)
    with pytest.raises(InputValidationError) as err:
        directive.validate_target([])
    assert err.value.kwargs["error"] == "No matched validation rules"


@pytest.mark.parametrize("multiple", (True, False))
def test_frontend_exports_multiple(multiple):
    directive = Directive(
        id="x", name="X", field={"description": "Targets"}, multiple=multiple, rules=RULES
    )
    exported = directive.frontend()
    assert exported["multiple"] is multiple
    assert UIDirective(**exported).multiple is multiple
