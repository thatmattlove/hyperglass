# Standard Library
import typing as t

# Third Party
import pytest

# Project
from hyperglass.models.api import Query
from hyperglass.plugins._builtin import BGPRoutePluginHuawei
from hyperglass.exceptions.private import ConfigError, InputValidationError

# Local
from .._construct import Construct

if t.TYPE_CHECKING:
    # Project
    from hyperglass.state import HyperglassState


@pytest.fixture
def devices():
    return [
        {
            "name": "test1",
            "address": "127.0.0.1",
            "credential": {"username": "", "password": ""},
            "platform": "juniper",
            "attrs": {"source4": "192.0.2.1", "source6": "2001:db8::1"},
            "directives": ["juniper_bgp_route"],
        }
    ]


@pytest.fixture
def directives():
    return [
        {
            "juniper_bgp_route": {
                "name": "BGP Route",
                "field": {"description": "test"},
                "rules": [{"condition": "0.0.0.0/0"}],
            }
        }
    ]


@pytest.fixture
def state(
    seeded_state,
    directives: t.Sequence[t.Dict[str, t.Any]],
    devices: t.Sequence[t.Dict[str, t.Any]],
) -> "HyperglassState":
    """Test fixture to initialize Redis store."""
    return seeded_state(*devices, directives=directives)


def test_construct(state):
    query = Query(
        queryLocation="test1",
        queryTarget="192.0.2.0/24",
        queryType="juniper_bgp_route",
    )
    constructor = Construct(device=state.devices["test1"], query=query)
    assert constructor.target == "192.0.2.0/24"


def test_construct_missing_attribute_is_a_danger_config_error(state):
    """A command attribute the device lacks raises ConfigError at the danger level (#547)."""
    query = Query(
        queryLocation="test1",
        queryTarget="192.0.2.0/24",
        queryType="juniper_bgp_route",
    )
    constructor = Construct(device=state.devices["test1"], query=query)

    with pytest.raises(ConfigError) as exc:
        constructor.format("show route {missing}")

    assert exc.value.level == "danger"
    assert exc.value.message == (
        "Command 'BGP Route' has attribute 'missing', which is missing from device 'test1'"
    )


def test_construct_normalizes_cidr_host_bits(state):
    query = Query(
        queryLocation="test1",
        queryTarget="192.0.2.1/24",
        queryType="juniper_bgp_route",
    )

    assert query.query_target == "192.0.2.0/24"
    constructor = Construct(device=state.devices["test1"], query=query)
    assert constructor.target == "192.0.2.0/24"


@pytest.fixture
def huawei_state(seeded_state):
    """Two Huawei devices with built-in directives, text and structured."""
    return seeded_state(
        *(
            {
                "name": name,
                "address": "127.0.0.1",
                "credential": {"username": "", "password": ""},
                "platform": "huawei",
                "structured_output": structured,
                "attrs": {"source4": "192.0.2.1", "source6": "2001:db8::1"},
            }
            for name, structured in (("text", False), ("structured", True))
        ),
        plugins=[BGPRoutePluginHuawei],
    )


@pytest.mark.parametrize(
    "location,directive_id",
    [
        ("text", "__hyperglass_huawei_bgp_route__"),
        ("structured", "__hyperglass_huawei_bgp_route_table__"),
    ],
)
@pytest.mark.parametrize(
    "target,expected",
    [("1.1.1.0/24", "1.1.1.0 24"), ("2606:4700::/44", "2606:4700:: 44")],
)
def test_huawei_cidr_target_survives_execution_recheck(
    huawei_state, location, directive_id, target, expected
):
    """Regression for #132: the recheck must not reject the Huawei `a b` rewrite."""
    query = Query(queryLocation=location, queryTarget=target, queryType=directive_id)
    assert query.query_target == expected
    constructor = Construct(device=huawei_state.devices[location], query=query)
    assert constructor.target == expected
    assert any(expected in command for command in constructor.queries())


def test_execution_recheck_still_rejects_transformed_command_syntax(huawei_state):
    """The rewritten target still passes the built-in syntax check (#28)."""
    query = Query(
        queryLocation="text", queryTarget="_13335$", queryType="__hyperglass_huawei_bgp_aspath__"
    )
    query.query_target = "13335; display current-configuration"
    with pytest.raises(InputValidationError):
        Construct(device=huawei_state.devices["text"], query=query)
