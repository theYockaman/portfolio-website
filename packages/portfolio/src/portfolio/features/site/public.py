"""The public site: server-rendered pages anyone can open, with meta tags, Open Graph cards and a sitemap.

Pages are Jinja2 templates in ``templates/``, styled by ``static/site.css``. They work without JavaScript;
``static/site.js`` only adds the theme switch, a "Copy link" button and sends the contact form without a page
reload. Share buttons are plain links to each network's share page: no tracking scripts, nothing loads from them
until a visitor clicks.
"""

from __future__ import annotations

import calendar
import hashlib
import re
import urllib.parse
from datetime import UTC, date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

from fastapi import APIRouter, Depends, Request
from fastapi.responses import (
    FileResponse,
    HTMLResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
)
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup
from sqlalchemy.orm import Session

from portfolio.core.lifecycle import App
from portfolio.core.web import DATABASE, current_app
from portfolio.features.site import feeds, github, markdown, social, uploads
from portfolio.features.site.service import (
    KINDS,
    LEVEL_TITLES,
    WORK_MODES,
    SiteContent,
    SiteService,
    kind_title,
)

HERE = Path(__file__).parent
STATIC = HERE / "static"
STATIC_NAME = re.compile(r"^[a-z0-9-]+\.(css|js|svg|png|ico|txt)$")
STATIC_TYPES = {"css": "text/css", "js": "text/javascript", "svg": "image/svg+xml", "png": "image/png",
                "ico": "image/x-icon", "txt": "text/plain"}

router = APIRouter(tags=["public"], include_in_schema=False)

templates = Environment(loader=FileSystemLoader(HERE / "templates"), autoescape=select_autoescape(["html"]),
                        trim_blocks=True, lstrip_blocks=True)


def md(source: str, heading_offset: int = 1) -> Markup:
    """Markdown as safe HTML (the renderer escapes everything itself)."""
    return Markup(markdown.render(source or "", heading_offset=heading_offset))  # noqa: S704 - escaped by render


def md_inline(source: str) -> Markup:
    """One line of Markdown (bold, links, placeholders) as safe HTML."""
    return Markup(markdown.inline(source or ""))  # noqa: S704 - escaped by inline


def month(value: str, empty: str = "Present") -> str:
    """``2024-03`` as ``Mar 2024``, ``2024`` as itself; empty as ``empty``."""
    if not value:
        return empty
    if "-" not in value:
        return value
    year, number = value.split("-")
    return f"{calendar.month_abbr[int(number)]} {year}"


templates.filters.update(md=md, md_inline=md_inline, month=month, plain=markdown.plain)
@lru_cache(maxsize=32)
def fingerprint(name: str, mtime: float) -> str:
    """A short hash of a static file's content (``mtime`` only makes an edited file hash again)."""
    return hashlib.sha256((STATIC / name).read_bytes()).hexdigest()[:10]


def static_url(name: str) -> str:
    """``/static/<name>?v=<hash>``: a new address whenever the file changes, so browsers never keep an old copy."""
    path = STATIC / name
    return f"/static/{name}?v={fingerprint(name, path.stat().st_mtime)}" if path.is_file() else f"/static/{name}"


def ago(stamp: str) -> str:
    """An ISO time as "today", "3 days ago", "2 months ago" or "over a year ago"."""
    try:
        when = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return ""
    days = (datetime.now(UTC) - when).days
    if days < 1:
        return "today"
    if days < 31:
        return f"{days} day{'s' if days != 1 else ''} ago"
    if days < 365:
        months = days // 30
        return f"{months} month{'s' if months != 1 else ''} ago"
    return "over a year ago"


def day(stamp: str) -> str:
    """An ISO time as ``Mar 4, 2026``; empty when it can't be read."""
    try:
        when = datetime.fromisoformat((stamp or "").replace("Z", "+00:00"))
    except ValueError:
        return ""
    return f"{calendar.month_abbr[when.month]} {when.day}, {when.year}"


MODE_TITLES = {"remote": "Remote", "hybrid": "Hybrid", "onsite": "On-site"}


def share_links(url: str, title: str) -> list[dict[str, str]]:
    """Plain share links (no scripts) for a page: each network's own share address, with the page filled in."""
    quote = urllib.parse.quote
    page, text = quote(url, safe=""), quote(title, safe="")
    return [
        {"key": "linkedin", "name": "LinkedIn", "href": f"https://www.linkedin.com/sharing/share-offsite/?url={page}"},
        {"key": "x", "name": "X", "href": f"https://x.com/intent/post?text={text}&url={page}"},
        {"key": "bluesky", "name": "Bluesky", "href": f"https://bsky.app/intent/compose?text={text}%20{page}"},
        {"key": "reddit", "name": "Reddit", "href": f"https://www.reddit.com/submit?url={page}&title={text}"},
        {"key": "hackernews", "name": "Hacker News",
         "href": f"https://news.ycombinator.com/submitlink?u={page}&t={text}"},
        {"key": "email", "name": "Email", "href": f"mailto:?subject={text}&body={page}"},
    ]


