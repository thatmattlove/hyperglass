"""hyperglass Plugins."""

# Local
from .main import register_plugin, init_builtin_plugins, register_all_plugins
from ._input import InputPlugin, InputPluginValidationReturn
from ._output import OutputType, OutputPlugin
from ._manager import InputPluginManager, OutputPluginManager
from ._traceroute import TraceroutePlugin
from ._structured_bgp import StructuredBGPPlugin

__all__ = (
    "init_builtin_plugins",
    "InputPlugin",
    "InputPluginManager",
    "InputPluginValidationReturn",
    "OutputPlugin",
    "OutputPluginManager",
    "OutputType",
    "register_plugin",
    "register_all_plugins",
    "StructuredBGPPlugin",
    "TraceroutePlugin",
)
