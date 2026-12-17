"""How a contact message leaves the server. ``SENDERS`` maps a channel ("webhook", "email") to its sender.

The webhook is notifications-kit's ``POST /api/events``: ``Authorization: Bearer <nk_ token>`` and a JSON event
(``kind``, ``title``, ``body``, ``priority``, ``link``, ``tags``, ``needs_you``, ``dedupe_key``). Any other service
that takes that JSON works too. A sender raises on failure; the service retries. The test plugin
(``portfolio.testing``) swaps ``SENDERS`` for fakes, so nothing is ever sent from a test.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from portfolio.core.config import AppConfig
from portfolio.integrations import email, webhook


@dataclass(frozen=True)
class Outgoing:
    """One message on its way out."""

    channel: str          # "webhook" or "email"
    message_id: int
    name: str
    email: str
    body: str
    link: str | None      # the message on the admin's Messages page, when the site's address is known

    @property
    def title(self) -> str:
        """A one-line subject."""
        return f"Portfolio: message from {self.name}"

    def event(self) -> dict[str, Any]:
        """The notifications-kit event."""
        return {"kind": "contact.message", "title": self.title, "body": f"{self.name} <{self.email}>\n\n{self.body}",
                "priority": "normal", "link": self.link, "tags": ["portfolio", "contact"], "needs_you": True,
                "dedupe_key": f"portfolio-contact-{self.message_id}"}


Sender = Callable[[AppConfig, Outgoing], None]
CHANNELS = ("webhook", "email")


def send_webhook(cfg: AppConfig, out: Outgoing) -> None:
    """Post the event to ``contact.webhook_url``."""
    settings = cfg.contact
    webhook.post(settings.webhook_url or "", out.event(), settings.webhook_token,
                 timeout=settings.webhook_timeout_seconds)


def send_email(cfg: AppConfig, out: Outgoing) -> None:
    """Email it to ``contact.email_to``, with Reply-To set to the sender."""
    settings = cfg.notifications.email
    text = f"From: {out.name} <{out.email}>\n\n{out.body}" + (f"\n\nOpen: {out.link}" if out.link else "")
    message = email.build(settings, cfg.contact.email_to or "", out.title, text)
    message["Reply-To"] = out.email
    email.send(settings, message)


SENDERS: dict[str, Sender] = {"webhook": send_webhook, "email": send_email}


def channels(cfg: AppConfig) -> dict[str, bool]:
    """Which channels this server can use."""
    return {"webhook": bool(cfg.contact.webhook_url),
            "email": bool(cfg.contact.email_to and cfg.notifications.email.configured)}
