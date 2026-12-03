"""Input query validation model."""

# Standard Library
import typing as t
import hashlib
import secrets
import unicodedata
from datetime import UTC, datetime

# Third Party
from pydantic import Field, BaseModel, ConfigDict, StringConstraints, field_validator
from redis.exceptions import RedisError
from typing_extensions import Annotated

# Project
from hyperglass.log import log
from hyperglass.util import snake_to_camel, repr_from_attrs
from hyperglass.state import use_state
from hyperglass.plugins import InputPluginManager
from hyperglass.exceptions.public import (
    InputInvalid,
    TooManyTargets,
    QueryTypeNotFound,
    QueryLocationNotFound,
)
from hyperglass.exceptions.private import StateError, InputValidationError
from hyperglass.defaults.directives import init_builtin_directives

# Local
from ..directive import Directive
from ..config.devices import Device

QueryLocation = Annotated[str, StringConstraints(strict=True, min_length=1, strip_whitespace=True)]
QueryTarget = Annotated[str, StringConstraints(min_length=1, strip_whitespace=True)]
QueryType = Annotated[str, StringConstraints(strict=True, min_length=1, strip_whitespace=True)]


def resolve_directive_by_name(
    *, devices: t.Iterable[Device], device: Device, directive_id: str
) -> t.Optional[Directive]:
    """Resolve a vendor-specific directive id to `device`'s equivalent directive.

    Builtin directives are vendor-specific by `id` but share a `name` across
    platforms, so a multi-vendor location selection sends one vendor's id to every
    selected device. Match on that shared name.

    A device carries either the plain builtin or its table-output variant, never
    both: its directive list was built with the table variant only for query kinds that
    return structured output on it (#649). Prefer the table variant when the device is
    structured, the plain builtin otherwise, and fall back to whichever it carries. The
    requester's variant carries no signal here.
    """
    source: t.Optional[Directive] = None

    for candidate_device in devices:
        for directive in candidate_device.directives:
            if directive.id == directive_id:
                source = directive
                break
        if source is not None:
            break

    if source is None:
        return None

    candidates = [d for d in device.directives if d.name == source.name]

    if not candidates:
        return None

    # The plain builtin declares `table_output`; the table variant leaves it unset.
    wants_table = bool(getattr(device, "structured_output", False))

    for candidate in candidates:
        if (candidate.table_output is None) == wants_table:
            return candidate

    return candidates[0]


class _DeviceProxy:
    """Tiny proxy object that delegates to the real device.

    Overrides ``structured_output``.
    """

    def __init__(self, real, structured_value: bool) -> None:
        self._real = real
        self.structured_output = structured_value

    def __getattr__(self, name: str):
        return getattr(self._real, name)

    def __repr__(self) -> str:  # pragma: no cover - trivial
        return repr(self._real)


class SimpleQuery(BaseModel):
    """A simple representation of a post-validated query."""

    query_location: str
    query_target: t.Union[t.List[str], str]
    query_type: str

    def __repr_name__(self) -> str:
        """Alias SimpleQuery to Query for clarity in logging."""
        return "Query"


