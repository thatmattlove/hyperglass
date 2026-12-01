"""Shared result loop and failure policy for structured BGP route plugins."""

# Standard Library
import typing as t

# Project
from hyperglass.log import log
from hyperglass.exceptions.private import ParsingError

# Local
from ._output import OutputPlugin

if t.TYPE_CHECKING:
    # Project
    from hyperglass.types import Series
    from hyperglass.models.data import BGPRouteTable
    from hyperglass.models.api.query import Query

    # Local
    from ._output import OutputType


def _record_fallback(platform: str) -> None:
    """Count a parse failure that returned text, so it stays visible in the metrics."""
    try:
        # Imported here: prometheus_client must not be imported before the metrics
        # directory is prepared, and importing `hyperglass.api` reads state.
        # Project
        from hyperglass.api.metrics import record_structured_fallback
    except Exception as error:  # noqa: BLE001 - metrics are best-effort
        log.bind(error=str(error)).debug("Failed to record metric")
        return
    record_structured_fallback(platform)


class StructuredBGPPlugin(OutputPlugin):
    """Turn a device's BGP route output into one `BGPRouteTable`.

    A vendor plugin implements `parse_response()` for one response. This class
    loops over the device's responses, merges their tables and applies one
    failure policy:

    - Any error in `parse_response()` becomes a `ParsingError`.
    - `text_fallback = True` (the default) is for platforms whose structured
      command prints readable text. A parse failure returns that text, as a text
      query would.
    - `text_fallback = False` is for platforms whose structured command prints
      JSON or XML. A parse failure raises the `ParsingError`, so machine output
      never reaches the user as text.

    A response that holds no routes returns `None`. With no routes in any
    response, the plugin returns `None` and the query reports an empty result.
    """

    text_fallback: t.ClassVar[bool] = True
    # Parse all responses as one text instead of one table per response.
    join_responses: t.ClassVar[bool] = False

    @classmethod
    def parse_response(
        cls, response: str, *, vrf: str, platform: str
    ) -> t.Optional["BGPRouteTable"]:
        """Parse one device response. Return `None` when it holds no routes."""
        raise NotImplementedError

    @classmethod
    def parse_output(
        cls,
        output: t.Union[str, "Series[str]"],
        *,
        vrf: str = "default",
        platform: str = "",
    ) -> t.Optional["BGPRouteTable"]:
        """Parse every response and merge the tables, or raise `ParsingError`."""
        responses = [output] if isinstance(output, str) else list(output)
        if cls.join_responses:
            responses = ["\n".join(responses)]

        _log = log.bind(plugin=cls.__name__)
        result = None
        for response in responses:
            try:
                table = cls.parse_response(response, vrf=vrf, platform=platform)
            except ParsingError:
                raise
            except Exception as err:
                _log.bind(error=repr(err)).critical("Failed to parse response data")
                raise ParsingError("Error parsing response data") from err
            if table is None:
                continue
            result = table if result is None else result + table
        return result

    def process_text(self, *, output: "OutputType", query: "Query") -> "OutputType":
        """Handle output when the query does not return structured data."""
        return output

    def process(self, *, output: "OutputType", query: "Query") -> "OutputType":
        """Parse unparsed output when the query returns structured data."""
        if not isinstance(output, (str, list, tuple)):
            return output
        if not query.device.structured_output:
            return self.process_text(output=output, query=query)
        try:
            return self.parse_output(
                output,
                vrf=getattr(query.device, "vrf", None) or "default",
                platform=getattr(query.device, "platform", ""),
            )
        except ParsingError:
            if not self.text_fallback:
                raise
            platform = getattr(query.device, "platform", "")
            log.bind(plugin=self.name, platform=platform).warning(
                "Returning device text after a parse failure"
            )
            _record_fallback(platform)
            return output
