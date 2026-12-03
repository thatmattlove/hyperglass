"""Test the committed UI schema against the backend models."""

# Project
from hyperglass.frontend.schema import SCHEMA_FILE, ui_schema, ui_schema_json


def test_committed_schema_is_current():
    """The UI's types are generated from the committed schema, so it must match the models."""
    assert SCHEMA_FILE.read_text() == ui_schema_json(), (
        "hyperglass/ui/types/schema.json is out of date. "
        "Run 'python .tests/ui-types/generate.py' and commit the result."
    )


def test_serialized_fields_are_required():
    """Every field is in the serialized output, so the UI types must not mark one optional."""
    defs = ui_schema()["$defs"]
    hop = defs["TracerouteHop"]
    assert set(hop["required"]) == set(hop["properties"])
    assert "avg_rtt" in hop["required"]


def test_config_uses_aliases_and_responses_do_not():
    """`hyperglass.json` is camelCase; query responses keep the field names."""
    defs = ui_schema()["$defs"]
    assert "primaryAsn" in defs["UIParameters"]["properties"]
    assert "refresh_in" in defs["QueryResponse"]["properties"]
    assert "as_set_origin" in defs["BGPRoute"]["properties"]


def test_validated_values_are_not_nullable():
    """Values the validators always fill are typed as present."""
    defs = ui_schema()["$defs"]
    assert defs["UIParameters"]["properties"]["primaryAsn"]["type"] == "string"
    assert defs["ThemeColors"]["properties"]["primary"]["type"] == "string"


def test_schema_has_no_titles_or_defaults_on_fields():
    """Field titles would each become a named type, and defaults can hold local paths."""
    text = ui_schema_json()
    defs = ui_schema()["$defs"]
    assert all(set(model).isdisjoint({"default", "examples"}) for model in defs.values())
    for model in defs.values():
        for prop in model.get("properties", {}).values():
            assert "title" not in prop
            assert "default" not in prop
    assert "/home/" not in text
