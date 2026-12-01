"""Built-in text and table directives come from one definition (#457)."""

# Third Party
import pytest

# Project
from hyperglass.models.directive import Text, RuleWithIPv4, RuleWithIPv6, RuleWithPattern
from hyperglass.defaults.directives import bird, builtin_pair, init_builtin_directives

ROUTE_RULES = [
    RuleWithIPv4(condition="0.0.0.0/0", command="show ip {target}"),
    RuleWithIPv6(condition="::/0", command="show ipv6 {target}", vrf_command="show {vrf} {target}"),
]


def pair(**kwargs):
    return builtin_pair(
        id="__hyperglass_test_bgp_route__",
        name="BGP Route",
        rules=ROUTE_RULES,
        field=Text(description="Target"),
        platforms=["test"],
        **kwargs,
    )


def commands(directive):
    return [(rule.commands, rule.vrf_commands, rule.fallback_commands) for rule in directive.rules]


def test_pair_links_the_table_variant():
    plain, table = pair()
    assert table.id == "__hyperglass_test_bgp_route_table__"
    assert plain.table_output == table.id
    assert table.table_output is None
    assert plain.query_kind == table.query_kind == "bgp_route"


def test_pair_shares_every_field_and_rule_setting():
    plain, table = pair(table_command=lambda command: command + " | json")
    exclude = {"id": True, "table_output": True, "rules": {"__all__": {"commands", "vrf_commands"}}}
    assert plain.model_dump(exclude=exclude) == table.model_dump(exclude=exclude)
    assert [type(rule) for rule in plain.rules] == [type(rule) for rule in table.rules]


def test_pair_without_table_command_runs_the_same_commands():
    plain, table = pair()
    assert commands(plain) == commands(table)


def test_pair_applies_a_function_to_every_command():
    plain, table = pair(table_command=lambda command: command + " | json")
    assert commands(table) == [
        (["show ip {target} | json"], [], []),
        (["show ipv6 {target} | json"], ["show {vrf} {target} | json"], []),
    ]
    assert commands(plain) == [
        (["show ip {target}"], [], []),
        (["show ipv6 {target}"], ["show {vrf} {target}"], []),
    ]


def test_pair_mapping_must_cover_every_command():
    with pytest.raises(KeyError):
        pair(table_command={"show ip {target}": "show ip {target} | json"})


def test_pair_variants_do_not_share_rule_objects():
    plain, table = pair()
    for plain_rule, table_rule in zip(plain.rules, table.rules):
        assert plain_rule is not table_rule
        assert plain_rule.model_fields_set == table_rule.model_fields_set
    assert plain.field is not table.field


def test_pair_rejects_an_id_without_the_closing_marker():
    with pytest.raises(ValueError):
        builtin_pair(id="__hyperglass_test_bgp_route", name="BGP Route", rules=[], field=None)


BUILTINS = init_builtin_directives()
TABLES = {directive.id: directive for directive in BUILTINS if directive.id.endswith("_table__")}
PAIRS = [
    (directive, TABLES[directive.table_output]) for directive in BUILTINS if directive.table_output
]


def test_every_table_directive_has_one_plain_directive():
    linked = [table.id for _, table in PAIRS]
    assert sorted(linked) == sorted(TABLES)


@pytest.mark.parametrize("plain,table", PAIRS, ids=[plain.id for plain, _ in PAIRS])
def test_builtin_pair_differs_only_in_commands(plain, table):
    exclude = {
        "id": True,
        "table_output": True,
        "rules": {"__all__": {"commands", "vrf_commands", "fallback_commands"}},
    }
    assert plain.model_dump(exclude=exclude) == table.model_dump(exclude=exclude)
    assert [type(rule) for rule in plain.rules] == [type(rule) for rule in table.rules]
    for plain_rule, table_rule in zip(plain.rules, table.rules):
        for attr in ("commands", "vrf_commands", "fallback_commands"):
            assert len(getattr(plain_rule, attr)) == len(getattr(table_rule, attr))


def test_bird_text_lists_covering_routes_and_table_the_longest_match():
    for rule in bird.BIRD_BGPRoute.rules:
        assert rule.commands == ['birdc "show route all where {target} ~ net"']
    for rule in bird.BIRD_BGPRouteTable.rules:
        assert rule.commands == ['birdc "show route for {target} all"']
    for directive in (bird.BIRD_BGPASPath, bird.BIRD_BGPCommunity):
        table = next(d for d in BUILTINS if d.id == directive.table_output)
        assert commands(directive) == commands(table)


def test_aspath_pattern_rules_keep_their_conditions():
    plain = next(d for d in BUILTINS if d.id == "__hyperglass_openbgpd_bgp_aspath__")
    table = TABLES[plain.table_output]
    assert all(isinstance(rule, RuleWithPattern) for rule in table.rules)
    assert [rule.condition for rule in plain.rules] == [rule.condition for rule in table.rules]
