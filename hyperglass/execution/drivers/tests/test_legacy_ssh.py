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
from paramiko.primes import ModulusPack
from netmiko.exceptions import (  # type: ignore
    NetmikoTimeoutException,
    NetmikoAuthenticationException,
)
from cryptography.hazmat.primitives.asymmetric import rsa, ed25519
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    BestAvailableEncryption,
)

# Project
from hyperglass.exceptions.public import AuthError
from hyperglass.execution.drivers import ssh_netmiko
from hyperglass.execution.drivers._legacy_ssh import (
    LEGACY_KEX,
    LegacyRSAKey,
    KexGroup1SHA1,
    KexGroup14SHA1,
    LegacyTransport,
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
    # The key path is passed as before; `LegacyTransport` signs `ssh-rsa` with it.
    kwargs = open_tunnel.call_args.kwargs
    assert kwargs["ssh_pkey"] == path.as_posix()
    # Only the configured key: no agent and no ~/.ssh/config identity with the option on.
    assert ("allow_agent" in kwargs) is legacy
    if legacy:
        assert kwargs["allow_agent"] is False
        assert kwargs["ssh_config_file"] is None


class _AuthServer(paramiko.ServerInterface):
    """Server side auth: accept `key` (by public blob) and `password`; reject anything else."""

    def __init__(self, allowed, key=None, password=None):
        self.allowed, self.key, self.password = allowed, key, password

    def get_allowed_auths(self, username):
        return self.allowed

    def check_auth_publickey(self, username, key):
        if self.key is not None and key.asbytes() == self.key.asbytes():
            return paramiko.AUTH_SUCCESSFUL
        return paramiko.AUTH_FAILED

    def check_auth_password(self, username, password):
        if self.password is not None and password == self.password:
            return paramiko.AUTH_SUCCESSFUL
        return paramiko.AUTH_FAILED


def _legacy_only_listener(allowed="publickey", key=None, password=None, kex=None):
    """Serve one SSH session that offers only SHA-1 kex and `ssh-rsa`, without `server-sig-algs`.

    This is how IOS 15 behaves: an RSA login is signed with `ssh-rsa`.
    """
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    servers = []

    def serve():
        conn, _ = listener.accept()
        server = LegacyTransport(conn)
        server._preferred_kex = (kex or "diffie-hellman-group14-sha1",)
        server._preferred_keys = ("ssh-rsa",)
        server.server_sig_algs = False
        if kex == "diffie-hellman-group-exchange-sha1":
            pack = ModulusPack()
            pack.pack = {2048: [(2, KexGroup14SHA1.P)]}
            server._modulus_pack = pack
        server.add_server_key(LegacyRSAKey(key=_rsa_key()))
        servers.append(server)
        server.start_server(threading.Event(), server=_AuthServer(allowed, key, password))

    threading.Thread(target=serve, daemon=True).start()
    return listener, servers


def _write_key(path, key=None, password=None):
    key = key or _rsa_key()
    encryption = BestAvailableEncryption(password) if password else NoEncryption()
    fmt = (
        PrivateFormat.OpenSSH
        if isinstance(key, ed25519.Ed25519PrivateKey)
        else PrivateFormat.TraditionalOpenSSL
    )
    path.write_bytes(key.private_bytes(Encoding.PEM, fmt, encryption))
    return key


def _netmiko_kwargs(listener, device, legacy=True, **extra):
    kwargs = {
        "device_type": "cisco_ios",
        "host": "127.0.0.1",
        "port": listener.getsockname()[1],
        "username": "lg",
        "conn_timeout": 10,
        "auth_timeout": 10,
        "banner_timeout": 10,
        "auto_connect": False,
        **ssh_netmiko.auth_args(device, legacy),
        **extra,
    }
    return kwargs


def _key_device(path, method="unencrypted_key", password=None):
    secret = Mock()
    secret.get_secret_value.return_value = password
    credential = SimpleNamespace(_method=method, key=path, password=secret)
    return SimpleNamespace(name="iosv", proxy=None, credential=credential)


def _close(listener, servers, client=None):
    if client is not None:
        client.close()
    listener.close()
    for server in servers:
        server.close()


def _plant_home_rsa(tmp_path, monkeypatch):
    """Put an unrelated `~/.ssh/id_rsa` in a temporary HOME, as on a real server."""
    home = tmp_path / "home"
    (home / ".ssh").mkdir(parents=True)
    _write_key(home / ".ssh" / "id_rsa")
    monkeypatch.setenv("HOME", str(home))


def test_auth_args_turn_off_key_search_only_with_the_option(tmp_path):
    device = _key_device(tmp_path / "id_rsa")
    assert ssh_netmiko.auth_args(device, False)["use_keys"] is True
    _write_key(tmp_path / "id_rsa")
    legacy = ssh_netmiko.auth_args(device, True)
    assert legacy["use_keys"] is False and legacy["allow_agent"] is False
    assert legacy["key_file"] is None
    assert isinstance(legacy["pkey"], paramiko.RSAKey)


@pytest.mark.parametrize("kind", ["rsa", "ed25519"])
def test_rejected_key_is_an_auth_error(tmp_path, monkeypatch, kind):
    """A rejected key ends in an authentication error, never `KeyError: 'ssh-rsa'`.

    A stray ~/.ssh/id_rsa must not be tried as a stock `RSAKey`, which cannot sign `ssh-rsa`
    on paramiko 5. The session runs through netmiko's own connection code.
    """
    _plant_home_rsa(tmp_path, monkeypatch)
    path = tmp_path / "id_key"
    _write_key(path, ed25519.Ed25519PrivateKey.generate() if kind == "ed25519" else None)
    listener, servers = _legacy_only_listener()
    session = legacy_session_class(CiscoIosSSH)(**_netmiko_kwargs(listener, _key_device(path)))
    try:
        with pytest.raises(NetmikoAuthenticationException):
            session.establish_connection()
    finally:
        _close(listener, servers)


def test_wrong_key_passphrase_is_an_auth_error(tmp_path, monkeypatch):
    _plant_home_rsa(tmp_path, monkeypatch)
    path = tmp_path / "id_rsa"
    _write_key(path, password=b"right passphrase")
    device = _key_device(path, "encrypted_key", "wrong passphrase")
    with pytest.raises(AuthError):
        ssh_netmiko.auth_args(device, True)
    right = _key_device(path, "encrypted_key", "right passphrase")
    assert isinstance(ssh_netmiko.auth_args(right, True)["pkey"], paramiko.RSAKey)


def test_stock_netmiko_session_refuses_a_legacy_only_device(tmp_path):
    """Without the option the device fails at key exchange, and the error names the reason."""
    path = tmp_path / "id_rsa"
    _write_key(path)
    listener, servers = _legacy_only_listener()
    session = CiscoIosSSH(**_netmiko_kwargs(listener, _key_device(path), legacy=False))
    try:
        with pytest.raises(NetmikoTimeoutException, match="no acceptable kex algorithm"):
            session.establish_connection()
    finally:
        _close(listener, servers)


@pytest.mark.parametrize(
    "kex",
    [
        "diffie-hellman-group14-sha1",
        "diffie-hellman-group1-sha1",
        "diffie-hellman-group-exchange-sha1",
    ],
)
def test_accepted_rsa_key_logs_in_with_ssh_rsa(tmp_path, kex):
    """The device accepts an `ssh-rsa` signed login with the configured key file."""
    path = tmp_path / "id_rsa"
    key = _write_key(path)
    listener, servers = _legacy_only_listener(key=LegacyRSAKey(key=key), kex=kex)
    params = legacy_session_class(CiscoIosSSH)(
        **_netmiko_kwargs(listener, _key_device(path))
    )._connect_params_dict()
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())  # noqa: S507 - in-process test server
    try:
        client.connect(**params)
        transport = client.get_transport()
        assert transport.is_authenticated()
        assert transport._agreed_pubkey_algorithm == "ssh-rsa"
        assert transport.host_key_type == "ssh-rsa"
    finally:
        _close(listener, servers, client)


