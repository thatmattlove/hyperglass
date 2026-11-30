"""Validate the `ssh_legacy_algorithms` device setting (#418)."""

# Third Party
import pytest

# Project
from hyperglass.exceptions.private import ConfigError
from hyperglass.models.config.devices import Device

ATTRS = {"source4": "192.0.2.1", "source6": "2001:db8::1"}


def _device(platform, **kwargs):
    return Device(
        name="lab",
        address="192.0.2.10",
        credential={"username": "lg", "password": "lg"},
        platform=platform,
        attrs=ATTRS,
        **kwargs,
    )


def test_legacy_algorithms_default_off():
    assert _device("cisco_ios").ssh_legacy_algorithms is False


@pytest.mark.parametrize("platform", ["cisco_ios", "extreme_exos"])
def test_legacy_algorithms_opt_in(platform):
    assert _device(platform, ssh_legacy_algorithms=True).ssh_legacy_algorithms is True


@pytest.mark.parametrize(
    "platform,kwargs",
    [
        ("cisco_ios_telnet", {}),
        ("cisco_ios_serial", {}),
        ("cisco_ios", {"driver_config": {"device_type": "cisco_ios_telnet"}}),
        ("cisco_ios", {"driver_config": {"device_type": "cisco_ios_serial"}}),
        ("http", {}),
        ("cisco_ios", {"driver": "hyperglass_http_client"}),
    ],
)
def test_legacy_algorithms_need_ssh(platform, kwargs):
    with pytest.raises(ConfigError, match="does not connect over SSH"):
        _device(platform, ssh_legacy_algorithms=True, **kwargs)


def test_proxy_legacy_algorithms():
    # Project
    from hyperglass.models.config.proxy import Proxy

    credential = {"username": "lg", "password": "lg"}
    assert (
        Proxy(
            address="192.0.2.1", platform="linux_ssh", credential=credential
        ).ssh_legacy_algorithms
        is False
    )
    proxy = Proxy(
        address="192.0.2.1", platform="linux_ssh", credential=credential, ssh_legacy_algorithms=True
    )
    assert proxy.ssh_legacy_algorithms is True
