"""Join wrapped OS9 IPv6 RTT lines before standard traceroute parsing."""

# Standard Library
import re
import typing as t

# Project
from hyperglass.models.data.traceroute import TracerouteResult

# Local
from .._traceroute import join_output
from .trace_route_standard import TraceroutePluginStandard


class TraceroutePluginOS9(TraceroutePluginStandard):
    """Keep OS9 continuation handling scoped to the OS9 directive."""

    platforms: t.Sequence[str] = ("dell_force10",)
    directives: t.Sequence[str] = ("__hyperglass_dell_force10_traceroute__",)

    def parse(
        self, output: t.Union[str, t.Sequence[str]], target: str, source: str
    ) -> TracerouteResult:
        """Join wrapped RTT lines, parse, and keep the device's original text."""
        text = join_output(output)
        normalized = re.sub(
            r"(^\s*\d+[ \t]+\S+)[ \t]*\n[ \t]+((?:\d+\.\d+[ \t]+ms[ \t]*){1,3})",
            r"\1 \2",
            text,
            flags=re.MULTILINE,
        )
        normalized = re.sub(r"^\d+ hops max[^\n]*\n?", "", normalized, flags=re.MULTILINE)
        result = super().parse(normalized, target, source)
        result.raw_output = text
        return result