def x_handle(content: SiteContent) -> str:
    """``@name`` from the profile's X link, for Twitter cards; empty without one."""
    for link in content.profile.links:
        if social.platform(link.url).key == "x":
            name = urllib.parse.urlsplit(link.url).path.strip("/").split("/")[0]
            if re.fullmatch(r"[A-Za-z0-9_]{1,15}", name):
                return "@" + name
    return ""


templates.filters.update(ago=ago, day=day)
templates.globals.update(kind_title=kind_title, current_year=lambda: date.today().year, icon=social.icon,
                         platform=social.platform, embed=social.embed, static_url=static_url,
                         level_title=LEVEL_TITLES.get, mode_title=MODE_TITLES.get, share_links=share_links,
                         work_modes=WORK_MODES)


def site_url(request: Request, app: App) -> str:
    """The site's public address, without a trailing slash."""
    configured = app.cfg.site.public_url
    return (configured or str(request.base_url)).rstrip("/")


def person(content: SiteContent, base: str) -> dict[str, Any]:
    """The schema.org ``Person`` search engines read: only what the site itself shows."""
    profile = content.profile
    data: dict[str, Any] = {"@type": "Person", "@id": f"{base}/#person", "name": profile.name, "url": f"{base}/"}
    if markdown.plain(profile.pitch):
        data["description"] = markdown.plain(profile.pitch)
    if profile.roles:
        data["jobTitle"] = profile.roles[0]
    if profile.photo:
        data["image"] = f"{base}/uploads/{profile.photo}"
    if profile.location:
        data["homeLocation"] = {"@type": "Place", "name": profile.location}
    same_as = [link.url for link in profile.links if link.url.startswith("https://")]
    if same_as:
        data["sameAs"] = same_as
    skills = list(dict.fromkeys(skill for group in content.skills for skill in group.skills))
    if skills:
        data["knowsAbout"] = skills[:40]
    job = content.current_job
    if job:
        data["worksFor"] = {"@type": "Organization", "name": markdown.plain(job.company)}
    if content.education:
        data["alumniOf"] = [{"@type": "EducationalOrganization", "name": school.school}
                            for school in content.education]
    return data


def render(name: str, request: Request, app: App, content: SiteContent, status_code: int = 200,
           ld: dict[str, Any] | None = None, **context: Any) -> HTMLResponse:
    """Render a page with what every page needs: the profile, the site address and whether the blog shows.
    ``ld`` is the page's own schema.org item; the ``Person`` is always there."""
    base = site_url(request, app)
    graph = [person(content, base)] + ([ld] if ld else [])
    page = templates.get_template(name).render(
        profile=content.profile, content=content, site_url=base, path=request.url.path,
        canonical=base + request.url.path, show_blog=bool(content.posts), twitter=x_handle(content),
        ld={"@context": "https://schema.org", "@graph": graph}, **context)
    response = HTMLResponse(page, status_code=status_code)
    response.headers["Cache-Control"] = "no-cache"
    return response


def content_for(session: Session) -> SiteContent:
    """What the public pages show, with the cached GitHub data."""
    content = SiteService(session).content()
    content.github = github.public_view(session, content.profile)
    content.feeds = feeds.public_view(session, content.profile)
    return content


def not_found(request: Request, app: App, content: SiteContent, message: str = "") -> HTMLResponse:
    """The 404 page."""
    return render("404.html", request, app, content, status_code=404, message=message,
                  title="Not found", noindex=True)


def og_image(content: SiteContent, base: str, project: Any = None) -> str:
    """The best picture for a social card: the project's first screenshot, else the photo."""
    images = [image.src for image in (project.images if project else []) if image.src]
    if not images and content.profile.photo:
        images = [content.profile.photo]
    if not images:
        images = [i.src for p in content.projects if p.featured for i in p.images if i.src][:1]
    return f"{base}/uploads/{images[0]}" if images else ""


@router.get("/", response_class=HTMLResponse)
def home(request: Request, sent: str | None = None, error: str | None = None, session: Session = DATABASE,
         app: App = Depends(current_app)) -> HTMLResponse:
    """The home page: everything on one page, the first screen first."""
    content = content_for(session)
    sections = [(kind, content.kind(kind)) for kind in KINDS if content.kind(kind)]
    return render("home.html", request, app, content, sections=sections, sent=sent == "1",
                  form_error=(error or "")[:200], image=og_image(content, site_url(request, app)))


@router.get("/projects/{slug}", response_class=HTMLResponse)
def project_page(slug: str, request: Request, session: Session = DATABASE,
                 app: App = Depends(current_app)) -> HTMLResponse:
    """One project's write-up: problem, what was built, the result, screenshots."""
    content = content_for(session)
    project = next((p for p in content.projects if p.slug == slug), None)
    if project is None:
        return not_found(request, app, content, "There's no project at this address.")
    base = site_url(request, app)
    ld = {"@type": "CreativeWork", "name": project.title, "url": f"{base}/projects/{project.slug}",
          "description": markdown.plain(project.summary or project.problem),
          "keywords": ", ".join(project.tech), "author": {"@id": f"{base}/#person"}}
    return render("project.html", request, app, content, project=project, title=project.title,
                  description=markdown.plain(project.summary or project.problem),
                  image=og_image(content, base, project), ld=ld)


