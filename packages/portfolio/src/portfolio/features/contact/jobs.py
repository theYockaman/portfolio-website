"""Contact jobs for the worker."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

from portfolio.core.logging import get_logger
from portfolio.features.contact.service import ContactService

if TYPE_CHECKING:
    from portfolio.core.lifecycle import App

log = get_logger("contact")


def register(app: App) -> None:
    """Add the contact job handlers."""

    def deliver() -> dict[str, int]:
        """Send what's due, on a session of its own (in a worker thread: sending blocks)."""
        with app.session() as session:
            return ContactService(session, app.cfg).deliver_due()

    @app.jobs.handler("contact.deliver")
    async def deliver_due(_payload: dict[str, Any]) -> dict[str, int]:
        """Send pending contact messages whose time has come (scheduled every minute)."""
        counts = await asyncio.to_thread(deliver)
        if counts:
            log.info("contact.delivered", **counts)
        return counts
