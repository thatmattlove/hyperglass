"""Opt-in SHA-1 SSH algorithms for devices that offer nothing newer.

Paramiko 5 removed SHA-1 key exchange and `ssh-rsa` signatures. Cisco IOS 15
and Extreme EXOS offer only those, so a device with `ssh_legacy_algorithms: true`
connects through `LegacyTransport`, which adds them back at the end of each
preference list. Paramiko's own `Transport` is never changed, so every other
connection keeps the paramiko defaults.
"""

# Standard Library
import typing as t
from hashlib import sha1

# Third Party
import paramiko
from paramiko.kex_gex import KexGexSHA256
from paramiko.kex_group14 import KexGroup14SHA256
from cryptography.hazmat.primitives import hashes

if t.TYPE_CHECKING:
    # Third Party
    from netmiko.base_connection import BaseConnection  # type: ignore


class LegacyRSAKey(paramiko.RSAKey):
    """RSA key that also signs and verifies `ssh-rsa` (SHA-1) signatures."""

    HASHES = {
        **paramiko.RSAKey.HASHES,
        "ssh-rsa": hashes.SHA1,
        "ssh-rsa-cert-v01@openssh.com": hashes.SHA1,
    }


class KexGroup14SHA1(KexGroup14SHA256):
    """`diffie-hellman-group14-sha1`, RFC 4253: the 2048-bit group with SHA-1."""

    name = "diffie-hellman-group14-sha1"
    hash_algo = sha1


class KexGroup1SHA1(KexGroup14SHA256):
    """`diffie-hellman-group1-sha1`, RFC 4253: the 1024-bit Oakley group 2 with SHA-1."""

    P = 0xFFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD129024E088A67CC74020BBEA63B139B22514A08798E3404DDEF9519B3CD3A431B302B0A6DF25F14374FE1356D6D51C245E485B576625E7EC6F44C42E9A637ED6B0BFF5CB6F406B7EDEE386BFB5A899FA5AE9F24117C4B1FE649286651ECE65381FFFFFFFFFFFFFFFF  # noqa: E501
    G = 2
    name = "diffie-hellman-group1-sha1"
    hash_algo = sha1


class KexGexSHA1(KexGexSHA256):
    """`diffie-hellman-group-exchange-sha1`, RFC 4419."""

    name = "diffie-hellman-group-exchange-sha1"
    min_bits = 1024
    hash_algo = sha1


# Strongest first. Each goes after paramiko's own algorithms, so a device that
# offers anything newer still negotiates it.
LEGACY_KEX = {
    KexGexSHA1.name: KexGexSHA1,
    KexGroup14SHA1.name: KexGroup14SHA1,
    KexGroup1SHA1.name: KexGroup1SHA1,
}
LEGACY_KEYS = {"ssh-rsa": LegacyRSAKey, "ssh-rsa-cert-v01@openssh.com": LegacyRSAKey}


class LegacyTransport(paramiko.Transport):
    """Paramiko transport that also offers SHA-1 key exchange and `ssh-rsa`."""

    _preferred_kex = (*paramiko.Transport._preferred_kex, *LEGACY_KEX)
    _kex_info = {**paramiko.Transport._kex_info, **LEGACY_KEX}
    _preferred_keys = (*paramiko.Transport._preferred_keys, "ssh-rsa")
    _key_info = {**paramiko.Transport._key_info, **LEGACY_KEYS}
    _preferred_pubkeys = (*paramiko.Transport._preferred_pubkeys, "ssh-rsa")

    @property
    def preferred_pubkeys(self) -> t.Tuple[str, ...]:
        """Sign an RSA login with `ssh-rsa` when the server does not send `server-sig-algs`.

        Paramiko otherwise picks `rsa-sha2-512`, which a server that predates
        RFC 8332, such as IOS 15, refuses.
        """
        algorithms = super().preferred_pubkeys
        if "ssh-rsa" in algorithms and "server-sig-algs" not in self.server_extensions:
            return ("ssh-rsa", *(a for a in algorithms if a != "ssh-rsa"))
        return algorithms


def load_legacy_pkey(path: str, passphrase: t.Optional[str] = None) -> t.Optional[LegacyRSAKey]:
    """Load an RSA private key that can sign `ssh-rsa`.

    Return None for another key type or a key that does not load, so netmiko loads
    the key file itself and reports the error.
    """
    try:
        return LegacyRSAKey.from_private_key_file(path, password=passphrase)
    except (paramiko.SSHException, OSError, ValueError):
        return None


_SESSION_CLASSES: t.Dict[type, type] = {}


def legacy_session_class(base: t.Type["BaseConnection"]) -> t.Type["BaseConnection"]:
    """Return a subclass of a netmiko connection class that connects with `LegacyTransport`."""
    if base not in _SESSION_CLASSES:

        def _connect_params_dict(self) -> t.Dict[str, t.Any]:
            params = base._connect_params_dict(self)
            params["transport_factory"] = LegacyTransport
            return params

        _SESSION_CLASSES[base] = type(
            f"Legacy{base.__name__}", (base,), {"_connect_params_dict": _connect_params_dict}
        )
    return _SESSION_CLASSES[base]
