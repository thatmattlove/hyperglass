"""Shared fields and IPv4/IPv6 rule pairs for built-in directives (#457)."""

# Third Party
import pytest

# Project
from hyperglass.models.directive import Text, RuleWithIPv4, RuleWithIPv6
from hyperglass.defaults.directives import FIELD_DESCRIPTIONS, ip_rules, text_field


def test_ip_rules_builds_one_rule_per_family():
    ipv4, ipv6 = ip_rules(ipv4="show ip {target}", ipv6="show ipv6 {target}")
    assert isinstance(ipv4, RuleWithIPv4)
    assert isinstance(ipv6, RuleWithIPv6)
    assert str(ipv4.condition) == "0.0.0.0/0"
    assert str(ipv6.condition) == "::/0"
    assert ipv4.action == ipv6.action == "permit"
    assert ipv4.commands == ["show ip {target}"]
    assert ipv6.commands == ["show ipv6 {target}"]


def test_ip_rules_matches_hand_written_rules():
    built = ip_rules(
        ipv4={"command": "ping {target} source {source4}", "le": 31},
        ipv6={"command": "ping6 {target} source {source6}", "le": 127},
        vrf_command="ping vrf {vrf} {target}",
    )
    written = [
        RuleWithIPv4(
            condition="0.0.0.0/0",
            action="permit",
            le=31,
            command="ping {target} source {source4}",
            vrf_command="ping vrf {vrf} {target}",
        ),
        RuleWithIPv6(
            condition="::/0",
            action="permit",
            le=127,
            command="ping6 {target} source {source6}",
            vrf_command="ping vrf {vrf} {target}",
        ),
    ]
    assert [type(rule) for rule in built] == [type(rule) for rule in written]
    assert [rule.model_dump() for rule in built] == [rule.model_dump() for rule in written]


def test_ip_rules_shared_fields_apply_to_both_families():
    ipv4, ipv6 = ip_rules(command="show route {target}")
    assert ipv4.commands == ipv6.commands == ["show route {target}"]


def test_ip_rules_rejects_a_field_set_twice():
    with pytest.raises(TypeError):
        ip_rules(ipv4="show ip {target}", command="show route {target}")


def test_text_field_builds_a_new_field_each_time():
    first, second = text_field("target"), text_field("target")
    assert isinstance(first, Text)
    assert first is not second
    assert first == second
    assert first.description == FIELD_DESCRIPTIONS["target"]
