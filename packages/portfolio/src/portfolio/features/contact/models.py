"""The contact-form messages table."""

from __future__ import annotations

from sqlalchemy import Boolean, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from portfolio.core.db import Base, utc_now


class MessageRow(Base):
    """One message from the contact form, and how its delivery is going."""

    __tablename__ = "contact_messages"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    email: Mapped[str] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text)
    sender: Mapped[str] = mapped_column(Text, index=True)            # a hash of the sender's address, for limits
    created_at: Mapped[str] = mapped_column(Text, default=utc_now, index=True)
    status: Mapped[str] = mapped_column(Text, default="pending")     # pending | sent | stored | failed
    via: Mapped[str | None] = mapped_column(Text, nullable=True)     # webhook | email
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    read: Mapped[bool] = mapped_column(Boolean, default=False)
