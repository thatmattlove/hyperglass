"""Parse MikroTik traceroute output to structured data."""

# Standard Library
import typing as t

# Project
from hyperglass.log import log
from hyperglass.settings import Settings
from hyperglass.constants import MIKROTIK_PLATFORMS
from hyperglass.models.data.traceroute import TracerouteResult
from hyperglass.models.parsing.mikrotik import MikrotikTracerouteTable

# Local
from .._traceroute import TraceroutePlugin, run_parser, join_output, parse_traceroute

if t.TYPE_CHECKING:
    # Local
    from .._output import OutputType


def _clean_traceroute_only(
    output: t.Union[str, t.Sequence[str]],
) -> t.Union[str, t.Tuple[str, ...]]:
    """Clean traceroute output using MikrotikGarbageOutput plugin."""
    # Local
    from .mikrotik_garbage_output import MikrotikGarbageOutput

    out_list = [output] if isinstance(output, str) else list(output)
    cleaner = MikrotikGarbageOutput()

    cleaned_list: t.List[str] = []
    for piece in out_list:
        try:
            cleaned_piece = cleaner._clean_traceroute_output(piece)
        except Exception:
            cleaned_piece = piece
        cleaned_list.append(cleaned_piece)

    if isinstance(output, str):
        return cleaned_list[0] if cleaned_list else ""
    return tuple(cleaned_list)


def _parse_table(text: str, target: str, source: str) -> TracerouteResult:
    _log = log.bind(plugin=TraceroutePluginMikrotik.__name__)
    if Settings.debug:
        _log.debug(
            "Parsing cleaned traceroute input", target=target, source=source, length=len(text)
        )
    validated = MikrotikTracerouteTable.parse_text(text, target, source)
    result = validated.traceroute_result()
    result.raw_output = text
    if Settings.debug:
        _log.debug(
            "Parsed traceroute result",
            hops=len(validated.hops),
            target=result.target,
            source=result.source,
        )
    return result


def parse_mikrotik_traceroute(
    output: t.Union[str, t.Sequence[str]], target: str, source: str
) -> TracerouteResult:
    """Parse a cleaned MikroTik traceroute text response."""
    return parse_traceroute(output, target, source, _parse_table)


class TraceroutePluginMikrotik(TraceroutePlugin):
    """Convert MikroTik traceroute output to structured format."""

    platforms: t.Sequence[str] = (*MIKROTIK_PLATFORMS, "mikrotik")
    directives: t.Sequence[str] = ("__hyperglass_mikrotik_traceroute__",)

    def clean(self, output: "OutputType") -> "OutputType":
        """Remove paging artifacts and repeated tables, in both modes."""
        if Settings.debug:
            log.bind(plugin=self.name).debug("Router raw output:\n{}", join_output(output))
        return _clean_traceroute_only(output)

    def parse(
        self, output: t.Union[str, t.Sequence[str]], target: str, source: str
    ) -> TracerouteResult:
        """Parse cleaned MikroTik traceroute output."""
        return run_parser(output, target, source, _parse_table)