@router.get("/blog", response_class=HTMLResponse)
def blog(request: Request, session: Session = DATABASE, app: App = Depends(current_app)) -> HTMLResponse:
    """The list of posts; a 404 until one is published."""
    content = content_for(session)
    if not content.posts:
        return not_found(request, app, content, "There are no posts yet.")
    return render("blog.html", request, app, content, title="Writing")


@router.get("/blog/{slug}", response_class=HTMLResponse)
def post_page(slug: str, request: Request, session: Session = DATABASE,
              app: App = Depends(current_app)) -> HTMLResponse:
    """One published post."""
    content = content_for(session)
    post = next((p for p in content.posts if p.slug == slug), None)
    if post is None:
        return not_found(request, app, content, "There's no post at this address.")
    base = site_url(request, app)
    ld = {"@type": "BlogPosting", "headline": post.title, "url": f"{base}/blog/{post.slug}",
          "description": markdown.plain(post.summary or post.body), "author": {"@id": f"{base}/#person"},
          "datePublished": post.published_at or "", "dateModified": post.updated_at}
    return render("post.html", request, app, content, post=post, title=post.title,
                  description=markdown.plain(post.summary or post.body), og_type="article",
                  image=og_image(content, base), ld=ld)


@router.get("/resume", response_model=None)
def resume(request: Request, session: Session = DATABASE,
           app: App = Depends(current_app)) -> Response:
    """The uploaded résumé PDF, or the résumé page made from the site's content."""
    content = content_for(session)
    if content.profile.resume and uploads.path_for(app.cfg.paths.uploads, content.profile.resume):
        return RedirectResponse(f"/uploads/{content.profile.resume}", status_code=302)
    return RedirectResponse("/cv", status_code=302)


@router.get("/cv", response_class=HTMLResponse)
def cv(request: Request, session: Session = DATABASE, app: App = Depends(current_app)) -> HTMLResponse:
    """A one-page résumé made from the site's content, laid out for printing or saving as a PDF."""
    content = content_for(session)
    has_pdf = bool(content.profile.resume and uploads.path_for(app.cfg.paths.uploads, content.profile.resume))
    return render("cv.html", request, app, content, title="Résumé", has_pdf=has_pdf,
                  description=f"Résumé of {content.profile.name}: experience, skills, projects and education.")


@router.get("/uploads/{name}", response_model=None)
def uploaded(name: str, app: App = Depends(current_app)) -> Response:
    """An uploaded file, cached for a day (names change whenever a file does)."""
    path = uploads.path_for(app.cfg.paths.uploads, name)
    if path is None:
        return PlainTextResponse("Not found", status_code=404)
    content_type = next((t for t, (ext, _) in uploads.TYPES.items() if name.endswith("." + ext)), None)
    response = FileResponse(path, media_type=content_type)
    response.headers["Cache-Control"] = "public, max-age=86400"
    response.headers["X-Content-Type-Options"] = "nosniff"
    if name.endswith(".pdf"):
        response.headers["Content-Disposition"] = f'inline; filename="{name}"'
    return response


@router.get("/static/{name}", response_model=None)
def static(name: str) -> Response:
    """The site's stylesheet, script and icons."""
    path = STATIC / name
    if not STATIC_NAME.match(name) or not path.is_file():
        return PlainTextResponse("Not found", status_code=404)
    response = FileResponse(path, media_type=STATIC_TYPES[name.rsplit(".", 1)[1]])
    response.headers["Cache-Control"] = "public, max-age=3600"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@router.get("/favicon.ico", response_model=None)
def favicon() -> Response:
    """The tab icon."""
    return static("favicon.svg")


@router.get("/robots.txt", response_class=PlainTextResponse)
def robots(request: Request, app: App = Depends(current_app)) -> str:
    """Let search engines in, except the admin, and point them at the sitemap."""
    return f"User-agent: *\nDisallow: /admin/\nDisallow: /api/\nSitemap: {site_url(request, app)}/sitemap.xml\n"


@router.get("/sitemap.xml", response_model=None)
def sitemap(request: Request, session: Session = DATABASE, app: App = Depends(current_app)) -> Response:
    """Every public page."""
    content = content_for(session)
    base = site_url(request, app)
    profile_day = content.profile.updated_at[:10]
    pages = [("/", profile_day), ("/cv", profile_day)]
    pages += [(f"/projects/{p.slug}", p.updated_at[:10]) for p in content.projects]
    if content.posts:
        pages += [("/blog", "")] + [(f"/blog/{p.slug}", p.updated_at[:10]) for p in content.posts]
    urls = "".join(f"<url><loc>{xml_escape(base + page)}</loc>"
                   + (f"<lastmod>{xml_escape(when)}</lastmod>" if re.fullmatch(r"\d{4}-\d{2}-\d{2}", when) else "")
                   + "</url>" for page, when in pages)
    body = f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>'
    return Response(body, media_type="application/xml")
