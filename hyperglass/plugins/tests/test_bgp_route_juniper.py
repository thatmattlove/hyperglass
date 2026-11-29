"""Juniper BGP Route Parsing Tests."""

# flake8: noqa
# Standard Library
import re
import json
import typing as t
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

# Third Party
import pytest

# Project
from hyperglass.log import log
from hyperglass.state import use_state
from hyperglass.exceptions.private import ParsingError
from hyperglass.models.data.bgp_route import BGPRouteTable

# Local
from ._fixtures import MockDevice
from .._builtin.bgp_route_juniper import BGPRoutePluginJuniper, parse_juniper

DEPENDS_KWARGS = {
    "depends": [
        "hyperglass/models/tests/test_util.py::test_check_legacy_fields",
        "hyperglass/external/tests/test_rpki.py::test_rpki",
    ],
    "scope": "session",
}

DIRECT = Path(__file__).parent.parent.parent.parent / ".samples" / "juniper_route_direct.xml"
INDIRECT = Path(__file__).parent.parent.parent.parent / ".samples" / "juniper_route_indirect.xml"
AS_PATH = Path(__file__).parent.parent.parent.parent / ".samples" / "juniper_route_aspath.xml"


def _parse(sample: str):
    plugin = BGPRoutePluginJuniper()

    device = MockDevice(
        name="Test Device",
        address="127.0.0.1",
        group="Test Network",
        credential={"username": "", "password": ""},
        platform="juniper",
        structured_output=True,
        directives=[],
        attrs={"source4": "192.0.2.1", "source6": "2001:db8::1"},
    )

    query = type("Query", (), {"device": device})

    return plugin.process(output=(sample,), query=query)


def _tester(sample: str):
    plugin = BGPRoutePluginJuniper()

    device = MockDevice(
        name="Test Device",
        address="127.0.0.1",
        group="Test Network",
        credential={"username": "", "password": ""},
        platform="juniper",
        structured_output=True,
        directives=[],
        attrs={"source4": "192.0.2.1", "source6": "2001:db8::1"},
    )

    query = type("Query", (), {"device": device})

    result = plugin.process(output=(sample,), query=query)
    assert isinstance(result, BGPRouteTable), "Invalid parsed result"
    assert hasattr(result, "count"), "BGP Table missing count"
    assert result.count > 0, "BGP Table count is 0"


@pytest.mark.dependency(**DEPENDS_KWARGS)
def test_juniper_bgp_route_direct():
    with DIRECT.open("r") as file:
        sample = file.read()
    return _tester(sample)


@pytest.mark.dependency(**DEPENDS_KWARGS)
def test_juniper_bgp_route_indirect():
    with INDIRECT.open("r") as file:
        sample = file.read()
    return _tester(sample)


@pytest.mark.dependency(**DEPENDS_KWARGS)
def test_juniper_bgp_route_aspath():
    with AS_PATH.open("r") as file:
        sample = file.read()
    return _tester(sample)


def test_juniper_bgp_route_asdot():
    sample = DIRECT.read_text().replace("1299 13335 I", "1299 65000.100 I")
    result = _parse(sample)

    assert result.routes[0].as_path == [1299, 4259840100]


@pytest.mark.parametrize("replacement", ["", "<peer-as/>", "<peer-as></peer-as>"])
def test_juniper_route_without_peer_as_keeps_route_data(replacement):
    original = DIRECT.read_text()
    sample, count = re.subn(r"<peer-as>.*?</peer-as>", replacement, original, flags=re.DOTALL)
    assert count > 0
    assert _parse(sample).model_dump() == _parse(original).model_dump()


def test_juniper_invalid_peer_as_is_not_silently_accepted():
    sample = re.sub(
        r"<peer-as>.*?</peer-as>", "<peer-as>invalid</peer-as>", DIRECT.read_text(), flags=re.DOTALL
    )
    with pytest.raises(ParsingError):
        _parse(sample)


def test_juniper_bgp_route_confederation():
    sample = DIRECT.read_text().replace("1299 13335 I", "(65527) 1299 13335 I")
    result = _parse(sample)

    assert result.routes[0].as_path == [1299, 13335]


OTC = Path(__file__).parent / "fixtures" / "juniper-live" / "community4-otc.xml"


def test_juniper_bgp_route_otc():
    """Two `<bgp-path-attributes>` blocks on an OTC route parse as one (#133)."""
    table = parse_juniper([OTC.read_text()])

    assert [route.prefix for route in table.routes] == ["1.0.0.0/24", "8.44.61.0/24"]
    otc = table.routes[1]
    assert otc.as_path == [65000, 37239, 13335]
    assert otc.source_as == 13335
    assert otc.source_rid == "0.90.0.146"
    assert otc.communities == ["37195:302"]


