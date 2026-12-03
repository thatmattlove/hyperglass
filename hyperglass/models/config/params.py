"""Configuration validation entry point."""

# Standard Library
import typing as t
import urllib.parse
from pathlib import Path

# Third Party
from pydantic import Field, HttpUrl, ConfigDict, ValidationInfo, WithJsonSchema, field_validator

# Project
from hyperglass.settings import Settings
from hyperglass.constants import __version__

# Local
from .web import Web
from .docs import Docs
from ..main import HyperglassModel
from .cache import Cache
from .quota import QueryLimit
from .share import Share
from .logging import Logging
from .metrics import Metrics
from .messages import Messages
from .structured import Structured

Localhost = t.Literal["localhost"]


class APIParams(t.TypedDict):
    """/api/info response model."""

    name: str
    organization: str
    primary_asn: int
    version: str


class ParamsPublic(HyperglassModel):
    """Public configuration parameters."""

    request_timeout: int = Field(
        90,
        title="Request Timeout",
        description="Global timeout in seconds for all requests. The frontend application (UI) uses this field's exact value when submitting queries. The backend application uses this field's value, minus one second, for its own timeout handling. This is to ensure a contextual timeout error is presented to the end user in the event of a backend application timeout.",
    )
    # Accepts an integer, but `validate_primary_asn` always stores a string.
    primary_asn: t.Annotated[
        t.Union[int, str], WithJsonSchema({"type": "string"}, mode="serialization")
    ] = Field(
        "65001",
        title="Primary ASN",
        description="Your network's primary ASN. This field is used to set some useful defaults such as the subtitle and PeeringDB URL.",
    )
    org_name: str = Field(
        "Beloved Hyperglass User",
        title="Organization Name",
        description="Your organization's name. This field is used in the UI & API documentation to set fields such as `<meta/>` HTML tags for SEO and the terms & conditions footer component.",
    )
    site_title: str = Field(
        "Hyperglass",
        title="Site Title",
        description="The name of your Hyperglass site. This field is used in the UI & API documentation to set fields such as the `<title/>` HTML tag, and the terms & conditions footer component.",
    )
    site_description: str = Field(
        "{org_name} Network Looking Glass",
        title="Site Description",
        description='A short description of your Hyperglass site. This field is used in th UI & API documentation to set the `<meta name="description"/>` tag. `{org_name}` may be used to insert the value of the `org_name` field.',
    )
    max_targets: int = Field(
        10,
        ge=1,
        le=100,
        title="Maximum Targets",
        description="Most targets one query can include for a directive with `multiple`. The form stops offering another target at this limit, and the backend refuses a longer list.",
    )


class Params(ParamsPublic, HyperglassModel):
    """Validation model for all configuration variables."""

    model_config = ConfigDict(json_schema_extra={"level": 1})

    # Top Level Params

    fake_output: bool = Field(
        False,
        title="Fake Output",
        description="If enabled, the Hyperglass backend will return static fake output for development/testing purposes.",
    )
    cors_origins: t.List[str] = Field(
        [],
        title="Cross-Origin Resource Sharing",
        description="Allowed CORS hosts. By default, no CORS hosts are allowed.",
    )
    plugins: t.List[str] = []

    # Sub Level Params
    cache: Cache = Field(default_factory=Cache)
    query_limit: QueryLimit = Field(default_factory=QueryLimit)
    share: Share = Field(default_factory=Share)
    docs: Docs = Field(default_factory=Docs)
    logging: Logging = Field(default_factory=Logging)
    metrics: Metrics = Field(default_factory=Metrics)
    messages: Messages = Field(default_factory=Messages)
    structured: Structured = Field(default_factory=Structured)
    web: Web = Field(default_factory=Web)

    def __init__(self, **kw: t.Any) -> None:
        return super().__init__(**self.convert_paths(kw))

    @field_validator("site_description")
    def validate_site_description(cls: "Params", value: str, info: ValidationInfo) -> str:
        """Format the site description with the org_name field."""
        return value.format(org_name=info.data.get("org_name"))

    @field_validator("primary_asn")
    def validate_primary_asn(cls: "Params", value: t.Union[int, str]) -> str:
        """Stringify primary_asn if passed as an integer."""
        return str(value)

    @field_validator("plugins")
    def validate_plugins(cls: "Params", value: t.List[str]) -> t.List[str]:
        """Validate and register configured plugins."""
        plugin_dir = Settings.app_path / "plugins"

        if plugin_dir.exists():
            # Path objects whose file names match configured file names, should work
            # whether or not file extension is specified.
            matching_plugins = (
                f
                for f in plugin_dir.iterdir()
                if f.name.split(".")[0] in (p.split(".")[0] for p in value)
            )
            return [str(f) for f in matching_plugins]
        return []

    @field_validator("messages", mode="after")
    @classmethod
    def validate_messages(cls, messages: Messages) -> Messages:
        """Warn for deprecated message keys set in the operator's config."""
        return messages.warn_deprecated()

    @field_validator("web", mode="after")
    @classmethod
    def validate_web(cls, web: Web, info: ValidationInfo) -> Web:
        """String-format Link URLs."""
        for link in web.links:
            url = urllib.parse.unquote(str(link.url), encoding="utf-8", errors="replace").format(
                primary_asn=info.data.get("primary_asn", "65000")
            )
            link.url = HttpUrl(url)

        for menu in web.menus:
            menu.content = menu.content.format(
                site_title=info.data.get("site_title", "Hyperglass"),
                org_name=info.data.get("org_name", "Hyperglass"),
                version=__version__,
            )
        return web

    def common_plugins(self) -> t.Tuple[Path, ...]:
        """Get all validated external common plugins as Path objects."""
        return tuple(Path(p) for p in self.plugins)

    def export_api(self) -> APIParams:
        """Export API-specific parameters."""
        return {
            "name": self.site_title,
            "organization": self.org_name,
            "primary_asn": int(self.primary_asn),
            "version": __version__,
        }

    def frontend(self) -> t.Dict[str, t.Any]:
        """Export UI-specific parameters."""

        return self.export_dict(
            include={
                "cache": {"show_text": ..., "timeout": ..., "refresh": {"enable"}},
                # Whether results show a Share button, and its "keep for" choices (#561).
                "share": {"enable", "remember_links", "timeout", "timeout_choices"},
                "developer_mode": ...,
                "primary_asn": ...,
                "request_timeout": ...,
                "max_targets": ...,
                "org_name": ...,
                "site_title": ...,
                "site_description": ...,
                "web": ...,
                "messages": ...,
            },
            # Proxy settings and server lookup bounds are used by the server only.
            exclude={"web": {"client_ip", "server_lookups"}},
        )
