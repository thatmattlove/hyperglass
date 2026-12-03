"""JSON schema of the data the UI receives from the backend.

The UI's TypeScript types are generated from this schema, so they follow the
Pydantic models instead of being kept in step by hand. The schema covers the UI
parameters written to `hyperglass.json` and the query response the UI renders.

`hyperglass/ui/types/schema.json` holds the committed copy, and
`hyperglass/ui/types/generated.ts` the types generated from it. Regenerate both
from the repository root after a change to one of these models:

    python .tests/ui-types/generate.py
"""

# Standard Library
import json
import typing as t
from pathlib import Path

# Third Party
from pydantic import BaseModel
from pydantic.json_schema import JsonSchemaMode, GenerateJsonSchema, models_json_schema

SCHEMA_FILE = Path(__file__).parent.parent / "ui" / "types" / "schema.json"


class _SerializedSchema(GenerateJsonSchema):
    """Schema of a model as serialized, with every field it writes marked required.

    The UI receives the backend's serialized output, which includes every field,
    defaults too. Pydantic's serialization schema still marks a field with a
    default as optional, which would type every such field as possibly missing.
    """

    def field_is_required(self, field: t.Any, total: bool) -> bool:
        """Mark every serialized field as required."""
        if self.mode == "serialization":
            return True
        return super().field_is_required(field, total)


def _defs(models: t.Sequence[t.Type[BaseModel]], *, by_alias: bool) -> t.Dict[str, t.Any]:
    mode: JsonSchemaMode = "serialization"
    _, schema = models_json_schema(
        [(model, mode) for model in models],
        by_alias=by_alias,
        schema_generator=_SerializedSchema,
    )
    return schema.get("$defs", {})


def _clean(value: t.Any, *, named: bool = False) -> t.Any:
    """Prepare a schema for the TypeScript generator.

    Drop property titles, which the generator would turn into a named type each,
    and rewrite tuples from `prefixItems` to the `items` list it understands.
    Drop defaults and examples: types do not use them, and some defaults are
    paths in the installed package, which differ between checkouts.
    """
    if isinstance(value, list):
        return [_clean(item) for item in value]
    if not isinstance(value, dict):
        return value
    cleaned = {}
    for key, item in value.items():
        if key in ("default", "examples", "example") or (key == "title" and not named):
            continue
        if key == "properties":
            cleaned[key] = {name: _clean(prop) for name, prop in item.items()}
        elif key == "$defs":
            cleaned[key] = {name: _clean(sub, named=True) for name, sub in item.items()}
        else:
            cleaned[key] = _clean(item)
    if "prefixItems" in cleaned:
        cleaned["items"] = cleaned.pop("prefixItems")
    return cleaned


def ui_schema() -> t.Dict[str, t.Any]:
    """Return the JSON schema the UI's TypeScript types are generated from."""
    # Project
    from hyperglass.models.ui import UIParameters
    from hyperglass.models.api.response import QueryResponse
    from hyperglass.models.data.bgp_route import BGPRouteTable
    from hyperglass.models.data.traceroute import TracerouteResult

    # `hyperglass.json` is written with field aliases (camelCase). Query
    # responses, and the structured output in them, keep the field names.
    config = (UIParameters,)
    responses = (QueryResponse, BGPRouteTable, TracerouteResult)
    defs = _defs(config, by_alias=True)
    for name, schema in _defs(responses, by_alias=False).items():
        if name in defs and defs[name] != schema:
            raise ValueError(f"'{name}' is in the UI schema twice, with and without aliases")
        defs[name] = schema

    roots = [*config, *responses]
    return _clean(
        {
            "title": "UISchema",
            "description": "Every model the UI receives from the backend.",
            "anyOf": [{"$ref": f"#/$defs/{model.__name__}"} for model in roots],
            "$defs": dict(sorted(defs.items())),
        },
        named=True,
    )


def ui_schema_json() -> str:
    """Return the UI schema as the text of the committed `schema.json`."""
    return json.dumps(ui_schema(), indent=2, sort_keys=True) + "\n"
