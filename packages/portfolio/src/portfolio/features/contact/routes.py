"""Contact routes.

Public (no sign-in; the form carries no cookie, so there is nothing for another site to borrow):
- ``POST /contact``: the HTML form (works without JavaScript); answers with a redirect back to the form.
- ``POST /api/contact``: the same as JSON, for the page's script. 202 when taken, 422 for a field to fix,
  429 when over the limit.

Admin: ``/api/contact/messages`` lists, marks read, retries and deletes messages; ``/api/contact/status`` says
which delivery channels are set up.
"""

from __future__ import annotations

import asyncio
from typing import Any
from urllib.parse import parse_qs, quote

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from portfolio.core.lifecycle import App
from portfolio.core.logging import get_logger
from portfolio.core.web import DATABASE, current_app
from portfolio.features.contact import delivery
from portfolio.features.contact.service import ContactIn, ContactService, Message, RateLimited
from portfolio.features.users.auth import ADMIN

log = get_logger("contact")
public = APIRouter(tags=["contact"])
admin = APIRouter(prefix="/api/contact", tags=["contact"], dependencies=[ADMIN])
routers = [public, admin]
MAX_FORM_BYTES = 64 * 1024


def client_address(request: Request, app: App) -> str:
    """Who sent the request: the last X-Forwarded-For entry behind a trusted proxy (Caddy), else the peer."""
    if app.cfg.contact.trust_forwarded_for:
        forwarded = request.headers.get("x-forwarded-for", "")
        hops = [hop.strip() for hop in forwarded.split(",") if hop.strip()]
        if hops:
            return hops[-1]
    return request.client.host if request.client else "unknown"


def deliver_now(app: App, message_id: int) -> None:
    """Try to deliver one new message right away, on a session of its own (the worker retries)."""
    try:
        with app.session() as session:
            ContactService(session, app.cfg).deliver_due(only=message_id)
    except Exception as exc:  # noqa: BLE001 - the worker picks it up again
        log.warning("contact.deliver_failed", error=str(exc))


def take(form: ContactIn, request: Request, app: App, session: Session,
         tasks: BackgroundTasks) -> tuple[int, str]:
    """Store the message and queue its delivery; returns (status code, message for the person)."""
    try:
        message = ContactService(session, app.cfg).submit(form, client_address(request, app))
    except RateLimited as exc:
        return 429, str(exc)
    except ValueError as exc:
        return 422, str(exc)
    if message is not None:
        tasks.add_task(asyncio.to_thread, deliver_now, app, message.id)
    return 202, "Thanks, your message is on its way. I'll reply by email."


@public.post("/contact", include_in_schema=False)
async def contact_form(request: Request, tasks: BackgroundTasks, session: Session = DATABASE,
                       app: App = Depends(current_app)) -> RedirectResponse:
    """The plain HTML form: store it, then go back to the form with a result."""
    raw = (await request.body())[:MAX_FORM_BYTES].decode("utf-8", "replace")
    fields = {key: values[0] for key, values in parse_qs(raw).items() if values}
    form = ContactIn(name=fields.get("name", ""), email=fields.get("email", ""),
                     message=fields.get("message", ""), website=fields.get("website", ""))
    status, text = take(form, request, app, session, tasks)
    target = "/?sent=1#contact" if status == 202 else f"/?error={quote(text)}#contact"
    return RedirectResponse(target, status_code=303)


@public.post("/api/contact", status_code=202)
def contact_json(form: ContactIn, request: Request, tasks: BackgroundTasks, session: Session = DATABASE,
                 app: App = Depends(current_app)) -> JSONResponse:
    """The form as JSON: ``{name, email, message, website}``."""
    status, text = take(form, request, app, session, tasks)
    body: dict[str, Any] = {"ok": True, "message": text} if status == 202 else {"detail": text}
    return JSONResponse(body, status_code=status)


class ReadChange(BaseModel):
    """Mark a message read or unread."""

    read: bool


class Status(BaseModel):
    """Which ways out are set up, and how many messages are unread."""

    webhook: bool
    email: bool
    unread: int


def service(session: Session = DATABASE, app: App = Depends(current_app)) -> ContactService:
    """A ContactService on this request's session."""
    return ContactService(session, app.cfg)


@admin.get("/status")
def status(app: App = Depends(current_app), contact: ContactService = Depends(service)) -> Status:
    """Delivery channels and the unread count."""
    return Status(**delivery.channels(app.cfg), unread=contact.unread())


@admin.get("/messages")
def list_messages(contact: ContactService = Depends(service)) -> list[Message]:
    """The newest 200 messages."""
    return contact.recent()


@admin.patch("/messages/{message_id}")
def mark_message(message_id: int, change: ReadChange, contact: ContactService = Depends(service)) -> Message:
    """Mark a message read or unread."""
    found = contact.mark(message_id, read=change.read)
    if found is None:
        raise HTTPException(status_code=404, detail="No such message")
    return found


@admin.post("/messages/{message_id}/retry")
def retry_message(message_id: int, contact: ContactService = Depends(service)) -> Message:
    """Queue a stored or failed message for delivery again."""
    found = contact.retry(message_id)
    if found is None:
        raise HTTPException(status_code=404, detail="No such message")
    return found


@admin.delete("/messages/{message_id}", status_code=204)
def delete_message(message_id: int, contact: ContactService = Depends(service)) -> None:
    """Delete a message."""
    if not contact.delete(message_id):
        raise HTTPException(status_code=404, detail="No such message")