def test_rejected_rsa_key_then_password_logs_in(tmp_path):
    path = tmp_path / "id_rsa"
    _write_key(path)
    listener, servers = _legacy_only_listener("publickey,password", password="lg-password")  # noqa: S106 - test server
    kwargs = _netmiko_kwargs(listener, _key_device(path), password="lg-password")  # noqa: S106 - test server
    params = legacy_session_class(CiscoIosSSH)(**kwargs)._connect_params_dict()
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())  # noqa: S507 - in-process test server
    try:
        client.connect(**params)
        assert client.get_transport().is_authenticated()
    finally:
        _close(listener, servers, client)


@pytest.mark.parametrize(
    "error,legacy,warned",
    [
        ("Incompatible ssh peer (no acceptable kex algorithm)", False, True),
        ("Incompatible ssh peer (no acceptable host key)", True, True),
        ("Connection timed out", False, False),
    ],
)
def test_incompatible_peer_hint(monkeypatch, error, legacy, warned):
    """Name the option when it is off; say the peer still refused when it is on."""
    logger = Mock()
    monkeypatch.setattr(ssh_netmiko, "log", logger)
    device = SimpleNamespace(name="iosv", proxy=None, ssh_legacy_algorithms=legacy)
    ssh_netmiko.warn_legacy_algorithms(Exception(error), device)
    assert logger.bind.called is warned
    if warned:
        message = logger.bind.return_value.warning.call_args.args[0]
        assert "ssh_legacy_algorithms" in message
        assert ("although" in message) is legacy
        assert ("Set " in message) is not legacy


