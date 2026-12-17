"""Alembic environment: runs migrations on the connection ``portfolio.core.db`` hands over.

Run migrations with ``portfolio db ...`` (or ``portfolio.core.db.upgrade``), not the ``alembic`` command: there is no
``alembic.ini``, and the app's engine already knows where the database is.
"""

from __future__ import annotations

from alembic import context

from portfolio.core.db import Base, load_models


def run() -> None:
    """Configure Alembic with the app's models and run the migrations on the given connection."""
    connection = context.config.attributes.get("connection")
    if connection is None:
        raise RuntimeError("run migrations with `portfolio db upgrade`, not the alembic command")
    load_models()
    # Batch mode lets SQLite, which can't ALTER most things, change tables by copying them.
    context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


run()