def test_juniper_bgp_route_unexpected_error():
    """An unexpected parse fault surfaces as a ParsingError with a cause (#133)."""
    with pytest.raises(ParsingError) as exc:
        with patch(
            "hyperglass.plugins._builtin.bgp_route_juniper.JuniperBGPTable",
            side_effect=AttributeError("boom"),
        ):
            parse_juniper([OTC.read_text()])

    assert isinstance(exc.value.__cause__, AttributeError)


ROUTE6 = Path(__file__).parent / "fixtures" / "juniper-live" / "route6.xml"

EMPTY_TABLE = """<rpc-reply xmlns:junos="http://xml.juniper.net/junos/26.2R1.7/junos">
    <route-information xmlns="http://xml.juniper.net/junos/26.2R0/junos-routing">
        <route-table>
            <table-name>inet.0</table-name>
            <destination-count>0</destination-count>
            <total-route-count>0</total-route-count>
            <active-route-count>0</active-route-count>
            <holddown-route-count>0</holddown-route-count>
            <hidden-route-count>0</hidden-route-count>
        </route-table>
    </route-information>
</rpc-reply>"""

NO_TABLE = """<rpc-reply xmlns:junos="http://xml.juniper.net/junos/26.2R1.7/junos">
    <route-information xmlns="http://xml.juniper.net/junos/26.2R0/junos-routing">
    </route-information>
</rpc-reply>"""


@pytest.mark.parametrize("empty", [EMPTY_TABLE, NO_TABLE], ids=["no-rt", "no-route-table"])
def test_juniper_empty_ipv4_keeps_ipv6_table(empty):
    """An empty IPv4 reply must not stop the IPv6 reply from being parsed (#448)."""
    ipv6 = ROUTE6.read_text()
    expected = parse_juniper([ipv6])

    table = parse_juniper([empty, ipv6])

    assert table is not None
    assert table.count > 0
    assert [route.prefix for route in table.routes] == [route.prefix for route in expected.routes]


DEVICE_ERROR = """<rpc-reply xmlns:junos="http://xml.juniper.net/junos/26.2R1.7/junos">
    <xnm:error xmlns="http://xml.juniper.net/xnm/1.1/xnm" xmlns:xnm="http://xml.juniper.net/xnm/1.1/xnm">
        <message>{message}</message>
    </xnm:error>
</rpc-reply>"""

DEVICE_MESSAGE = "syntax error, expecting &lt;command&gt;"
DEVICE_TEXT = "syntax error, expecting <command>"


def _device_error(message: str = DEVICE_MESSAGE) -> str:
    return DEVICE_ERROR.replace("{message}", message)


def _capture_device_error(xml: str) -> t.Tuple[ParsingError, t.List[t.Any]]:
    """Parse a device error reply, returning the raised error and the log records."""
    records = []
    sink = log.add(records.append, level="ERROR")
    try:
        with pytest.raises(ParsingError) as exc:
            parse_juniper([xml])
    finally:
        log.remove(sink)
    return exc.value, records


def test_juniper_device_error_is_logged_not_returned():
    """An error the device returns is logged, and never reaches the client (#547, #539)."""
    # Project
    from hyperglass.api.error_handlers import app_handler

    error, records = _capture_device_error(_device_error())

    assert error.message == "Device returned an error"
    assert DEVICE_TEXT not in repr(error)
    assert all(DEVICE_TEXT not in str(keyword) for keyword in error.keywords)
    assert [r.record["extra"].get("error") for r in records if r.record["extra"].get("error")] == [
        DEVICE_TEXT
    ]

    response = app_handler(
        SimpleNamespace(method="POST", url=SimpleNamespace(path="/api/query")), error
    )
    assert DEVICE_TEXT not in json.dumps(response.content)
    assert response.status_code == 500
    assert response.content["output"] == use_state("params").messages.general


def test_juniper_device_error_with_braces_is_logged_intact(monkeypatch):
    """Braces in the device's message are logged as sent, not read as placeholders (#547).

    `clean_xml_output` removes brace pairs on a line, such as the `{master}` banner,
    before the reply is parsed, so it is bypassed here to pin the error path itself:
    the device text must not go through `_safe_format`, which blanks `{...}`.
    """
    text = "unknown command {master:0} near {target}"
    monkeypatch.setattr(
        "hyperglass.plugins._builtin.bgp_route_juniper.clean_xml_output", lambda output: output
    )
    error, records = _capture_device_error(_device_error(text))

    assert error.message == "Device returned an error"
    assert text in [r.record["extra"].get("error") for r in records]
