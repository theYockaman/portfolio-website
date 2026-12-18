"""Routes for the portfolio's content.

- ``/api/site/...``: the admin's API (admins only): the profile, projects, experience, skills, posts, uploads, the
  placeholder checklist and an export.
- The public pages (``/``, ``/projects/<slug>``, ``/blog``, ``/resume``, ``/uploads/<name>``, ``/sitemap.xml``,
  ``/robots.txt``), server-rendered with no sign-in: see ``public.py``.

No ``from __future__ import annotations`` here: the collection routes are made in a loop, and FastAPI must see
their real model classes.
"""

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from portfolio.core.actor import Actor
from portfolio.core.lifecycle import App
from portfolio.core.web import DATABASE, current_app
from portfolio.features.site import feeds, github, linkedin, seed, social, uploads
from portfolio.features.site.public import router as public
from portfolio.features.site.service import (
    COLLECTIONS,
    Placeholder,
    Profile,
    ProfileIn,
    SiteService,
    Upload,
)
from portfolio.features.users.auth import ADMIN, CURRENT_ACTOR

router = APIRouter(prefix="/api/site", tags=["site"], dependencies=[ADMIN])


def service(session: Session = DATABASE, actor: Actor = CURRENT_ACTOR) -> SiteService:
    """A SiteService on this request's session, acting as the signed-in admin."""
    return SiteService(session, actor)


def unprocessable(error: ValueError) -> HTTPException:
    """A 422 carrying the error's message."""
    return HTTPException(status_code=422, detail=str(error))


@router.get("/profile")
def get_profile(site: SiteService = Depends(service)) -> Profile:
    """The profile."""
    return site.profile()


@router.put("/profile")
def put_profile(profile: ProfileIn, site: SiteService = Depends(service)) -> Profile:
    """Replace the profile."""
    return site.save_profile(profile)


class Order(BaseModel):
    """Ids in their new display order."""

    ids: list[int]


def add_collection(name: str) -> None:
    """Add list, get, create, replace, delete and reorder routes for one collection."""
    kind = COLLECTIONS[name]
    model_in, model = kind.model_in, kind.model

    def list_items(site: SiteService = Depends(service)) -> list[model]:  # type: ignore[valid-type]
        """Every item, in display order."""
        return site.items(name)

    def get_item(item_id: int, site: SiteService = Depends(service)) -> model:  # type: ignore[valid-type]
        """One item."""
        found = site.item(name, item_id)
        if found is None:
            raise HTTPException(status_code=404, detail="Not found")
        return found

    def create_item(data: model_in, site: SiteService = Depends(service)) -> model:  # type: ignore[valid-type]
        """Add an item."""
        try:
            return site.create(name, data)
        except ValueError as exc:
            raise unprocessable(exc) from exc

    def replace_item(item_id: int, data: model_in,  # type: ignore[valid-type]
                     site: SiteService = Depends(service)) -> model:  # type: ignore[valid-type]
        """Replace an item."""
        try:
            found = site.replace(name, item_id, data)
        except ValueError as exc:
            raise unprocessable(exc) from exc
        if found is None:
            raise HTTPException(status_code=404, detail="Not found")
        return found

    def delete_item(item_id: int, site: SiteService = Depends(service)) -> None:
        """Delete an item."""
        if not site.delete(name, item_id):
            raise HTTPException(status_code=404, detail="Not found")

    def reorder_items(order: Order, site: SiteService = Depends(service)) -> list[model]:  # type: ignore[valid-type]
        """Save a new display order."""
        try:
            return site.reorder(name, order.ids)
        except ValueError as exc:
            raise unprocessable(exc) from exc

    tag = f"site: {name}"
    router.add_api_route(f"/{name}", list_items, methods=["GET"], tags=[tag], name=f"list_{name}")
    router.add_api_route(f"/{name}", create_item, methods=["POST"], status_code=201, tags=[tag],
                         name=f"create_{name}")
    router.add_api_route(f"/{name}/reorder", reorder_items, methods=["POST"], tags=[tag], name=f"reorder_{name}")
    router.add_api_route(f"/{name}/{{item_id}}", get_item, methods=["GET"], tags=[tag], name=f"get_{name}")
    router.add_api_route(f"/{name}/{{item_id}}", replace_item, methods=["PUT"], tags=[tag],
                         name=f"replace_{name}")
    router.add_api_route(f"/{name}/{{item_id}}", delete_item, methods=["DELETE"], status_code=204, tags=[tag],
                         name=f"delete_{name}")


