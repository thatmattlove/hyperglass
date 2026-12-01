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
from ._structured_bgp import _record_fallback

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


class NoHopsError(ValueError):
    """Raised when a traceroute parser finds no hops."""


def run_parser(
    output: t.Union[str, t.Sequence[str]], target: str, source: str, parser: TracerouteParser
) -> TracerouteResult:
    """Parse traceroute output with `parser`.

    Raises the parser's own exception when it fails, and `NoHopsError` when it finds
    no hops. Unlike `ParsingError`, these log nothing when they are raised.
    """
    result = parser(join_output(output), target, source)
    if not result.hops:
        raise NoHopsError("No traceroute hops found")
    return result


def parse_traceroute(
    output: t.Union[str, t.Sequence[str]], target: str, source: str, parser: TracerouteParser
) -> TracerouteResult:
    """Parse traceroute output with `parser`.

    Raises `ParsingError` when the parser fails or finds no hops.
    """
    try:
        return run_parser(output, target, source, parser)
    except ParsingError:
        raise
    except NoHopsError as err:
        raise ParsingError(str(err)) from err
    except Exception as err:
        raise ParsingError("Error parsing traceroute response data") from err


def debug_parser(label: str, parser: TracerouteParser) -> TracerouteParser:
    """Wrap `parser` so it logs its input and its result at debug level."""

    def parse(text: str, target: str, source: str) -> TracerouteResult:
        _log = log.bind(parser=label)
        _log.debug(f"=== {label} TRACEROUTE RAW INPUT ===")
        _log.debug(f"Target: {target}, Source: {source}")
        _log.debug(f"Combined output length: {len(text)}")
        _log.debug(f"First 500 chars: {repr(text[:500])}")
        _log.debug("=== END RAW INPUT ===")
        result = parser(text, target, source)
        _log.debug("=== FINAL STRUCTURED TRACEROUTE RESULT ===")
        _log.debug(f"Parsed {len(result.hops)} traceroute hops")
        for hop in result.hops:
            _log.debug(
                f"Hop {hop.hop_number}: {hop.ip_address or '*'} - RTT: {hop.rtt1 or 'timeout'}"
            )
        _log.debug("=== END STRUCTURED RESULT ===")
        return result

    return parse


class TraceroutePlugin(OutputPlugin):
    """Base class for the built-in traceroute output plugins.

    A subclass implements `parse()`, and `clean()` when the device's text needs cleaning
    in both modes. When `parse()` raises, the plugin logs one warning, counts the
    fallback in `hyperglass_structured_fallbacks_total` and returns the device's text.
    """

    _hyperglass_builtin: bool = PrivateAttr(True)

    def clean(self, output: "OutputType") -> "OutputType":
        """Clean the device's text. Runs whether or not structured output is on."""
        return output

    def parse(
        self, output: t.Union[str, t.Sequence[str]], target: str, source: str
    ) -> TracerouteResult:
        """Parse the device's text. Raise an exception when it cannot be parsed.

        Use `run_parser()` rather than `parse_traceroute()` here: a `ParsingError` logs
        an error line when it is created.
        """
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
        except Exception as err:  # noqa: BLE001 - any parse failure returns the text
            platform = getattr(device, "platform", "")
            log.bind(
                plugin=self.name, device=device.name, platform=platform, error=repr(err)
            ).warning("Traceroute output not parsed, returning text")
            _record_fallback(platform)
            return output
