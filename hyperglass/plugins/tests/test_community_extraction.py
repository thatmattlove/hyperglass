"""Every parser keeps well-known and extended communities (#636).

No captured fixture holds a well-known or extended community, so each test splices
synthetic values into a captured response. They are not captured output; FRR's JSON
names are taken from FRR's bgpd/bgp_community.c.
"""

# Standard Library
import json
from pathlib import Path

# Project
from hyperglass.models.data import bgp_route
from hyperglass.models.config.params import Params

# Local
from .._builtin.bgp_route_frr import parse_frr
from .._builtin.bgp_route_dell import parse_dell
from .._builtin.bgp_route_arcos import parse_arcos
from .._builtin.bgp_route_comware import parse_comware
from .._builtin.bgp_route_juniper import parse_juniper
from .._builtin.bgp_routestr_huawei import parse_huawei

FIXTURES = Path(__file__).parent / "fixtures"


def test_dell_keeps_well_known_communities_and_wrapped_lines():
    text = (FIXTURES / "dell-os9-live" / "default-route4.txt").read_text()
    text = text.replace(
        "  65000:777",
        "  65000:777 no-export\n  no-advertise\n Extended Communities : RT:65000:1",
    )
    (route,) = parse_dell(text).routes
    assert route.communities == ["65000:777", "no-export", "no-advertise"]
    assert route.ext_communities == ["RT:65000:1"]


def test_dell_wrapped_list_ends_at_a_line_of_other_values():
    text = (FIXTURES / "dell-os9-live" / "default-route4.txt").read_text()
    text = text.replace(
        "  65000:777", "  65000:777 no-export\n  Path Id 3\n  Last update:Mon 65000:1"
    )
    (route,) = parse_dell(text).routes
    assert route.communities == ["65000:777", "no-export"]


def test_arcos_keeps_a_lone_well_known_name():
    text = (FIXTURES / "arcos-reference" / "route4.json").read_text()
    text = text.replace('"community": ["65000:777"]', '"community": "no-export"')
    (route,) = parse_arcos(text, "10.0.0.0/16").routes
    assert route.communities == ["no-export"]


def test_comware_keeps_well_known_communities():
    text = (FIXTURES / "comware-reference" / "route6.txt").read_text()
    text = text.replace(
        " State           : valid, external, best, bgp-rib-only",
        " Community       : <65000:1>, <65000:2>, no-export\n"
        " State           : valid, external, best, bgp-rib-only",
    )
    route = parse_comware(text).routes[0]
    assert route.communities == ["65000:1", "65000:2", "no-export"]


def test_huawei_brief_table_keeps_well_known_communities():
    text = (FIXTURES / "huawei-vrp" / "community4.txt").read_text()
    text = text.replace("<37195:302>", "<37195:302>, no-export", 1)
    table = parse_huawei((text,))
    assert table.routes[0].communities == ["37195:302", "no-export"]
    assert table.routes[1].communities == ["37195:302"]


def test_huawei_detail_keeps_well_known_communities():
    text = (FIXTURES / "huawei-vrpv8-live" / "route4.txt").read_text()
    text = text.replace("Community: <13335:10045>", "Community: <13335:10045>, no-export")
    (route,) = parse_huawei((text,)).routes
    assert route.communities == ["13335:10045", "no-export"]


def test_frr_json_well_known_names_use_the_cli_spelling():
    data = json.loads((FIXTURES / "frr-live" / "community6_detail.json").read_text())
    path = data["routes"]["2606:4700:4700::/48"]["paths"][0]
    path["community"] = {
        "string": "65000:777 no-export local-AS",
        "list": ["65000:777", "noExport", "localAs"],
    }
    route = parse_frr((json.dumps(data),)).routes[0]
    assert route.communities == ["65000:777", "no-export", "local-AS", "65000:777:1"]


def test_juniper_keeps_well_known_extended_and_large_communities():
    text = (FIXTURES / "juniper-live" / "community4-otc.xml").read_text()
    text = text.replace(
        "<community>37195:302</community>",
        "<community>37195:302</community><community>no-export</community>"
        "<community>target:65000:1</community><community>large:65000:1:2</community>",
    )
    route = parse_juniper([text]).routes[0]
    assert route.communities == ["37195:302", "no-export", "65000:1:2"]
    assert route.ext_communities == ["target:65000:1"]


def _frr_with_well_known():
    data = json.loads((FIXTURES / "frr-live" / "community6_detail.json").read_text())
    path = data["routes"]["2606:4700:4700::/48"]["paths"][0]
    path["community"] = {"string": "65000:777 no-export", "list": ["65000:777", "noExport"]}
    return json.dumps(data)


def test_name_mode_names_frr_well_known_community_by_cli_spelling(monkeypatch):
    params = Params(structured={"communities": {"mode": "name", "names": {"no-export": "NoExp"}}})
    monkeypatch.setattr(bgp_route, "use_state", lambda _: params)
    route = parse_frr((_frr_with_well_known(),)).routes[0]
    assert route.communities == ["65000:777", "no-export,NoExp", "65000:777:1"]


def test_permit_mode_drops_a_well_known_community_it_does_not_list(monkeypatch):
    params = Params(structured={"communities": {"mode": "permit", "items": [r"^\d+:\d+$"]}})
    monkeypatch.setattr(bgp_route, "use_state", lambda _: params)
    route = parse_frr((_frr_with_well_known(),)).routes[0]
    assert route.communities == ["65000:777"]
