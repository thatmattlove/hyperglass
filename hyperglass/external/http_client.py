"""HTTP Client for plugin use."""

# Local
from ._base import BaseExternal


class HTTPClient(BaseExternal, name="HTTPClient"):
    """Wrapper around a standard HTTP Client.

    Each verb method takes `endpoint`, then `headers`, `params`, `data` and `timeout`.
    """

    def __init__(self: "HTTPClient", base_url: str, timeout: int = 10) -> None:
        """Create an HTTPClient instance."""
        super().__init__(base_url=base_url, timeout=timeout, parse=False)

    aget = BaseExternal._aget
    apost = BaseExternal._apost
    aput = BaseExternal._aput
    adelete = BaseExternal._adelete
    apatch = BaseExternal._apatch
    ahead = BaseExternal._ahead

    get = BaseExternal._get
    post = BaseExternal._post
    put = BaseExternal._put
    delete = BaseExternal._delete
    patch = BaseExternal._patch
    head = BaseExternal._head
