"""Starting content: ``content/site/seed.json`` and its images in ``content/site/images``.

``portfolio site seed`` loads it into an empty database (``--replace`` clears the content first). Image entries
name a file in ``content/site/images``; it's copied into ``var/uploads`` like any upload. ``portfolio site export``
writes the current content back out in the same shape.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sqlalchemy import delete
from sqlalchemy.orm import Session

from portfolio.core.actor import Actor
from portfolio.features.site import uploads
from portfolio.features.site.models import ImportRow
from portfolio.features.site.service import COLLECTIONS, ProfileIn, SiteService

ACTOR = Actor.system("cli")


def seed_folder(content: Path) -> Path:
    """Where the seed lives under ``content/``."""
    return content / "site"


def is_empty(session: Session) -> bool:
    """Whether the site has no content yet (no projects and no name)."""
    site = SiteService(session, ACTOR)
    return site.count("projects") == 0 and not site.profile().name


def load(session: Session, folder: Path, uploads_folder: Path, *, replace: bool = False,
         max_bytes: int = 15 * 1024 * 1024) -> dict[str, int]:
    """Load ``folder/seed.json``; returns how many of each thing it added. ValueError when not empty."""
    if not replace and not is_empty(session):
        raise ValueError("the site already has content: pass --replace to clear it first")
    data: dict[str, Any] = json.loads((folder / "seed.json").read_text(encoding="utf-8"))
    site = SiteService(session, ACTOR)
    if replace:
        for kind in COLLECTIONS.values():
            session.execute(delete(kind.row))
        session.execute(delete(ImportRow))
        session.commit()
    stored: dict[str, str] = {}

    def upload(file_name: str) -> str:
        """Copy one seed image into uploads, once; returns its stored name ('' when missing)."""
        if not file_name:
            return ""
        if file_name not in stored:
            path = folder / "images" / file_name
            if not path.is_file():
                return ""
            name, content_type = uploads.store(uploads_folder, file_name, path.read_bytes(), max_bytes)
            site.add_upload(name, file_name, content_type, path.stat().st_size)
            stored[file_name] = name
        return stored[file_name]

    profile = dict(data.get("profile", {}))
    for key in ("photo", "resume"):
        profile[key] = upload(profile.get(key) or "") or None
    site.save_profile(ProfileIn.model_validate(profile))
    counts: dict[str, int] = {}
    for name, kind in COLLECTIONS.items():
        counts[name] = 0
        for position, item in enumerate(data.get(name, [])):
            item = dict(item)
            if "sort" in kind.model_in.model_fields:
                item.setdefault("sort", position)
            if "images" in item:
                item["images"] = [{**image, "src": upload(image.get("src", ""))} for image in item["images"]]
            site.create(name, kind.model_in.model_validate(item))
            counts[name] += 1
    return counts


def export(session: Session) -> dict[str, Any]:
    """The current content in the seed's shape (images keep their stored upload names)."""
    site = SiteService(session, ACTOR)
    drop = {"id", "updated_at", "published_at"}
    found: dict[str, Any] = {"profile": site.profile().model_dump(mode="json", exclude=drop)}
    for name in COLLECTIONS:
        found[name] = [item.model_dump(mode="json", exclude=drop) for item in site.items(name)]
    return found