def test_unknown_device_type_keeps_netmiko_error():
    """An unknown device type raises netmiko's own error with and without the option."""
    kwargs = {"device_type": "not_a_platform", "host": "192.0.2.10"}
    for legacy in (False, True):
        with pytest.raises(ValueError, match="Unsupported 'device_type'"):
            ssh_netmiko.open_session(kwargs, True, legacy)


def test_tunnel_connects_to_an_ipv6_gateway():
    """The gateway socket follows the address family, so an IPv6 SSH proxy works."""
    # Project
    from hyperglass.compat import SSHTunnelForwarder

    if not socket.has_ipv6:
        pytest.skip("IPv6 is not available")
    try:
        listener = socket.socket(socket.AF_INET6)
        listener.bind(("::1", 0))
    except OSError:
        pytest.skip("IPv6 loopback is not available")
    listener.listen(1)
    sockets = []

    class _Transport:
        def __init__(self, sock):
            sockets.append(sock)

        def set_keepalive(self, value):
            pass

        def use_compression(self, compress):
            pass

    forwarder = object.__new__(SSHTunnelForwarder)
    forwarder.ssh_proxy = None
    forwarder.ssh_host = "::1"
    forwarder.ssh_port = listener.getsockname()[1]
    forwarder.gateway_timeout = 5
    forwarder.set_keepalive = 0
    forwarder.compression = False
    forwarder.daemon_transport = True
    forwarder.transport_class = _Transport
    try:
        forwarder._get_transport()
        assert sockets[0].family == socket.AF_INET6
    finally:
        for sock in sockets:
            sock.close()
        listener.close()


@pytest.mark.parametrize("legacy", [False, True])
def test_incompatible_proxy_hint(legacy):
    """An SSH proxy that refuses every algorithm logs a hint about the option, then fails."""
    # Project
    from hyperglass.compat import SSHTunnelForwarder

    transport = Mock()
    transport.connect.side_effect = paramiko.SSHException(
        "Incompatible ssh peer (no acceptable host key)"
    )
    forwarder = object.__new__(SSHTunnelForwarder)
    forwarder.ssh_pkeys = []
    forwarder.ssh_password = "lg"  # noqa: S105 - test value
    forwarder.ssh_host_key = None
    forwarder.ssh_username = "lg"
    forwarder.logger = Mock()
    forwarder._get_transport = lambda: transport
    forwarder.transport_class = LegacyTransport if legacy else paramiko.Transport
    with pytest.raises(paramiko.SSHException, match="no acceptable host key"):
        forwarder._connect_to_gateway()
    message = forwarder.logger.warning.call_args.args[0]
    assert "ssh_legacy_algorithms" in message
    assert "proxy" in message
    assert ("although" in message) is legacy


