"""Built-in hyperglass directives."""

# Standard Library
import copy
import typing as t
import pkgutil
import importlib
from pathlib import Path

# Project
from hyperglass.log import log
from hyperglass.models.directive import Rule, Directives, BuiltinDirective

TableCommand = t.Union[t.Callable[[str], str], t.Mapping[str, str]]


def builtin_pair(
    *,
    id: str,
    rules: t.Sequence[Rule],
    table_command: t.Optional[TableCommand] = None,
    **fields: t.Any,
) -> t.Tuple[BuiltinDirective, BuiltinDirective]:
    """Build a built-in directive and its table-output variant from one definition.

    Both variants share every field and every rule setting. The table variant's id is the
    plain id with `_table__` in place of the closing `__`, and the plain variant names it in
    `table_output`. Each table command is the plain command passed through `table_command`:
    a function, or a mapping that holds every plain command. Without `table_command`, both
    variants run the same commands and only the output plugin differs.
    """
    if not id.endswith("__"):
        raise ValueError(f"Built-in directive id '{id}' does not end with '__'")
    table_id = id[: -len("__")] + "_table__"

    if table_command is None:
        convert: t.Callable[[str], str] = str
    elif isinstance(table_command, t.Mapping):
        convert = table_command.__getitem__
    else:
        convert = table_command

    table_rules = [
        rule.model_copy(
            deep=True,
            update={
                attr: [convert(command) for command in getattr(rule, attr)]
                for attr in ("commands", "vrf_commands", "fallback_commands")
                if getattr(rule, attr)
            },
        )
        for rule in rules
    ]
    plain = BuiltinDirective(id=id, rules=list(rules), table_output=table_id, **fields)
    table = BuiltinDirective(id=table_id, rules=table_rules, **copy.deepcopy(fields))
    return plain, table


def init_builtin_directives() -> "Directives":
    """Find all directives and register them with global state manager."""
    directives_dir = Path(__file__).parent
    directives = ()
    for _, name, __ in pkgutil.iter_modules([directives_dir]):
        module = importlib.import_module(f"hyperglass.defaults.directives.{name}")

        if not all((hasattr(module, "__all__"), len(getattr(module, "__all__", ())) > 0)):
            # Warn if there is no __all__ export or if it is empty.
            log.warning("Module '{!s}' is missing an '__all__' export", module)

        exports = (getattr(module, p) for p in module.__all__ if hasattr(module, p))
        directives += (*exports,)
    return Directives(*directives)
