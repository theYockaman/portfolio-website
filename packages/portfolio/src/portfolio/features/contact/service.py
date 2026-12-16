"""Contact-form messages: take one in (spam checks first), deliver it, and list them for the admin.

Spam protection:
- a honeypot field (``website``) that people never see; a filled one is answered "sent" and dropped;
- a per-address limit (``per_ip_limit`` messages per ``per_ip_window_minutes``) and a site-wide hourly limit.
Addresses are stored only as a hash.

Delivery, from the worker every minute (and once right after the message arrives): the webhook first, then
email after ``webhook_attempts`` failures or when there's no webhook. With neither set up the message is kept
("stored") for the admin's Messages page. After ``max_attempts`` it's marked "failed" and still kept.
"""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime, timedelta

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from portfolio.core.config import AppConfig
from portfolio.features.contact import delivery
from portfolio.features.contact.models import MessageRow
from portfolio.integrations import webhook

EMAIL = re.compile(r"^[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+$")


class RateLimited(Exception):
    """Too many messages; try again later."""


class ContactIn(BaseModel):
    """What the form sends. ``website`` is the honeypot: real people leave it empty."""

    name: str = ""
    email: str = ""
    message: str = ""
    website: str = ""


class Message(BaseModel):
    """A stored message, as the admin sees it."""

    id: int
    name: str
    email: str
    body: str
    created_at: str
    status: str
    via: str | None
    attempts: int
    last_error: str | None
    read: bool


def sender_hash(address: str) -> str:
    """A hash of the sender's network address, so limits work without storing the address."""
    return hashlib.sha256(f"portfolio-contact:{address}".encode()).hexdigest()[:32]


def check(form: ContactIn, max_length: int) -> tuple[str, str, str]:
    """The cleaned name, email and message; ValueError with a message for the person when one is wrong."""
    name, address, body = form.name.strip(), form.email.strip(), form.message.strip()
    if not name or len(name) > 100:
        raise ValueError("Please add your name (up to 100 characters).")
    if not EMAIL.match(address) or len(address) > 200:
        raise ValueError("Please add an email address I can reply to.")
    if len(body) < 10:
        raise ValueError("Please write a little more (at least 10 characters).")
    if len(body) > max_length:
        raise ValueError(f"Please keep it under {max_length} characters.")
    return name, address, body


def stamp(moment: datetime) -> str:
    """A UTC time the way the database stores them."""
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class ContactService:
    """Take, deliver and list contact messages."""

    def __init__(self, session: Session, cfg: AppConfig):
        """Use the caller's session and the app's settings."""
        self.session = session
        self.cfg = cfg

    def submit(self, form: ContactIn, address: str, *, now: datetime | None = None) -> Message | None:
        """Store a message for delivery. None when the honeypot caught it (answer "sent" anyway).

        ValueError for a field to fix, RateLimited when this sender or the site is over its limit."""
        if form.website.strip():
            return None
        name, email, body = check(form, self.cfg.contact.max_length)
        now = now or datetime.now(UTC)
        settings = self.cfg.contact
        sender = sender_hash(address)
        window = stamp(now - timedelta(minutes=settings.per_ip_window_minutes))
        recent = self.session.scalar(select(func.count()).select_from(MessageRow).where(
            MessageRow.sender == sender, MessageRow.created_at >= window)) or 0
        hourly = self.session.scalar(select(func.count()).select_from(MessageRow).where(
            MessageRow.created_at >= stamp(now - timedelta(hours=1)))) or 0
        if recent >= settings.per_ip_limit or hourly >= settings.hourly_limit:
            raise RateLimited("Too many messages. Please try again a little later.")
        row = MessageRow(name=name, email=email, body=body, sender=sender, created_at=stamp(now),
                         status="pending", attempts=0)
        self.session.add(row)
        self.session.commit()
        return to_message(row)

    def plan(self, row: MessageRow) -> str | None:
        """The channel to try next for ``row``, or None when nothing is set up."""
        can = delivery.channels(self.cfg)
        if can["webhook"] and (row.attempts < self.cfg.contact.webhook_attempts or not can["email"]):
            return "webhook"
        if can["email"]:
            return "email"
        return None

    def deliver(self, row: MessageRow, now: datetime) -> str:
        """Try to send one message; returns its new status. The caller commits."""
        channel = self.plan(row)
        if channel is None:
            row.status = "stored"
            return row.status
        base = self.cfg.site.public_url or self.cfg.notifications.public_url
        link = f"{base.rstrip('/')}/admin/#/messages" if base else None
        out = delivery.Outgoing(channel, row.id, row.name, row.email, row.body, link)
        row.attempts += 1
        try:
            delivery.SENDERS[channel](self.cfg, out)
        except Exception as exc:  # noqa: BLE001 - any failure is retried
            row.last_error = f"{channel}: {exc}"[:500]
            if isinstance(exc, webhook.Rejected):
                # A bad token or field: go straight to email if there is one, else give up.
                if delivery.channels(self.cfg)["email"]:
                    row.attempts = max(row.attempts, self.cfg.contact.webhook_attempts)
                    row.next_attempt_at = None
                    return self.deliver(row, now)
                row.status, row.next_attempt_at = "failed", None
                return row.status
            if row.attempts >= self.cfg.contact.max_attempts:
                row.status = "failed"
                row.next_attempt_at = None
            else:
                delay = min(2 ** (row.attempts - 1), 60)
                row.next_attempt_at = stamp(now + timedelta(minutes=delay))
            return row.status
        row.status, row.via, row.next_attempt_at, row.last_error = "sent", channel, None, None
        return row.status

    def deliver_due(self, *, now: datetime | None = None, only: int | None = None) -> dict[str, int]:
        """Send every pending message whose time has come (or just ``only``); counts by new status."""
        now = now or datetime.now(UTC)
        due = select(MessageRow).where(MessageRow.status == "pending")
        due = due.where((MessageRow.next_attempt_at.is_(None)) | (MessageRow.next_attempt_at <= stamp(now)))
        if only is not None:
            due = due.where(MessageRow.id == only)
        counts: dict[str, int] = {}
        for row in self.session.scalars(due.order_by(MessageRow.id).limit(50)).all():
            status = self.deliver(row, now)
            counts[status] = counts.get(status, 0) + 1
            self.session.commit()
        return counts

    def recent(self, limit: int = 200) -> list[Message]:
        """The newest messages."""
        rows = self.session.scalars(select(MessageRow).order_by(MessageRow.id.desc()).limit(limit))
        return [to_message(row) for row in rows]

    def unread(self) -> int:
        """How many messages are unread."""
        return self.session.scalar(select(func.count()).select_from(MessageRow)
                                   .where(MessageRow.read.is_(False))) or 0

    def mark(self, message_id: int, *, read: bool) -> Message | None:
        """Mark a message read or unread; None when it doesn't exist."""
        row = self.session.get(MessageRow, message_id)
        if row is None:
            return None
        row.read = read
        self.session.commit()
        return to_message(row)

    def retry(self, message_id: int) -> Message | None:
        """Put a failed or stored message back in the queue."""
        row = self.session.get(MessageRow, message_id)
        if row is None:
            return None
        row.status, row.attempts, row.next_attempt_at = "pending", 0, None
        self.session.commit()
        return to_message(row)

    def delete(self, message_id: int) -> bool:
        """Delete a message; False when it doesn't exist."""
        row = self.session.get(MessageRow, message_id)
        if row is None:
            return False
        self.session.delete(row)
        self.session.commit()
        return True


def to_message(row: MessageRow) -> Message:
    """The API's view of a stored message."""
    return Message.model_validate(row, from_attributes=True)

