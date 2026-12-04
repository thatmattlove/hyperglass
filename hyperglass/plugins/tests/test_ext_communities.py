"""Every structured BGP parser reports extended communities in `ext_communities` (#653).

Only the Huawei VPN instance capture holds an extended community. The other tests
splice values into a captured or reference response, in the form each platform's
documentation or source code shows. They are not captured output.
"""

# Standard Library
import json
from pathlib import Path

# Project
from hyperglass.util import split_communities
from hyperglass.models.data import bgp_route
from hyperglass.models.parsing.frr import split_frr_ext_communities
from hyperglass.models.config.params import Params
from hyperglass.models.parsing.cisco_ios import parse_detail

# Local
from .._builtin.bgp_route_frr import parse_frr
from .._builtin.bgp_route_bird import parse_bird
from .._builtin.bgp_route_dell import parse_dell
from .._builtin.bgp_route_aoscx import parse_aoscx
from .._builtin.bgp_route_arcos import parse_arcos
from .._builtin.bgp_route_ocnos import parse_ocnos
from .._builtin.bgp_route_panos import parse_panos
from .._builtin.bgp_route_arista import parse_arista
from .._builtin.bgp_route_comware import parse_comware
from .._builtin.bgp_route_juniper import parse_juniper
from .._builtin.bgp_route_fortinet import parse_fortinet
from .._builtin.bgp_route_openbgpd import parse_openbgpd
from .._builtin.bgp_route_cisco_ios import parse_cisco_ios
from .._builtin.bgp_routestr_huawei import parse_huawei
from .._builtin.bgp_routestr_mikrotik import parse_mikrotik
from .._builtin.bgp_route_extreme_exos import parse_extreme_exos

FIXTURES = Path(__file__).parent / "fixtures"


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text()


def splice(text: str, old: str, new: str) -> str:
    """Replace the first `old` with `new`, failing if the fixture lacks `old`."""
    assert old in text
    return text.replace(old, new, 1)


def test_split_communities():
    values = ["65000:1", "65000:1:2", "4259840001", "no-export", "NO_EXPORT", "target:65000:1"]
    values += ["origin:192.0.2.1:100", "bandwidth:65000:1000", "rt 65000:1"]
    assert split_communities(values) == (
        ["65000:1", "65000:1:2", "4259840001", "no-export", "NO_EXPORT"],
        ["target:65000:1", "origin:192.0.2.1:100", "bandwidth:65000:1000", "rt 65000:1"],
    )


def test_juniper_moves_typed_values_out_of_the_community_list():
    text = splice(
        fixture("juniper-live/community4-otc.xml"),
        "<community>37195:302</community>",
        "<community>37195:302</community><community>target:65000:1</community>"
        "<community>origin:192.0.2.1:100</community><community>large:65000:1:2</community>",
    )
    route = parse_juniper([text]).routes[0]
    assert route.communities == ["37195:302", "65000:1:2"]
    assert route.ext_communities == ["target:65000:1", "origin:192.0.2.1:100"]


def test_mikrotik_reports_ext_communities_separately():
    raw = json.loads(fixture("mikrotik-live/route4.json"))["raw"]
    raw[0] = splice(
        raw[0], ".communities=37195:302", ".communities=37195:302 .ext-communities=rt:65000:1"
    )
    route = parse_mikrotik(tuple(raw)).routes[0]
    assert route.communities == ["37195:302"]
    assert route.ext_communities == ["rt:65000:1"]


def test_huawei_reports_the_captured_route_target():
    first, second = parse_huawei((fixture("huawei-vrpv8-live/route4_vpn_instance.txt"),)).routes
    assert first.ext_communities == []
    assert second.communities == ["64501:20508", "65001:1000", "65001:1006"]
    assert second.ext_communities == ["RT:64501:1"]


def test_frr_reads_the_extended_community_string():
    data = json.loads(fixture("frr-live/community6_detail.json"))
    path = data["routes"]["2606:4700:4700::/48"]["paths"][0]
    path["extendedCommunity"] = {"string": "RT:65000:1 SoO:65000:2"}
    route = parse_frr((json.dumps(data),)).routes[0]
    assert route.communities == ["65000:777", "65000:777:1"]
    assert route.ext_communities == ["RT:65000:1", "SoO:65000:2"]


def test_split_frr_ext_communities_keeps_values_with_spaces():
    text = (
        "RT:65000:1 LB:65001:125000000 (1000.000 Mbps) Rmac:aa:bb:cc:dd:ee:ff MM:5, sticky MAC"
        " ND:Router Flag Default Gateway DF: (alg: 2, pref: 32767) FS:redirect VRF 65000:9"
        " L2: Cflags none, MTU 1500 UNK:3, 4 SoO:65000:2"
    )
    assert split_frr_ext_communities(text) == [
        "RT:65000:1",
        "LB:65001:125000000 (1000.000 Mbps)",
        "Rmac:aa:bb:cc:dd:ee:ff",
        "MM:5, sticky MAC",
        "ND:Router Flag",
        "Default Gateway",
        "DF: (alg: 2, pref: 32767)",
        "FS:redirect VRF 65000:9",
        "L2: Cflags none, MTU 1500",
        "UNK:3, 4",
        "SoO:65000:2",
    ]
    assert split_frr_ext_communities(None) == []
    assert split_frr_ext_communities("RT:65000:1 RT:65000:1") == ["RT:65000:1"]


