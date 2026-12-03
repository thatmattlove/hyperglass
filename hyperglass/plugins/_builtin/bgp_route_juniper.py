"""Coerce a Juniper route table in XML format to a standard BGP Table structure."""

# Standard Library
import re
from typing import TYPE_CHECKING, Any, ClassVar, Optional, Sequence

# Third Party
import xmltodict  # type: ignore
from pydantic import PrivateAttr

# Project
from hyperglass.log import log
from hyperglass.exceptions.private import ParsingError
from hyperglass.models.parsing.juniper import JuniperBGPTable

# Local
from .._structured_bgp import StructuredBGPPlugin

if TYPE_CHECKING:
    # Standard Library
    from collections import OrderedDict

    # Project
    from hyperglass.models.data import BGPRouteTable, OutputDataModel


# Junos prints a CLI banner showing the routing engine or cluster node role on a
# line of its own after the XML reply, for example:
# ```
# <rpc-reply>
# ...
# </rpc-reply>
#
# {master}
# ```
#
# Forms include `{master}`, `{backup}`, `{master:0}`, `{linecard:2}`,
# `{master:member0-re0}` (virtual chassis) and `{primary:node0}`,
# `{secondary-hold:node1}` (chassis cluster). Only a whole line holding nothing
# but such a banner is removed: braces inside XML text, such as an AS_SET in an
# AS path (`65000 {13335 64512} I`) or a device error message, are kept. The
# role must start with a letter, so a line holding only an AS_SET such as
# `{13335}` is never taken for a banner.
BANNER_PATTERN = re.compile(r"\{[A-Za-z][\w.-]*(?::[\w.-]+)?\}")


def clean_xml_output(output: str) -> str:
    """Remove Junos CLI banner lines and blank lines from output."""
    lines = (line.strip() for line in output.splitlines())
    return "\n".join(line for line in lines if line and not BANNER_PATTERN.fullmatch(line))


def parse_juniper(output: Sequence[str]) -> "OutputDataModel":
    """Parse a Juniper BGP XML response."""
    return BGPRoutePluginJuniper.parse_output(output)


class BGPRoutePluginJuniper(StructuredBGPPlugin):
    """Coerce a Juniper route table in XML format to a standard BGP Table structure."""

    _hyperglass_builtin: bool = PrivateAttr(True)
    text_fallback: ClassVar[bool] = False
    platforms: Sequence[str] = ("juniper",)
    directives: Sequence[str] = (
        "__hyperglass_juniper_bgp_route_table__",
        "__hyperglass_juniper_bgp_aspath_table__",
        "__hyperglass_juniper_bgp_community_table__",
    )

    @classmethod
    def parse_response(cls, response: str, **_: Any) -> Optional["BGPRouteTable"]:
        """Parse one Junos `show route ... | display xml` response."""
        parsed: "OrderedDict" = xmltodict.parse(
            clean_xml_output(response), force_list=("rt", "rt-entry", "community")
        )
        if "rpc-reply" in parsed.keys():
            if "xnm:error" in parsed["rpc-reply"]:
                if "message" in parsed["rpc-reply"]["xnm:error"]:
                    err = parsed["rpc-reply"]["xnm:error"]["message"]
                    # Device text is logged, never returned to the client (#539).
                    log.bind(plugin=cls.__name__, error=str(err)).error("Device returned an error")
                    raise ParsingError("Device returned an error")

            parsed_base = parsed["rpc-reply"]["route-information"]
        elif "route-information" in parsed.keys():
            parsed_base = parsed["route-information"]

        if "route-table" not in parsed_base:
            return None

        if "rt" not in parsed_base["route-table"]:
            return None

        return JuniperBGPTable(**parsed_base["route-table"]).bgp_table()
