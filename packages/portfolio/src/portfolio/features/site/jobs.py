"""Site jobs for the worker: a daily archive of the uploads folder next to the database backups."""

from __future__ import annotations

import asyncio
import tarfile
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from portfolio.core.logging import get_logger

if TYPE_CHECKING:
    from portfolio.core.lifecycle import App

log = get_logger("site")
PREFIX = "uploads-"


def archive_uploads(uploads: Path, backups: Path, keep: int, now: datetime | None = None) -> Path:
    """Write ``uploads-<UTC time>.tar.gz`` of every upload into ``backups``; keep the newest ``keep``."""
    backups.mkdir(parents=True, exist_ok=True)
    stamp = (now or datetime.now(UTC)).strftime("%Y%m%dT%H%M%SZ")
    target = backups / f"{PREFIX}{stamp}.tar.gz"
    partial = target.with_name(f".{target.name}.partial")
    with tarfile.open(partial, "w:gz") as archive:
        for path in sorted(uploads.glob("*")):
            if path.is_file() and not path.name.startswith("."):
                archive.add(path, arcname=f"uploads/{path.name}")
    partial.replace(target)
    archives = sorted(backups.glob(f"{PREFIX}*.tar.gz"), reverse=True)
    for old in archives[max(keep, 1):]:
        old.unlink()
    return target


def register(app: App) -> None:
    """Add the site job handlers."""

    @app.jobs.handler("site.archive_uploads")
    async def archive(_payload: dict[str, Any]) -> str:
        """Archive the uploads folder (scheduled daily, with the database backup)."""
        paths, keep = app.cfg.paths, app.cfg.backups.keep_daily + app.cfg.backups.keep_weekly
        target = await asyncio.to_thread(archive_uploads, paths.uploads, paths.backups, keep)
        log.info("site.uploads_archived", file=target.name)
        return target.name