def test_frr_keeps_link_bandwidth_whole():
    data = json.loads(fixture("frr-live/community6_detail.json"))
    path = data["routes"]["2606:4700:4700::/48"]["paths"][0]
    path["extendedCommunity"] = {"string": "RT:65000:1 LB:65001:125000000 (1000.000 Mbps)"}
    route = parse_frr((json.dumps(data),)).routes[0]
    assert route.ext_communities == ["RT:65000:1", "LB:65001:125000000 (1000.000 Mbps)"]


def test_cisco_reads_wrapped_community_lines():
    text = (
        "BGP routing table entry for 192.0.2.0/24, version 2\n"
        "  65001\n"
        "    10.0.0.1 from 10.0.0.1 (10.0.0.1)\n"
        "      Origin IGP, metric 0, localpref 100, valid, external, best\n"
        "      Community: 65000:1 65000:2\n"
        "          65000:3 no-export\n"
        "      Extended Community: RT:65000:1 SoO:65000:2\n"
        "          RT:65000:3\n"
        "      rx pathid: 0, tx pathid: 0x0\n"
    )
    routes = parse_detail(text)
    assert routes[0]["communities"] == ["65000:1", "65000:2", "65000:3", "no-export"]
    assert routes[0]["ext_communities"] == ["RT:65000:1", "SoO:65000:2", "RT:65000:3"]


def test_arista_reads_the_ext_community_list():
    data = json.loads(fixture("arista_live_route.json"))
    entry = data["vrfs"]["default"]["bgpRouteEntries"]["1.1.1.0/24"]
    entry["bgpRoutePaths"][0]["routeDetail"]["extCommunityList"] = ["RouteTarget:65000:1"]
    route = parse_arista((json.dumps(data),)).routes[0]
    assert "RouteTarget:65000:1" not in route.communities
    assert route.ext_communities == ["RouteTarget:65000:1"]


def test_cisco_ios_reads_extended_community():
    text = splice(
        fixture("cisco-ios-live/route4.txt"),
        "      Large Community: 65000:777:1\n",
        "      Large Community: 65000:777:1\n      Extended Community: RT:65000:1 SoO:65000:2\n",
    )
    (route,) = parse_cisco_ios((text,)).routes
    assert route.communities == ["65000:777", "65000:777:1"]
    assert route.ext_communities == ["RT:65000:1", "SoO:65000:2"]


def test_cisco_xr_reads_extended_community():
    text = splice(
        fixture("cisco-xr-live/route4.txt"),
        "      Community: 37195:302\n",
        "      Community: 37195:302\n      Extended community: RT:65000:1\n",
    )
    (route,) = parse_cisco_ios((text,), platform="cisco_xr").routes
    assert route.communities == ["37195:302"]
    assert route.ext_communities == ["RT:65000:1"]


def test_cisco_nxos_reads_extcommunity():
    text = splice(
        fixture("cisco-nxos-live/route4.txt"),
        "      Community: 37195:302\n",
        "      Community: 37195:302\n      Extcommunity: RT:65000:1 SOO:65000:2\n",
    )
    (route,) = parse_cisco_ios((text,), platform="cisco_nxos").routes
    assert route.communities == ["37195:302"]
    assert route.ext_communities == ["RT:65000:1", "SOO:65000:2"]


def test_ocnos_reads_extended_community():
    text = splice(
        fixture("ocnos-reference/route4.txt"),
        "      Last update: Fri Feb 16 09:46:54 2001\n",
        "      Extended Community: RT:65000:1\n      Last update: Fri Feb 16 09:46:54 2001\n",
    )
    first, second = parse_ocnos(text).routes
    assert first.ext_communities == ["RT:65000:1"]
    assert second.ext_communities == []


def test_aoscx_reads_extd_communities():
    text = fixture("aoscx-mirrored/route4.txt")
    text = splice(
        text, "    Extd. Communities        :", "    Extd. Communities        : RT:65000:1"
    )
    (route,) = parse_aoscx(text).routes
    assert route.ext_communities == ["RT:65000:1"]
    assert "RT:65000:1" not in route.communities


def test_openbgpd_reads_extended_communities():
    text = splice(
        fixture("openbgpd-live/route4.json"),
        '"communities": [',
        '"extended_communities": ["rt 65000:1", "soo 192.0.2.1:100"],\n"communities": [',
    )
    route = parse_openbgpd((text,)).routes[0]
    assert route.communities == ["37195:302"]
    assert route.ext_communities == ["rt 65000:1", "soo 192.0.2.1:100"]