class Query(BaseModel):
    """Validation model for input query parameters."""

    model_config = ConfigDict(extra="allow", alias_generator=snake_to_camel, populate_by_name=True)

    # Device `name` field
    query_location: QueryLocation

    query_target: t.Union[t.List[QueryTarget], QueryTarget]

    # Directive `id` field
    query_type: QueryType

    # Selected values of the directive's optional variables
    query_variables: t.Dict[str, str] = {}
    # Run the query again instead of answering from the cache. Not part of the
    # digest, so a forced query replaces the same cache entry.
    force: bool = Field(
        False,
        description="Run the query on the device again instead of answering from the cache, "
        "if `cache.refresh.enable` is set and the query last ran at least "
        "`cache.refresh.min_interval` seconds ago.",
    )
    _kwargs: t.Dict[str, t.Any]
    # The target as validated, before input plugins transform it.
    _validated_target: t.Union[t.List[str], str, None] = None
    # Whether this query returns structured output, decided once its directive is known.
    _structured_output: t.Optional[bool] = None

    @field_validator("query_target")
    @classmethod
    def validate_query_target_characters(
        cls, value: t.Union[t.List[str], str]
    ) -> t.Union[t.List[str], str]:
        """Reject control characters and line separators in any target (#243).

        A line break inside a target starts a second command on a device CLI, whatever
        the directive's rules allow.
        """
        for target in value if isinstance(value, list) else [value]:
            if any(unicodedata.category(char) in ("Cc", "Cf", "Zl", "Zp") for char in target):
                raise ValueError("Target must not contain control characters")
        return value

    def __init__(self, **data) -> None:
        """Initialize the query with a UTC timestamp at initialization time."""
        super().__init__(**data)
        self._kwargs = data
        self.timestamp = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")

        state = use_state()
        self._state = state

        # Resolve by exact id. matching() is a case-insensitive substring search, so a
        # query for `ping` also matched a custom `ping6` and [0] could pick either.
        query_directives = self.device.directives.filter(self.query_type)

        if len(query_directives) < 1:
            # Builtin directives are vendor-specific by `id` but share a `name` across
            # platforms, so a multi-vendor location selection sends one vendor's id to
            # every selected device. Resolve this device's equivalent by that name.
            fallback = resolve_directive_by_name(
                devices=self._state.devices,
                device=self.device,
                directive_id=self.query_type,
            )

            if fallback is None:
                raise QueryTypeNotFound(query_type=self.query_type)

            self.directive = fallback
            # Re-point `query_type` at the directive that actually runs, so the cache
            # key, the logs and the query summary name a directive this device has.
            self.query_type = fallback.id
        else:
            self.directive = query_directives[0]

        # Decide once whether this query returns structured output, so the command that
        # runs and the plugins that read its output agree (#702).
        self._structured_output = self.device.structured_output
        if not self._structured_output:
            self.use_text_directive()

        self._input_plugin_manager = InputPluginManager()
        self.query_target = self.directive.normalize_target(self.query_target)

        try:
            self.directive.validate_variables(self.query_variables)
            self.validate_query_target()
        except InputValidationError as err:
            raise InputInvalid(**err.kwargs) from err

        self._validated_target = self.query_target
        self.query_target = self.transform_query_target()

    def use_text_directive(self) -> None:
        """Run the plain built-in instead of a table-output variant on a text query.

        The device's directive list is built when the configuration loads, from params
        that could be read then. If params can't be read now, the query returns text
        output, and the table command's output (Juniper XML, FRR or Arista JSON) would
        reach the user unparsed (#702). The built-ins come from the package, not Redis.
        """
        text = init_builtin_directives().text_if_available(self.directive)
        if text is self.directive:
            return
        log.bind(device=self.query_location, directive=text.id).warning(
            "Running the text command because the query returns text output"
        )
        self.directive = text.model_copy(deep=True)
        # As for a directive resolved by name, name the directive that actually runs.
        self.query_type = text.id

    def summary(self) -> SimpleQuery:
        """Summarized and post-validated model of a Query."""
        return SimpleQuery(
            query_location=self.query_location,
            query_target=self.query_target,
            query_type=self.query_type,
        )

    def __repr__(self) -> str:
        """Represent only the query fields."""
        attrs = ("query_location", "query_type", "query_target")
        if self.query_variables:
            attrs = (*attrs, "query_variables")
        return repr_from_attrs(self, attrs)

    def __str__(self) -> str:
        """Alias __str__ to __repr__."""
        return repr(self)

    def digest(self) -> str:
        """Create SHA256 hash digest of model representation."""
        return hashlib.sha256(repr(self).encode()).hexdigest()

    def random(self) -> str:
        """Create a random string to prevent client or proxy caching."""
        return hashlib.sha256(
            secrets.token_bytes(8) + repr(self).encode() + secrets.token_bytes(8)
        ).hexdigest()

    def validate_query_target(self) -> None:
        """Validate a query target after all fields/relationships have been initialized."""
        target = self.query_target
        # A public looking glass can be asked for hundreds of targets in one command.
        # `max_targets` is the cap, including for a client that does not use the form.
        if self.directive.multiple and isinstance(target, list):
            limit = self._state.params.max_targets
            if len(target) > limit:
                raise TooManyTargets(limit=limit)
        # Run config/rule-based validations.
        self.directive.validate_target(target)
        # Run plugin-based validations.
        self._input_plugin_manager.validate(query=self)
        log.bind(query=self.summary()).debug("Validation passed")

    def transform_query_target(self) -> t.Union[t.List[str], str]:
        """Transform a query target based on defined plugins."""
        return self._input_plugin_manager.transform(query=self)

    def dict(self) -> t.Dict[str, t.Union[t.List[str], str]]:
        """Include only public fields."""
        return super().model_dump(include={"query_location", "query_target", "query_type"})

    @property
    def device(self) -> Device:
        """Get this query's device object by query_location."""
        # Return a proxy around the device so we can override
        # structured_output per-request without mutating global state.
        device = self._state.devices[self.query_location]

        if self._structured_output is not None:
            return _DeviceProxy(device, self._structured_output)

        # This is the one decision on whether this query returns structured output: the
        # device's own setting, unless the global `structured.enable_for_*` flag for the
        # query kind opts out. Plugins trust the result.
        try:
            structured = use_state("params").structured
        except (StateError, RedisError) as error:
            # Fail closed: a global opt-out can't be seen, so don't return (and cache)
            # structured output that it may forbid.
            log.bind(device=self.query_location, error=str(error)).warning(
                "Could not read params; returning text output"
            )
            structured = None

        directive = getattr(self, "directive", None)
        if directive is None:
            matches = device.directives.filter(self.query_type)
            directive = matches[0] if len(matches) else None
        query_kind = getattr(directive, "query_kind", self.query_type)

        effective_structured = (
            structured is not None
            and bool(getattr(device, "structured_output", False))
            and structured.enabled_for(query_kind)
        )

        return _DeviceProxy(device, effective_structured)

    @field_validator("query_location")
    def validate_query_location(cls, value):
        """Ensure query_location is defined."""

        devices = use_state("devices")

        if not devices.valid_id_or_name(value):
            raise QueryLocationNotFound(location=value)

        return value

    @field_validator("query_type")
    def validate_query_type(cls, value: t.Any):
        """Ensure a requested query type exists."""
        devices = use_state("devices")
        if any((device.has_directives(value) for device in devices)):
            return value

        raise QueryTypeNotFound(query_type=value)
