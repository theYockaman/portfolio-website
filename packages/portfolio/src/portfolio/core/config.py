"""Settings: Python defaults, then ``configs/`` TOML layers, then ``PORTFOLIO_*`` variables, then arguments.

Precedence, highest first: keyword arguments to ``load_config``, ``PORTFOLIO_*`` process environment,
``configs/local/portfolio.toml``, the selected profile (``configs/<env>/portfolio.toml``), ``configs/base/portfolio.toml``,
the defaults below. ``PORTFOLIO_ENV`` picks the profile (else ``env =`` in the local file, else ``dev``).
Unknown keys fail startup, so a typo never silently falls back to a default.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.engine import make_url
from utilities_kit.config import deep_merge, env_overrides, load_layers

from portfolio.core.paths import Paths, find_root

NAME = "portfolio"
PREFIX = "PORTFOLIO_"
# Variables that steer loading (or the bot runner) rather than being settings themselves.
# URL and TOKEN belong to portfolio-cli (apps/cli), MCP_TOKEN to `portfolio mcp stdio`, TEST_DATABASE_URL to the test plugin (portfolio.testing).
RESERVED = frozenset({"ROOT", "ENV", "USE_LOCAL_CONFIG", "PROJECT_ROOT", "BOT_RUN_DIR", "TEST_DATABASE_URL",
                      "URL", "TOKEN", "MCP_TOKEN"})
REMOVED = {"api_key": "the shared api_key is gone: sign in as a user (portfolio users create-admin makes the first one), "
                      "and use a personal API token for scripts and portfolio-cli"}


class BackupSettings(BaseModel):
    """``[backups]``: how many snapshots the retention rule keeps (the newest one is always kept)."""

    model_config = ConfigDict(extra="forbid")

    keep_daily: int = Field(default=7, ge=0)    # the newest snapshot of each of the last N days with one
    keep_weekly: int = Field(default=4, ge=0)   # the newest snapshot of each of the last N weeks with one


class AuthSettings(BaseModel):
    """``[auth]``: sign-in sessions and the lockout rule."""

    model_config = ConfigDict(extra="forbid")

    session_days: int = Field(default=30, ge=1)          # how long a sign-in lasts
    lockout_attempts: int = Field(default=5, ge=1)       # wrong passwords for one username...
    lockout_minutes: int = Field(default=15, ge=1)       # ...within this window lock it for this long
    secure_cookie: bool | None = None                    # None: Secure when the request came over https
    min_password_length: int = Field(default=8, ge=8, le=256)  # apps may raise it, never below 8


class EmailSettings(BaseModel):
    """``[notifications.email]``: the SMTP server email notifications go through. No host means no email."""

    model_config = ConfigDict(extra="forbid")

    host: str | None = None
    port: int = 587
    security: Literal["starttls", "ssl", "none"] = "starttls"
    username: str | None = None
    password: str | None = Field(default=None, repr=False)   # a secret: configs/local or PORTFOLIO_ variables only
    from_address: str | None = None                         # e.g. "Portfolio <portfolio@example.com>"
    timeout_seconds: float = 10

    @property
    def configured(self) -> bool:
        """Whether email can be sent at all."""
        return bool(self.host and self.from_address)


class PushSettings(BaseModel):
    """``[notifications.push]``: the ntfy server push notifications go to. Each user picks their own topic."""

    model_config = ConfigDict(extra="forbid")

    server: str | None = None                               # e.g. "https://ntfy.sh"; none means no push
    token: str | None = Field(default=None, repr=False)     # an ntfy access token, for a server that needs one
    timeout_seconds: float = 10

    @property
    def configured(self) -> bool:
        """Whether push can be sent at all."""
        return bool(self.server)


class NotificationSettings(BaseModel):
    """``[notifications]``: delivery retries, the app's address for links, and the email and push channels."""

    model_config = ConfigDict(extra="forbid")

    public_url: str | None = None          # e.g. "https://portfolio.example.com": links in email and push open here
    max_attempts: int = Field(default=5, ge=1)
    email: EmailSettings = EmailSettings()
    push: PushSettings = PushSettings()


class SiteSettings(BaseModel):
    """``[site]``: the public site's address (for links, the sitemap and social cards) and upload limits."""

    model_config = ConfigDict(extra="forbid")

    public_url: str | None = None          # e.g. "https://janedoe.dev"; None means "the address it was asked on"
    upload_max_mb: int = Field(default=15, ge=1)


class GitHubSettings(BaseModel):
    """``[github]``: reading public GitHub data for the profile's username (set in the admin).

    Without a token the site shows public repositories (GitHub allows 60 requests an hour per address). A token
    adds pinned repositories and the contribution calendar (GitHub's GraphQL API needs one) and a higher limit.
    A fine-grained token with no permissions at all is enough: only public data is read.
    """

    model_config = ConfigDict(extra="forbid")

    token: str | None = Field(default=None, repr=False)   # a secret: PORTFOLIO_GITHUB__TOKEN, never a config file
    timeout_seconds: float = Field(default=10, gt=0)