def test_bird_reads_ext_community():
    text = splice(
        fixture("bird-live/route4.txt"),
        "\tBGP.community: (37195,302)\n",
        "\tBGP.community: (37195,302)\n\tBGP.ext_community: (rt, 65000, 1) (ro, 192.0.2.1, 100)\n",
    )
    route = next(r for r in parse_bird((text,)).routes if r.ext_communities)
    assert route.communities == ["37195:302"]
    assert route.ext_communities == ["rt:65000:1", "ro:192.0.2.1:100"]


def test_extreme_exos_reads_extended_community():
    text = splice(
        fixture("extreme-exos-live/route4.txt"),
        "Community: 37195:302 \n",
        "Community: 37195:302 \nExtended Community: rt:65000:1 \n",
    )
    route = next(r for r in parse_extreme_exos((text,)).routes if r.ext_communities)
    assert route.communities == ["37195:302"]
    assert route.ext_communities == ["rt:65000:1"]


def test_dell_reads_wrapped_extended_communities():
    text = fixture("dell-os9-live/default-route4.txt") + (
        " Extended Communities :\n  RT:65000:1 SoO:65000:2\n  RT:65000:3\n"
    )
    (route,) = parse_dell(text).routes
    assert route.communities == ["65000:777"]
    assert route.ext_communities == ["RT:65000:1", "SoO:65000:2", "RT:65000:3"]


def test_comware_reads_ext_community():
    text = splice(
        fixture("comware-reference/route6.txt"),
        " State           : valid, external, best, bgp-rib-only",
        " Ext-Community   : <RT: 65000:1>, <SoO: 65000:2>\n"
        " State           : valid, external, best, bgp-rib-only",
    )
    first, second = parse_comware(text).routes
    assert first.ext_communities == ["RT:65000:1", "SoO:65000:2"]
    assert second.ext_communities == []


def test_arcos_reads_ext_community_leaf():
    text = splice(
        fixture("arcos-reference/route4.json"),
        '"community": ["65000:777"]',
        '"community": ["65000:777"], "ext-community": ["route-target:65000:1"]',
    )
    (route,) = parse_arcos(text, "10.0.0.0/16").routes
    assert route.communities == ["65000:777"]
    assert route.ext_communities == ["route-target:65000:1"]


def test_fortinet_reads_extended_community():
    text = splice(
        fixture("fortinet-live/route4.txt"),
        "      Community: 37195:302\n",
        "      Community: 37195:302\n      Extended Community: RT:65000:1\n",
    )
    (route,) = parse_fortinet(text).routes
    assert route.communities == ["37195:302"]
    assert route.ext_communities == ["RT:65000:1"]


def test_panos_reads_extended_community():
    text = splice(
        fixture("firewall-reference/panos-route4.txt"),
        "  Community:                     65535:0\n",
        "  Community:                     65535:0\n  Extended Community:            RT:65000:1\n",
    )
    first, second = parse_panos(text).routes
    assert first.communities == ["65535:0"]
    assert first.ext_communities == ["RT:65000:1"]
    assert second.ext_communities == []


def test_permit_policy_hides_unmatched_ext_communities(monkeypatch):
    params = Params(structured={"communities": {"mode": "permit", "items": [r"^37195:"]}})
    monkeypatch.setattr(bgp_route, "use_state", lambda _: params)
    second = parse_huawei((fixture("huawei-vrpv8-live/route4_vpn_instance.txt"),)).routes[1]
    assert second.communities == []
    assert second.ext_communities == []


def test_deny_policy_hides_route_targets(monkeypatch):
    params = Params(structured={"communities": {"mode": "deny", "items": [r"^(RT|target):"]}})
    monkeypatch.setattr(bgp_route, "use_state", lambda _: params)
    second = parse_huawei((fixture("huawei-vrpv8-live/route4_vpn_instance.txt"),)).routes[1]
    assert second.communities == ["64501:20508", "65001:1000", "65001:1006"]
    assert second.ext_communities == []


def test_name_policy_names_ext_communities(monkeypatch):
    params = Params(structured={"communities": {"mode": "name", "names": {"RT:64501:1": "VPN A"}}})
    monkeypatch.setattr(bgp_route, "use_state", lambda _: params)
    second = parse_huawei((fixture("huawei-vrpv8-live/route4_vpn_instance.txt"),)).routes[1]
    assert second.ext_communities == ["RT:64501:1,VPN A"]


def test_route_lists_each_ext_community_once():
    route = bgp_route.BGPRoute(
        prefix="192.0.2.0/24",
        active=True,
        age=0,
        weight=0,
        med=0,
        local_preference=100,
        as_path=[],
        communities=[],
        ext_communities=["RT:65000:1", "RT:65000:1", "SoO:65000:2"],
        next_hop="192.0.2.1",
        source_rid="",
        peer_rid="",
        rpki_state=3,
    )
    assert route.ext_communities == ["RT:65000:1", "SoO:65000:2"]
