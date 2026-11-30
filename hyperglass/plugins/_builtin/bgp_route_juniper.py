"""Coerce a Juniper route table in XML format to a standard BGP Table structure."""

# Standard Library
import re
from typing import TYPE_CHECKING, Sequence

# Third Party
import xmltodict  # type: ignore
from pydantic import PrivateAttr, ValidationError

# Project
from hyperglass.log import log
from hyperglass.exceptions.private import ParsingError
from hyperglass.models.parsing.juniper import JuniperBGPTable

# Local
from .._output import OutputPlugin

if TYPE_CHECKING:
    # Standard Library
    from collections import OrderedDict

    # Project
    from hyperglass.models.data import OutputDataModel
    from hyperglass.models.api.query import Query

    # Local
    from .._output import OutputType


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


def parse_juniper(output: Sequence[str]) -> "OutputDataModel":  # noqa: C901
    """Parse a Juniper BGP XML response."""
    result = None

    _log = log.bind(plugin=BGPRoutePluginJuniper.__name__)
    for response in output:
        cleaned = clean_xml_output(response)

        try:
            parsed: "OrderedDict" = xmltodict.parse(
                cleaned, force_list=("rt", "rt-entry", "community")
            )
            if "rpc-reply" in parsed.keys():
                if "xnm:error" in parsed["rpc-reply"]:
                    if "message" in parsed["rpc-reply"]["xnm:error"]:
                        err = parsed["rpc-reply"]["xnm:error"]["message"]
                        # Device text is logged, never returned to the client (#539).
                        _log.bind(error=str(err)).error("Device returned an error")
                        raise ParsingError("Device returned an error")

                parsed_base = parsed["rpc-reply"]["route-information"]
            elif "route-information" in parsed.keys():
                parsed_base = parsed["route-information"]

            if "route-table" not in parsed_base:
                continue

            if "rt" not in parsed_base["route-table"]:
                continue

            parsed = parsed_base["route-table"]
            validated = JuniperBGPTable(**parsed)
            bgp_table = validated.bgp_table()

            if result is None:
                result = bgp_table
            else:
                result += bgp_table

        except ParsingError:
            raise

        except xmltodict.expat.ExpatError as err:
            _log.bind(error=str(err)).critical("Failed to decode XML")
            raise ParsingError("Error parsing response data") from err

        except KeyError as err:
            _log.bind(key=str(err)).critical("Missing required key in response")
            raise ParsingError("{key} was not found in the response", key=str(err)) from err

        except ValidationError as err:
            _log.critical(err)
            raise ParsingError(err) from err

        except Exception as err:
            _log.bind(error=repr(err)).critical("Unexpected error parsing response")
            raise ParsingError("Error parsing response data") from err

    return result


class BGPRoutePluginJuniper(OutputPlugin):
    """Coerce a Juniper route table in XML format to a standard BGP Table structure."""

    _hyperglass_builtin: bool = PrivateAttr(True)
    platforms: Sequence[str] = ("juniper",)
    directives: Sequence[str] = (
        "__hyperglass_juniper_bgp_route_table__",
        "__hyperglass_juniper_bgp_aspath_table__",
        "__hyperglass_juniper_bgp_community_table__",
    )

    def process(self, *, output: "OutputType", query: "Query") -> "OutputType":
        """Parse Juniper response if data is a string (and is therefore unparsed)."""
        should_process = all(
            (
                isinstance(output, (list, tuple)),
                query.device.platform in self.platforms,
                query.device.structured_output is True,
                query.device.has_directives(*self.directives),
            )
        )
        if should_process:
            return parse_juniper(output)
        return output