for collection in COLLECTIONS:
    add_collection(collection)


@router.get("/uploads")
def list_uploads(site: SiteService = Depends(service)) -> list[Upload]:
    """Every upload, newest first."""
    return site.uploads()


@router.post("/uploads", status_code=201)
async def add_upload(request: Request, filename: str = "file", app: App = Depends(current_app),
                     site: SiteService = Depends(service)) -> Upload:
    """Store the request body as a file: ``POST /api/site/uploads?filename=resume.pdf`` with the raw bytes."""
    limit = app.cfg.site.upload_max_mb * 1024 * 1024
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > limit:
        raise HTTPException(status_code=413, detail=f"the file is over {app.cfg.site.upload_max_mb} MB")
    data = await request.body()
    try:
        name, content_type = uploads.store(app.cfg.paths.uploads, filename, data, limit)
    except ValueError as exc:
        raise unprocessable(exc) from exc
    return site.add_upload(name, filename[:200], content_type, len(data))


@router.delete("/uploads/{upload_id}", status_code=204)
def delete_upload(upload_id: int, app: App = Depends(current_app), site: SiteService = Depends(service)) -> None:
    """Delete an upload and its file."""
    found = site.remove_upload(upload_id)
    if found is None:
        raise HTTPException(status_code=404, detail="Not found")
    uploads.remove(app.cfg.paths.uploads, found.name)


@router.post("/linkedin")
async def linkedin_import(request: Request, apply: bool = False, overwrite_edited: bool = False,
                          app: App = Depends(current_app), session: Session = DATABASE,
                          actor: Actor = CURRENT_ACTOR) -> linkedin.Result:
    """Read a LinkedIn data export (the zip as the raw body): a preview, or with ``apply=true`` the import.

    Fields you edited since the last import are kept and listed as conflicts unless ``overwrite_edited=true``.
    """
    limit = app.cfg.site.upload_max_mb * 1024 * 1024
    data = await request.body()
    if len(data) > limit:
        raise HTTPException(status_code=413, detail=f"the file is over {app.cfg.site.upload_max_mb} MB")
    try:
        return linkedin.LinkedInImport(session, actor).run(data, apply=apply, overwrite_edited=overwrite_edited)
    except linkedin.ImportProblem as exc:
        session.rollback()
        raise unprocessable(exc) from exc


@router.get("/github")
def github_status(session: Session = DATABASE) -> dict[str, Any]:
    """The cached GitHub data's state, and every public repository (to choose which to hide)."""
    return github.status(session)


@router.get("/feeds")
def feeds_status(site: SiteService = Depends(service)) -> list[dict[str, Any]]:
    """Each profile link: whether it shows live posts, where from, and how the last read went."""
    return feeds.status(site.session, site.profile())


@router.post("/feeds/refresh")
def feeds_refresh(site: SiteService = Depends(service)) -> list[dict[str, Any]]:
    """Read every ticked feed now (the worker also does it hourly)."""
    return feeds.refresh(site.session, site.profile())


@router.post("/github/refresh")
def github_refresh(app: App = Depends(current_app), session: Session = DATABASE) -> dict[str, Any]:
    """Fetch the profile's public GitHub data now."""
    return github.refresh(session, app.cfg)


class LookupIn(BaseModel):
    """A link to look up."""

    url: str


@router.post("/media/lookup")
def media_lookup(body: LookupIn) -> dict[str, Any]:
    """A video's or post's title from its platform's keyless oEmbed, and whether it embeds as a player."""
    found = social.embed(body.url)
    try:
        details = social.lookup(body.url)
    except ValueError as exc:
        raise unprocessable(exc) from exc
    except ConnectionError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {**details, "embed": found.provider if found else None}


@router.get("/placeholders")
def placeholders(site: SiteService = Depends(service)) -> list[Placeholder]:
    """Everything still to fill in before going live."""
    return site.placeholders()


@router.get("/export")
def export(session: Session = DATABASE) -> dict[str, Any]:
    """All content as JSON, in ``content/site/seed.json``'s shape."""
    return seed.export(session)


routers = [router, public]
