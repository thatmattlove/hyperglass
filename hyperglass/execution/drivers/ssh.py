"""Common Classes or Utilities for SSH Drivers."""

# Standard Library
from typing import TYPE_CHECKING

# Project
from hyperglass.log import log
from hyperglass.state import use_state
from hyperglass.compat import BaseSSHTunnelForwarderError, open_tunnel
from hyperglass.exceptions.public import ScrapeError

# Local
from ._common import Connection
from ._legacy_ssh import LegacyTransport, load_legacy_pkey

if TYPE_CHECKING:
    # Project
    from hyperglass.compat import SSHTunnelForwarder


class SSHConnection(Connection):
    """Base class for SSH drivers."""

    def setup_proxy(self) -> "SSHTunnelForwarder":
        """Return a preconfigured sshtunnel.SSHTunnelForwarder instance."""

        proxy = self.device.proxy
        params = use_state("params")

        def opener():
            """Set up an SSH tunnel according to a device's configuration."""
            tunnel_kwargs = {
                "ssh_username": proxy.credential.username,
                "remote_bind_address": (self.device._target, self.device.port),
                "local_bind_address": ("localhost", 0),
                "skip_tunnel_checkup": False,
                "gateway_timeout": params.request_timeout - 2,
            }
            if proxy.credential._method == "password":
                # Use password auth if no key is defined.
                tunnel_kwargs["ssh_password"] = proxy.credential.password.get_secret_value()
            else:
                # Otherwise, use key auth.
                tunnel_kwargs["ssh_pkey"] = proxy.credential.key.as_posix()
                if proxy.credential._method == "encrypted_key":
                    # If the key is encrypted, use the password field as the
                    # private key password.
                    tunnel_kwargs["ssh_private_key_password"] = (
                        proxy.credential.password.get_secret_value()
                    )
                if proxy.ssh_legacy_algorithms:
                    # An RSA key that can sign `ssh-rsa`; other keys load as before (#418).
                    pkey = load_legacy_pkey(
                        tunnel_kwargs["ssh_pkey"], tunnel_kwargs.get("ssh_private_key_password")
                    )
                    if pkey is not None:
                        tunnel_kwargs["ssh_pkey"] = pkey
            try:
                tunnel = open_tunnel(
                    ssh_address_or_host=proxy._target, ssh_port=proxy.port, **tunnel_kwargs
                )
                if proxy.ssh_legacy_algorithms:
                    tunnel.transport_class = LegacyTransport
                return tunnel

            except BaseSSHTunnelForwarderError as scrape_proxy_error:
                log.bind(device=self.device.name, proxy=proxy.name).error(
                    "Failed to connect to device via proxy"
                )
                raise ScrapeError(
                    error=scrape_proxy_error, device=self.device
                ) from scrape_proxy_error

        return opener
