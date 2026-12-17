"""The contact feature: spam checks, limits, and delivery by webhook with email as the fallback."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from portfolio.core.config import AppConfig, load_config
from portfolio.features.contact import delivery
from portfolio.features.contact.models import MessageRow
from portfolio.features.contact.service import ContactIn, ContactService, RateLimited
from portfolio.integrations import webhook
from portfolio.testing import Outbox

NOW = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)
FORM = ContactIn(name="Ada Recruiter", email="ada@example.com", message="We'd like to talk about a role.")


def configure(tmp_path: Path, **contact: object) -> AppConfig:
    """A config with contact settings (and SMTP, so email can be the fallback)."""
    for folder in ("content", "packages"):
        (tmp_path / folder).mkdir(exist_ok=True)
    return load_config(tmp_path, use_local=False, contact=contact, notifications={
        "public_url": "https://example.dev",
        "email": {"host": "smtp.example.com", "from_address": "Site <site@example.com>"}})


def test_the_honeypot_drops_quietly(session: Session, cfg: AppConfig) -> None:
    """The honeypot drops quietly."""
    contact = ContactService(session, cfg)
    assert contact.submit(FORM.model_copy(update={"website": "http://spam"}), "1.2.3.4", now=NOW) is None
    assert contact.recent() == []


@pytest.mark.parametrize(("change", "error"), [
    ({"name": ""}, "name"), ({"email": "nope"}, "email"), ({"message": "hi"}, "more"),
    ({"message": "x" * 6000}, "under"),
])
def test_fields_are_checked(session: Session, cfg: AppConfig, change: dict, error: str) -> None:
    """Fields are checked."""
    with pytest.raises(ValueError, match=error):
        ContactService(session, cfg).submit(FORM.model_copy(update=change), "1.2.3.4", now=NOW)


def test_per_address_and_hourly_limits(session: Session, cfg: AppConfig) -> None:
    """Per address and hourly limits."""
    contact = ContactService(session, cfg)
    for _ in range(cfg.contact.per_ip_limit):
        assert contact.submit(FORM, "1.2.3.4", now=NOW)
    with pytest.raises(RateLimited):
        contact.submit(FORM, "1.2.3.4", now=NOW)
    assert contact.submit(FORM, "5.6.7.8", now=NOW)               # another sender is fine
    later = NOW + timedelta(minutes=cfg.contact.per_ip_window_minutes + 1)
    assert contact.submit(FORM, "1.2.3.4", now=later)              # and the window passes
    rows = session.query(MessageRow).all()
    assert all("1.2.3.4" not in row.sender for row in rows)        # only a hash is kept
    tight = cfg.model_copy(update={"contact": cfg.contact.model_copy(update={"hourly_limit": len(rows)})})
    with pytest.raises(RateLimited):
        ContactService(session, tight).submit(FORM, "9.9.9.9", now=later)


def test_webhook_first_then_email(tmp_path: Path, session: Session, outbox: Outbox) -> None:
    """Webhook first then email."""
    cfg = configure(tmp_path, webhook_url="http://127.0.0.1:8180/api/events", webhook_token="nk_test",
                    email_to="me@example.com", webhook_attempts=2)
    contact = ContactService(session, cfg)
    message = contact.submit(FORM, "1.2.3.4", now=NOW)
    assert message is not None
    outbox.fail("webhook", times=5)
    assert contact.deliver_due(now=NOW) == {"pending": 1}
    assert contact.deliver_due(now=NOW) == {}                              # waits for its retry time
    assert contact.deliver_due(now=NOW + timedelta(minutes=1)) == {"pending": 1}
    assert contact.deliver_due(now=NOW + timedelta(minutes=5)) == {"sent": 1}   # third try: email
    sent = outbox.sent[-1]
    assert sent.channel == "email" and sent.email == "ada@example.com"
    assert sent.link == "https://example.dev/admin/#/messages"
    stored = contact.recent()[0]
    assert stored.status == "sent" and stored.via == "email" and stored.attempts == 3


def test_webhook_event_matches_notifications_kit(tmp_path: Path, session: Session, outbox: Outbox) -> None:
    """Webhook event matches notifications kit."""
    cfg = configure(tmp_path, webhook_url="http://127.0.0.1:8180/api/events")
    contact = ContactService(session, cfg)
    message = contact.submit(FORM, "1.2.3.4", now=NOW)
    assert contact.deliver_due(now=NOW) == {"sent": 1}
    event = outbox.sent[0].event()
    assert set(event) == {"kind", "title", "body", "priority", "link", "tags", "needs_you", "dedupe_key"}
    assert event["kind"] == "contact.message" and event["dedupe_key"] == f"portfolio-contact-{message.id}"
    assert "ada@example.com" in event["body"] and event["needs_you"] is True


def test_nothing_set_up_keeps_the_message(session: Session, cfg: AppConfig, outbox: Outbox) -> None:
    """Nothing set up keeps the message."""
    contact = ContactService(session, cfg)
    message = contact.submit(FORM, "1.2.3.4", now=NOW)
    assert contact.deliver_due(now=NOW) == {"stored": 1}
    assert outbox.sent == []
    assert contact.retry(message.id).status == "pending"
    assert contact.mark(message.id, read=True).read and contact.unread() == 0
    assert contact.delete(message.id) and not contact.delete(message.id)


def test_gives_up_after_max_attempts(tmp_path: Path, session: Session, outbox: Outbox) -> None:
    """Gives up after max attempts."""
    cfg = configure(tmp_path, webhook_url="http://127.0.0.1:8180/api/events", max_attempts=2)
    contact = ContactService(session, cfg)
    contact.submit(FORM, "1.2.3.4", now=NOW)
    outbox.fail("webhook", times=9)
    contact.deliver_due(now=NOW)
    assert contact.deliver_due(now=NOW + timedelta(hours=1)) == {"failed": 1}
    assert "fake webhook failure" in (contact.recent()[0].last_error or "")


def test_webhook_request_shape() -> None:
    """Webhook request shape."""
    request = webhook.request("https://hub.example/api/events", {"kind": "k"}, token="nk_x")
    assert request.get_method() == "POST" and request.get_header("Authorization") == "Bearer nk_x"
    assert json.loads(request.data) == {"kind": "k"}
    with pytest.raises(ValueError):
        webhook.request("file:///etc/passwd", {})


def test_the_test_plugin_fakes_every_channel() -> None:
    """The test plugin fakes every channel."""
    assert set(delivery.SENDERS) == set(delivery.CHANNELS)
    assert all(sender.__name__ == "send" for sender in delivery.SENDERS.values())


def test_a_rejected_webhook_goes_straight_to_email(tmp_path: Path, session: Session, outbox: Outbox,
                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    """A 401 or 422 from notifications-kit isn't retried: email takes over at once, or the message fails."""
    def rejected(cfg: AppConfig, out: delivery.Outgoing) -> None:
        """notifications-kit refusing the message."""
        raise webhook.Rejected(422, "webhook answered 422: bad field")

    monkeypatch.setitem(delivery.SENDERS, "webhook", rejected)
    cfg = configure(tmp_path, webhook_url="http://127.0.0.1:8180/api/events", email_to="me@example.com")
    contact = ContactService(session, cfg)
    contact.submit(FORM, "1.2.3.4", now=NOW)
    assert contact.deliver_due(now=NOW) == {"sent": 1}
    assert outbox.sent[-1].channel == "email"
    (tmp_path / "w").mkdir()
    only_webhook = configure(tmp_path / "w", webhook_url="http://127.0.0.1:8180/api/events")
    other = ContactService(session, only_webhook)
    other.submit(FORM, "5.6.7.8", now=NOW)
    assert other.deliver_due(now=NOW) == {"failed": 1}


def test_webhook_status_codes(monkeypatch: pytest.MonkeyPatch) -> None:
    """4xx answers are Rejected; 429 and 5xx stay retryable."""
    import io
    import urllib.error

    def answer(code: int):  # noqa: ANN202 - a fake urlopen
        """A urlopen that always answers ``code``."""
        def fake(request: object, timeout: float = 0) -> None:
            """Raise the HTTP error."""
            raise urllib.error.HTTPError("http://x", code, "no", {}, io.BytesIO(b"{}"))  # type: ignore[arg-type]
        return fake

    for code, kind in ((401, webhook.Rejected), (422, webhook.Rejected), (429, ConnectionError), (503, ConnectionError)):
        monkeypatch.setattr(webhook.urllib.request, "urlopen", answer(code))
        with pytest.raises(ConnectionError) as caught:
            webhook.post("http://127.0.0.1:8180/api/events", {})
        assert isinstance(caught.value, webhook.Rejected) == (kind is webhook.Rejected)
