"""Opt-in SHA-1 SSH algorithms for devices that offer nothing newer (#418)."""

# Standard Library
import socket
import threading
from types import SimpleNamespace
from unittest.mock import Mock

# Third Party
import pytest
import paramiko
from netmiko.cisco import CiscoIosSSH  # type: ignore
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
)

# Project
from hyperglass.execution.drivers import ssh_netmiko
from hyperglass.execution.drivers._legacy_ssh import (
    LEGACY_KEX,
    LegacyRSAKey,
    KexGroup1SHA1,
    KexGroup14SHA1,
    LegacyTransport,
    load_legacy_pkey,
    legacy_session_class,
)

LEGACY_NAMES = (*LEGACY_KEX, "ssh-rsa")
PARAMS = SimpleNamespace(request_timeout=90, logging=SimpleNamespace(session_log=False))


def _rsa_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def test_paramiko_default_offers_no_legacy_algorithms():
    """The pinned paramiko leaves SHA-1 kex and `ssh-rsa` off, and hyperglass does not change it."""
    offered = (
        *paramiko.Transport._preferred_kex,
        *paramiko.Transport._preferred_keys,
        *paramiko.Transport._preferred_pubkeys,
    )
    assert not set(LEGACY_NAMES) & set(offered)
    assert "ssh-rsa" not in paramiko.RSAKey.HASHES


def test_legacy_transport_offers_legacy_algorithms_last():
    assert LegacyTransport._preferred_kex[: len(paramiko.Transport._preferred_kex)] == (
        paramiko.Transport._preferred_kex
    )
    assert LegacyTransport._preferred_kex[-3:] == (
        "diffie-hellman-group-exchange-sha1",
        "diffie-hellman-group14-sha1",
        "diffie-hellman-group1-sha1",
    )
    assert LegacyTransport._preferred_keys[-1] == "ssh-rsa"
    assert LegacyTransport._key_info["ssh-rsa"] is LegacyRSAKey
    assert KexGroup14SHA1.P.bit_length() == 2048
    assert KexGroup1SHA1.P.bit_length() == 1024


def test_disabled_algorithms_still_apply():
    left, right = socket.socketpair()
    try:
        transport = LegacyTransport(
            left, disabled_algorithms={"kex": ["diffie-hellman-group1-sha1"]}
        )
        assert "diffie-hellman-group14-sha1" in transport.preferred_kex
        assert "diffie-hellman-group1-sha1" not in transport.preferred_kex
    finally:
        left.close()
        right.close()


@pytest.mark.parametrize(
    "extensions,first", [({}, "ssh-rsa"), ({"server-sig-algs": b"rsa-sha2-512"}, "ssh-ed25519")]
)
def test_rsa_login_uses_ssh_rsa_only_without_server_sig_algs(extensions, first):
    left, right = socket.socketpair()
    try:
        transport = LegacyTransport(left)
        transport.server_extensions = extensions
        assert transport.preferred_pubkeys[0] == first
        assert "ssh-rsa" in transport.preferred_pubkeys
    finally:
        left.close()
        right.close()


def test_legacy_rsa_key_signs_and_verifies_ssh_rsa():
    key = LegacyRSAKey(key=_rsa_key())
    signature = key.sign_ssh_data(b"exchange hash", "ssh-rsa")
    signature.rewind()
    assert signature.get_text() == "ssh-rsa"
    public = LegacyRSAKey(msg=paramiko.Message(key.asbytes()))
    assert public.verify_ssh_sig(b"exchange hash", paramiko.Message(signature.asbytes()))
    stock = paramiko.RSAKey(msg=paramiko.Message(key.asbytes()))
    assert not stock.verify_ssh_sig(b"exchange hash", paramiko.Message(signature.asbytes()))


def test_load_legacy_pkey(tmp_path):
    path = tmp_path / "id_rsa"
    pem = _rsa_key().private_bytes(Encoding.PEM, PrivateFormat.TraditionalOpenSSL, NoEncryption())
    path.write_bytes(pem)
    assert isinstance(load_legacy_pkey(str(path)), LegacyRSAKey)
    path.write_text("not a key")
    assert load_legacy_pkey(str(path)) is None


def test_legacy_key_args_only_when_set(tmp_path):
    path = tmp_path / "id_rsa"
    pem = _rsa_key().private_bytes(Encoding.PEM, PrivateFormat.TraditionalOpenSSL, NoEncryption())
    path.write_bytes(pem)
    kwargs = {"key_file": path}
    assert ssh_netmiko.legacy_key_args(kwargs, False) == {}
    assert isinstance(ssh_netmiko.legacy_key_args(kwargs, True)["pkey"], LegacyRSAKey)


class _Server(paramiko.ServerInterface):
    pass


def _handshake(client_class, kex):
    """Run a key exchange against an in-process server that offers only `kex` and `ssh-rsa`.

    The handshake can only succeed on `kex`, so success proves the client negotiated it.
    """
    left, right = socket.socketpair()
    server = LegacyTransport(right)
    server._preferred_kex = (kex,)
    server._preferred_keys = ("ssh-rsa",)
    server.add_server_key(LegacyRSAKey(key=_rsa_key()))
    client = client_class(left)
    ready = threading.Event()
    server.start_server(ready, server=_Server())
    try:
        client.start_client(timeout=10)
        return client.host_key_type
    finally:
        client.close()
        server.close()


