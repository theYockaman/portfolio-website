"""The portfolio's content for AI clients (MCP): what's left to fill in, the items on the site, and blog drafts.
Admins only, as in the admin pages. Nothing here publishes, hides or deletes anything. See ``portfolio.core.mcp``."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated, Any, Literal

from pydantic import Field, ValidationError
from tool_kit import ToolContext, ToolError, caller_of, tool

from portfolio.core.mcp import acting
from portfolio.features.site.service import PostIn, SiteService

Which = Annotated[Literal["projects", "experience", "education", "certifications", "skills", "media", "posts"],
                  Field(description="Which list: projects, experience (jobs), education, certifications, "
                                    "skills (skill groups), media (videos and posts elsewhere) or posts (the blog)")]
TITLES = {"projects": "title", "experience": "company", "education": "school", "certifications": "name",
          "skills": "name", "media": "title", "posts": "title"}


@contextmanager
def site_as_admin(ctx: ToolContext) -> Iterator[SiteService]:
    """The site's content, for an admin's token only."""
    if caller_of(ctx).principal.user.role != "admin":
        raise ToolError("Only an admin can see or edit the portfolio's content.")
    with acting(ctx) as (session, actor):
        try:
            yield SiteService(session, actor)
        except ValidationError as exc:
            first = exc.errors()[0]
            raise ToolError(f"{'.'.join(str(part) for part in first['loc'])}: {first['msg']}") from exc


@tool(read_only=True)
def get_site_checklist(ctx: ToolContext) -> dict[str, Any]:
    """What is still missing or marked 'fill' on the portfolio before it is ready: each with where it is and what to
    add."""
    with site_as_admin(ctx) as site:
        found = site.placeholders()
    return {"total": len(found), "to_do": [{"where": p.where, "what": p.what} for p in found]}


@tool(read_only=True)
def list_site_items(ctx: ToolContext, which: Which) -> dict[str, Any]:
    """List one kind of item on the portfolio, in the order the site shows them: ids and titles, and whether each is
    shown. get_site_item reads one in full."""
    with site_as_admin(ctx) as site:
        items = site.items(which)
    shown = [{"id": item.id, "title": getattr(item, TITLES[which])} for item in items]
    for entry, item in zip(shown, items, strict=True):
        for flag in ("visible", "featured", "published"):
            if hasattr(item, flag):
                entry[flag] = getattr(item, flag)
    return {"total": len(shown), which: shown}


@tool(read_only=True)
def get_site_item(ctx: ToolContext, which: Which,
                  item_id: Annotated[int, Field(description="The item's id, from list_site_items")]) -> dict[str, Any]:
    """Read one item on the portfolio in full, such as a project's summary, problem, what was built and the result."""
    with site_as_admin(ctx) as site:
        item = site.item(which, item_id)
    if item is None:
        raise ToolError(f"There are no {which} with id {item_id}. Use list_site_items to find it.")
    return item.model_dump(mode="json")


@tool(read_only=False)
def save_post_draft(
    ctx: ToolContext,
    title: Annotated[str, Field(description="The post's title")],
    slug: Annotated[str, Field(description="Its web address: lowercase letters, digits and hyphens, "
                                           "such as my-first-post")],
    body: Annotated[str, Field(description="The post itself, in simple Markdown")],
    summary: Annotated[str, Field(description="One or two sentences for the blog's list")] = "",
) -> dict[str, Any]:
    """Save a new blog post as a draft. It stays hidden until the owner publishes it in the admin."""
    with site_as_admin(ctx) as site:
        post = site.create("posts", PostIn(slug=slug.strip(), title=title.strip(), summary=summary, body=body))
    return {"id": post.id, "slug": post.slug, "title": post.title, "published": post.published}


TOOLS = [get_site_checklist, list_site_items, get_site_item, save_post_draft]
