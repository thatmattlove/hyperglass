"""Shared steps for the built-in traceroute output plugins."""

# Standard Library
import typing as t

# Third Party
from pydantic import PrivateAttr

# Project
from hyperglass.log import log
from hyperglass.exceptions.private import ParsingError
from hyperglass.models.data.traceroute import TracerouteResult

# Local
from ._output import OutputPlugin

if t.TYPE_CHECKING:
    # Project
    from hyperglass.models.api.query import Query

    # Local
    from ._output import OutputType

TracerouteParser = t.Callable[[str, str, str], TracerouteResult]


def join_output(output: t.Union[str, t.Sequence[str]]) -> str:
    """Join the device's responses into one text."""
    if isinstance(output, str):
        return output
    return "\n".join(output)


def parse_traceroute(
    output: t.Union[str, t.Sequence[str]], target: str, source: str, parser: TracerouteParser
) -> TracerouteResult:
    """Parse traceroute output with `parser`.

    Raises `ParsingError` when the parser fails or finds no hops.
    """
    text = join_output(output)
    try:
        result = parser(text, target, source)
    except ParsingError:
        raise
    except Exception as err:
        raise ParsingError("Error parsing traceroute response data") from err
    if not result.hops:
        raise ParsingError("No traceroute hops found")
    return result


class TraceroutePlugin(OutputPlugin):
    """Base class for the built-in traceroute output plugins.

    A subclass implements `parse()`, and `clean()` when the device's text needs cleaning
    in both modes. When the output cannot be parsed, the plugin returns the device's text.
    """

    _hyperglass_builtin: bool = PrivateAttr(True)

    def clean(self, output: "OutputType") -> "OutputType":
        """Clean the device's text. Runs whether or not structured output is on."""
        return output

    def parse(
        self, output: t.Union[str, t.Sequence[str]], target: str, source: str
    ) -> TracerouteResult:
        """Parse the device's text. Raise `ParsingError` when it cannot be parsed."""
        raise NotImplementedError

    def process(self, *, output: "OutputType", query: "Query") -> "OutputType":
        """Parse when structured output is on for this query, otherwise return text."""
        output = self.clean(output)
        device = getattr(query, "device", None)
        # `Query.device` already decided whether structured output is on for this query.
        if device is None or not device.structured_output:
            return output
        try:
            return self.parse(output, str(query.query_target), device.name)
        except ParsingError as err:
            log.bind(
                plugin=self.name, device=device.name, error=repr(err.__cause__ or err)
            ).warning("Traceroute output not parsed, returning text")
            return output