@pytest.mark.parametrize("kex", ["diffie-hellman-group14-sha1", "diffie-hellman-group1-sha1"])
def test_legacy_transport_negotiates_with_a_legacy_only_server(kex):
    assert _handshake(LegacyTransport, kex) == "ssh-rsa"


def test_default_transport_refuses_a_legacy_only_server():
    with pytest.raises(paramiko.SSHException):
        _handshake(paramiko.Transport, "diffie-hellman-group14-sha1")


def test_legacy_session_class_passes_the_transport_to_paramiko():
    kwargs = {
        "device_type": "cisco_ios",
        "host": "192.0.2.10",
        "username": "lg",
        "password": "lg",
        "auto_connect": False,
    }
    legacy = legacy_session_class(CiscoIosSSH)
    assert legacy is legacy_session_class(CiscoIosSSH)
    assert issubclass(legacy, CiscoIosSSH)
    assert legacy(**kwargs)._connect_params_dict()["transport_factory"] is LegacyTransport
    assert "transport_factory" not in CiscoIosSSH(**kwargs)._connect_params_dict()


@pytest.mark.parametrize("legacy", [False, True])
def test_open_session_uses_legacy_class_only_when_set(monkeypatch, legacy):
    connect_handler = Mock()
    base = Mock(name="CiscoIosSSH")
    monkeypatch.setattr(ssh_netmiko, "ConnectHandler", connect_handler)
    monkeypatch.setattr(ssh_netmiko, "ssh_dispatcher", Mock(return_value=CiscoIosSSH))
    monkeypatch.setattr(ssh_netmiko, "legacy_session_class", Mock(return_value=base))
    kwargs = {"device_type": "cisco_ios", "host": "192.0.2.10"}
    ssh_netmiko.open_session(kwargs, True, legacy)
    assert connect_handler.called is not legacy
    assert base.called is legacy
    if legacy:
        ssh_netmiko.legacy_session_class.assert_called_once_with(CiscoIosSSH)
        base.assert_called_once_with(**kwargs)


@pytest.mark.asyncio
@pytest.mark.parametrize("legacy", [False, True])
async def test_device_setting_reaches_open_session(monkeypatch, legacy):
    driver = object.__new__(ssh_netmiko.NetmikoConnection)
    driver.device = SimpleNamespace(
        name="iosv",
        platform="cisco_ios",
        proxy=None,
        _target="192.0.2.10",
        port=22,
        credential=SimpleNamespace(username="lg", _method="password", password=Mock()),
        driver_config={},
        disable_paging=True,
        ssh_legacy_algorithms=legacy,
        get_device_type=lambda: "cisco_ios",
    )
    driver.query = ["show version"]
    session = Mock()
    session.send_command.return_value = "Cisco IOS Software"
    open_session = Mock(return_value=session)
    monkeypatch.setattr(ssh_netmiko, "open_session", open_session)
    monkeypatch.setattr(ssh_netmiko, "use_state", lambda _: PARAMS)
    await driver.collect()
    assert open_session.call_args.args[2] is legacy


def test_tunnel_uses_paramiko_transport_by_default():
    # Project
    from hyperglass.compat import SSHTunnelForwarder

    assert SSHTunnelForwarder.transport_class is paramiko.Transport


def test_tunnel_key_loader_has_no_dsa():
    """Paramiko 4 removed `DSSKey`; loading a proxy key must not touch it."""
    # Standard Library
    import inspect

    # Project
    from hyperglass.compat import _sshtunnel

    assert "DSSKey" not in inspect.getsource(_sshtunnel)


@pytest.mark.parametrize("legacy", [False, True])
def test_proxy_setting_sets_tunnel_transport(monkeypatch, tmp_path, legacy):
    # Project
    from hyperglass.execution.drivers import ssh

    path = tmp_path / "id_rsa"
    pem = _rsa_key().private_bytes(Encoding.PEM, PrivateFormat.TraditionalOpenSSL, NoEncryption())
    path.write_bytes(pem)
    tunnel = SimpleNamespace(transport_class=paramiko.Transport)
    open_tunnel = Mock(return_value=tunnel)
    monkeypatch.setattr(ssh, "open_tunnel", open_tunnel)
    monkeypatch.setattr(ssh, "use_state", lambda _: PARAMS)
    proxy = SimpleNamespace(
        name="jump",
        _target="192.0.2.1",
        port=22,
        credential=SimpleNamespace(username="lg", _method="unencrypted_key", key=path),
        ssh_legacy_algorithms=legacy,
    )
    conn = object.__new__(ssh.SSHConnection)
    conn.device = SimpleNamespace(name="iosv", _target="192.0.2.10", port=22, proxy=proxy)
    assert conn.setup_proxy()() is tunnel
    assert (tunnel.transport_class is LegacyTransport) is legacy
    pkey = open_tunnel.call_args.kwargs["ssh_pkey"]
    assert isinstance(pkey, LegacyRSAKey) is legacy