class ContactSettings(BaseModel):
    """``[contact]``: where contact-form messages go, and the spam limits.

    A message goes to ``webhook_url`` (notifications-kit's ``POST /api/events``) first. After ``webhook_attempts``
    failures, or when no webhook is set, it is emailed to ``email_to`` through ``[notifications.email]``. Either
    way it is kept in the database and shown on the admin's Messages page.
    """

    model_config = ConfigDict(extra="forbid")

    webhook_url: str | None = None                          # e.g. "http://127.0.0.1:8180/api/events"
    webhook_token: str | None = Field(default=None, repr=False)   # a secret: notifications-kit's nk_ source token
    webhook_timeout_seconds: float = 5
    webhook_attempts: int = Field(default=3, ge=1)          # then fall back to email
    email_to: str | None = None                             # the fallback inbox
    max_attempts: int = Field(default=8, ge=1)              # webhook and email together, then give up
    per_ip_limit: int = Field(default=3, ge=1)              # messages from one address...
    per_ip_window_minutes: int = Field(default=10, ge=1)    # ...within this window
    hourly_limit: int = Field(default=30, ge=1)             # messages from everyone, per hour
    trust_forwarded_for: bool = False                       # True behind Caddy: read the client from X-Forwarded-For
    max_length: int = Field(default=5000, ge=100)           # characters in one message


class McpSettings(BaseModel):
    """``[mcp]``: the app's tools for AI clients at ``/mcp``. Off until switched on; clients always sign in."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool = False
    allowed_origins: list[str] = []   # web pages that may call /mcp, e.g. "https://chat.example.com"; none by default


class AppConfig(BaseModel):
    """Every setting the app reads."""

    model_config = ConfigDict(extra="forbid")

    env: str = "dev"
    root: Path
    app_name: str = "Portfolio"
    api_host: str = "127.0.0.1"
    api_port: int = 8099
    # The port people reach the API at when it differs from api_port (Docker's host port), for the setup address
    # the API prints. infra/compose.yaml sets it from PORTFOLIO_API_PORT.
    host_port: int | None = None
    # SQLite in var/data by default. For Postgres: postgresql+psycopg://user:password@host:5432/name, set in
    # configs/local or PORTFOLIO_DATABASE_URL only, since it holds a password.
    database_url: str | None = Field(default=None, repr=False)
    cors_origins: list[str] = []
    # Host names the API answers to, e.g. ["my-pc", "my-pc.tail1234.ts.net", "100.101.102.103"]
    # ("*.ts.net" works too). Empty: any host, since a container can't see the names it is reached by (a tailnet
    # name, a LAN address). localhost, 127.0.0.1 and ::1 always work.
    allowed_hosts: list[str] = []
    log_level: str = "INFO"
    timezone: str = "America/Chicago"
    backups: BackupSettings = BackupSettings()
    auth: AuthSettings = AuthSettings()
    notifications: NotificationSettings = NotificationSettings()
    mcp: McpSettings = McpSettings()
    site: SiteSettings = SiteSettings()
    contact: ContactSettings = ContactSettings()
    github: GitHubSettings = GitHubSettings()

    @field_validator("database_url")
    @classmethod
    def blank_means_default(cls, value: str | None) -> str | None:
        """Treat an empty ``database_url`` (e.g. an unset Compose variable) as "use SQLite"."""
        if value is None or not value.strip():
            return None
        return value.strip()

    @property
    def paths(self) -> Paths:
        """Named folders under ``root``."""
        return Paths(self.root)

    @property
    def db_url(self) -> str:
        """The database to use: ``database_url``, else SQLite in ``var/data``."""
        return self.database_url or f"sqlite:///{self.paths.db}"

    def public(self) -> dict[str, Any]:
        """The settings with secrets masked, for display."""
        data = self.model_dump(mode="json")
        if data.get("database_url"):
            data["database_url"] = make_url(data["database_url"]).render_as_string(hide_password=True)
        channels = data["notifications"]
        for section, key in (("email", "password"), ("push", "token")):
            if channels[section][key]:
                channels[section][key] = "***"
        if data["contact"]["webhook_token"]:
            data["contact"]["webhook_token"] = "***"
        if data["github"]["token"]:
            data["github"]["token"] = "***"
        return data


def load_config(root: Path | None = None, *, use_local: bool | None = None, **overrides: Any) -> AppConfig:
    """Build the config from every layer. ``root`` cannot be set from TOML."""
    root = Path(root).resolve() if root else find_root()
    if use_local is None:
        use_local = os.environ.get(f"{PREFIX}USE_LOCAL_CONFIG", "true").lower() != "false"
    data = load_layers(root / "configs", NAME, env=os.environ.get(f"{PREFIX}ENV"), use_local=use_local)
    data = deep_merge(data, env_overrides(PREFIX, exclude=RESERVED))
    data = deep_merge(data, overrides)
    data.pop("root", None)
    for key, why in REMOVED.items():
        if key in data:
            raise ValueError(f"{key} (or {PREFIX}{key.upper()}): {why}")
    return AppConfig(root=root, **data)


@lru_cache(maxsize=1)
def get_config() -> AppConfig:
    """The process-wide config, loaded once. Restart after editing ``configs/``."""
    return load_config()