@pytest.mark.parametrize("fmt", ["pem", "openssh"])
def test_unencrypted_key_with_password_still_loads(tmp_path, fmt):
    """Key plus password on an unencrypted key: the password is not a passphrase here."""
    path = tmp_path / "id_rsa"
    key = _rsa_key()
    form = PrivateFormat.OpenSSH if fmt == "openssh" else PrivateFormat.TraditionalOpenSSL
    path.write_bytes(key.private_bytes(Encoding.PEM, form, NoEncryption()))
    device = _key_device(path, "encrypted_key", "device password")
    assert isinstance(ssh_netmiko.auth_args(device, True)["pkey"], paramiko.RSAKey)


def test_unencrypted_key_with_password_logs_in(tmp_path):
    path = tmp_path / "id_rsa"
    key = _write_key(path)
    listener, servers = _legacy_only_listener(key=LegacyRSAKey(key=key))
    device = _key_device(path, "encrypted_key", "device password")
    params = legacy_session_class(CiscoIosSSH)(
        **_netmiko_kwargs(listener, device)
    )._connect_params_dict()
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())  # noqa: S507 - in-process test server
    try:
        client.connect(**params)
        assert client.get_transport()._agreed_pubkey_algorithm == "ssh-rsa"
    finally:
        _close(listener, servers, client)


@pytest.mark.parametrize("fmt", ["pem", "openssh"])
def test_encrypted_key_without_password_is_an_auth_error(tmp_path, fmt):
    path = tmp_path / "id_rsa"
    form = PrivateFormat.OpenSSH if fmt == "openssh" else PrivateFormat.TraditionalOpenSSL
    path.write_bytes(_rsa_key().private_bytes(Encoding.PEM, form, BestAvailableEncryption(b"pw")))
    with pytest.raises(AuthError):
        ssh_netmiko.auth_args(_key_device(path), True)


@pytest.mark.filterwarnings("ignore::DeprecationWarning")
@pytest.mark.filterwarnings("ignore:.*DSA.*")
@pytest.mark.parametrize("fmt", ["pem", "openssh"])
def test_dsa_key_is_an_auth_error(tmp_path, fmt):
    """Paramiko 4 removed DSA; a DSA key is an authentication error, not UnknownKeyType."""
    # Third Party
    from cryptography.hazmat.primitives.asymmetric import dsa

    path = tmp_path / "id_dsa"
    form = PrivateFormat.OpenSSH if fmt == "openssh" else PrivateFormat.TraditionalOpenSSL
    key = dsa.generate_private_key(key_size=1024)  # noqa: S505 - test key
    path.write_bytes(key.private_bytes(Encoding.PEM, form, NoEncryption()))
    with pytest.raises(AuthError):
        ssh_netmiko.auth_args(_key_device(path), True)


def test_rsa_conversion_keeps_the_certificate(monkeypatch):
    """`auth_publickey` keeps an OpenSSH certificate loaded with the key."""
    sent = []
    monkeypatch.setattr(
        paramiko.Transport, "auth_publickey", lambda self, user, key, event=None: sent.append(key)
    )
    left, right = socket.socketpair()
    try:
        key = paramiko.RSAKey(key=_rsa_key())
        key.public_blob = paramiko.pkey.PublicBlob("ssh-rsa-cert-v01@openssh.com", b"cert")
        LegacyTransport(left).auth_publickey("lg", key)
        assert isinstance(sent[0], LegacyRSAKey)
        assert sent[0].public_blob is key.public_blob
    finally:
        left.close()
        right.close()
