"""The shared platform families leave every plugin and check matching the same platforms."""

# Standard Library
import pkgutil
import importlib
from inspect import isclass, getmembers
from pathlib import Path

# Third Party
import pytest
from netmiko.ssh_dispatcher import CLASS_MAPPER  # type: ignore

# Project
from hyperglass import constants
from hyperglass.util import normalize_platform
from hyperglass.plugins import _builtin
from hyperglass.plugins._input import InputPlugin
from hyperglass.plugins._output import OutputPlugin
from hyperglass.util.validation import ALL_DEVICE_TYPES, validate_platform
from hyperglass.execution.drivers import ssh_netmiko

# The platforms each built-in input and output plugin matched before the families were shared.
# The traceroute plugins are pinned in TRACEROUTE_PLATFORMS.
PLUGIN_PLATFORMS = {
    "BGPRoutePluginAOSCX": ("aruba_aoscx",),
    "BGPRoutePluginArcOS": ("arrcus_arcos",),
    "BGPRoutePluginArista": ("arista_eos",),
    "BGPRoutePluginBird": ("bird",),
    "BGPRoutePluginCiscoIOS": ("cisco_ios", "cisco_xr", "cisco_nxos"),
    "BGPRoutePluginComware": ("hp_comware",),
    "BGPRoutePluginDell": ("dell_force10", "dell_os10"),
    "BGPRoutePluginExtremeEXOS": ("extreme_exos",),
    "BGPRoutePluginFortinet": ("fortinet",),
    "BGPRoutePluginFrr": ("frr", "vyos", "sonic", "cumulus_linux"),
    "BGPRoutePluginHuawei": ("huawei", "huawei_vrpv8"),
    "BGPRoutePluginJuniper": ("juniper",),
    "BGPRoutePluginOcNOS": ("ipinfusion_ocnos",),
    "BGPRoutePluginOpenBGPD": ("openbgpd",),
    "BGPRoutePluginPANOS": ("paloalto_panos",),
    "BGPSTRRoutePluginHuawei": ("huawei", "huawei_vrpv8"),
    "BGPSTRRoutePluginMikrotik": ("mikrotik_routeros", "mikrotik_switchos", "mikrotik"),
    "MikrotikGarbageOutput": ("mikrotik_routeros", "mikrotik_switchos", "mikrotik"),
    "RemoveCommand": (),
    "ZBgpRouteEnrichment": (),
}

# The platforms the Huawei and MikroTik traceroute plugins matched before the families were shared.
TRACEROUTE_PLATFORMS = {
    "TraceroutePluginHuawei": ("huawei", "huawei_vrpv8"),
    "TraceroutePluginMikrotik": ("mikrotik_routeros", "mikrotik_switchos", "mikrotik"),
}

CISCO_DIRECTIVES = tuple(
    f"__hyperglass_{platform}_bgp_{kind}_table__"
    for platform in ("cisco_ios", "cisco_xr", "cisco_nxos")
    for kind in ("route", "aspath", "community")
)


def _builtin_platform_plugins():
    plugins = {}
    for _, module_name, _ in pkgutil.iter_modules([str(Path(_builtin.__file__).parent)]):
        if module_name.startswith(("trace_route_", "traceroute_")):
            continue
        module = importlib.import_module(f"hyperglass.plugins._builtin.{module_name}")
        for class_name, obj in getmembers(module, isclass):
            if obj.__module__ == module.__name__ and issubclass(obj, (InputPlugin, OutputPlugin)):
                plugins[class_name] = obj
    return plugins


def test_families():
    """Each family holds the platform keys that the copies it replaces held."""
    assert constants.JUNIPER_PLATFORMS == ("juniper", "juniper_junos")
    assert constants.HUAWEI_PLATFORMS == ("huawei", "huawei_vrpv8")
    assert constants.MIKROTIK_PLATFORMS == ("mikrotik_routeros", "mikrotik_switchos")
    assert constants.CISCO_PLATFORMS == ("cisco_ios", "cisco_xr", "cisco_nxos")
    assert constants.TARGET_FORMAT_SPACE == ("huawei", "huawei_vrpv8")


def test_builtin_plugin_platforms():
    """Every built-in plugin matches the same platforms, in the same order, as before."""
    plugins = _builtin_platform_plugins()
    assert set(plugins) == set(PLUGIN_PLATFORMS)
    for name, plugin in plugins.items():
        assert tuple(plugin.model_fields["platforms"].default) == PLUGIN_PLATFORMS[name], name


@pytest.mark.parametrize(("name", "platforms"), TRACEROUTE_PLATFORMS.items())
def test_traceroute_plugin_platforms(name, platforms):
    """The Huawei and MikroTik traceroute plugins match the same platforms, in the same order."""
    plugin = getattr(_builtin, name)
    assert tuple(plugin.model_fields["platforms"].default) == platforms


def test_cisco_plugin_directives():
    """The Cisco plugin's directives are still built from the three Cisco platforms."""
    directives = _builtin.BGPRoutePluginCiscoIOS.model_fields["directives"].default
    assert tuple(directives) == CISCO_DIRECTIVES


def test_netmiko_mikrotik_arguments():
    """Only the two RouterOS platforms get the MikroTik connection and read arguments."""
    assert ssh_netmiko.netmiko_device_globals == {
        "mikrotik_routeros": {"global_cmd_verify": False, "global_delay_factor": 1},
        "mikrotik_switchos": {"global_cmd_verify": False, "global_delay_factor": 1},
    }
    assert ssh_netmiko.netmiko_device_send_args == {
        "mikrotik_routeros": {"last_read": 5.0},
        "mikrotik_switchos": {"last_read": 5.0},
    }
    routeros, switchos = ssh_netmiko.netmiko_device_globals.values()
    assert routeros is not switchos


def test_all_device_types():
    """The device types are the driver platforms and the Netmiko device types."""
    assert ALL_DEVICE_TYPES == {*constants.DRIVER_MAP.keys(), *CLASS_MAPPER.keys()}
    assert validate_platform("http") == (True, "hyperglass_http_client")
    assert validate_platform("cisco_ios") == (True, "netmiko")
    assert validate_platform("not_a_platform") == (False, None)


@pytest.mark.parametrize(
    ("platform", "expected"),
    [
        *constants.SCRAPE_HELPERS.items(),
        ("juniper", "juniper"),
        ("cisco_ios", "cisco_ios"),
        (None, None),
    ],
)
def test_normalize_platform(platform, expected):
    """An alias becomes its platform key, and any other value is returned unchanged."""
    assert normalize_platform(platform) == expected
