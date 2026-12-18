"""The public pages, the admin's site API and the contact form, end to end."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from portfolio.core.config import load_config
from portfolio.core.lifecycle import App
from portfolio.features.site import seed
from portfolio.features.users.service import UsersService
from portfolio.testing import Outbox
from portfolio_api.main import create_app

REPO = Path(__file__).resolve().parents[3]
PASSWORD = "correct horse battery"
BROWSER = {"X-Requested-With": "portfolio"}


def make_client(tmp_path: Path, **overrides: object) -> TestClient:
    """A test client for an app rooted in ``tmp_path``."""
    for folder in ("content", "packages"):
        (tmp_path / folder).mkdir(exist_ok=True)
    return TestClient(create_app(load_config(tmp_path, use_local=False, **overrides)))


def add_user(client: TestClient, username: str, role: str = "staff") -> None:
    """Create a user directly in the running app's database."""
    running = client.app.state.app
    with running.session() as session:
        UsersService(session, running.cfg.auth).create(username, PASSWORD, role)


def sign_in(client: TestClient, username: str) -> dict[str, str]:
    """Sign in with a bearer session and return the header."""
    response = client.post("/api/auth/login", headers=BROWSER,
                           json={"username": username, "password": PASSWORD, "bearer": True})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


def load_seed(client: TestClient) -> None:
    """Load the repository's seed into the running app."""
    running: App = client.app.state.app
    with running.session() as session:
        seed.load(session, seed.seed_folder(REPO / "content"), running.cfg.paths.uploads)


@pytest.fixture
def visitor(tmp_path: Path) -> Iterator[TestClient]:
    """A seeded site and a visitor who isn't signed in."""
    with make_client(tmp_path, site={"public_url": "https://nathan.example"}) as started:
        add_user(started, "admin", "admin")
        load_seed(started)
        yield started


@pytest.fixture
def admin(visitor: TestClient) -> TestClient:
    """The same site, signed in as the admin."""
    visitor.headers.update(sign_in(visitor, "admin"))
    return visitor


def test_home_shows_the_first_screen_and_every_section(visitor: TestClient) -> None:
    """Home shows the first screen and every section."""
    page = visitor.get("/")
    assert page.status_code == 200 and page.headers["content-type"].startswith("text/html")
    html = page.text
    first_screen = html[: html.index('id="about"')]
    for piece in ("Nathan Yockey", "I build automation and AI tools", 'href="/resume"', 'href="#contact"',
                  "Contact me"):
        assert piece in first_screen
    assert "Download résumé" not in first_screen                           # no PDF yet: the /cv page instead
    for piece in ('id="work"', "Work case studies", "AI and automation", "Engineering", 'id="experience"',
                  'id="skills"', 'id="projects"', "All projects", 'id="contact"', 'name="website"'):
        assert piece in html
    assert 'property="og:title"' in html and '<link rel="canonical" href="https://nathan.example/">' in html
    assert "application/ld+json" in html
    assert 'href="/blog"' not in html                                       # no posts yet
    assert "Private repo · demo on request" in html                         # private code isn't linked
    assert 'class="fill"' in html                                           # placeholders show


def test_project_pages_and_not_found(visitor: TestClient) -> None:
    """Project pages and not found."""
    page = visitor.get("/projects/knowledge-core")
    assert page.status_code == 200
    assert "The problem" in page.text and "What I built" in page.text and "/uploads/" in page.text
    assert 'property="og:image" content="https://nathan.example/uploads/' in page.text
    missing = visitor.get("/projects/nope")
    assert missing.status_code == 404 and 'name="robots" content="noindex"' in missing.text


def test_blog_is_hidden_until_a_post_is_published(admin: TestClient) -> None:
    """Blog is hidden until a post is published."""
    assert admin.get("/blog").status_code == 404
    post = admin.get("/api/site/posts").json()[0]
    assert not post["published"]
    changed = admin.put(f"/api/site/posts/{post['id']}", json={**post, "published": True})
    assert changed.status_code == 200 and changed.json()["published_at"]
    assert admin.get("/blog").status_code == 200
    assert admin.get(f"/blog/{post['slug']}").status_code == 200
    assert 'href="/blog"' in admin.get("/").text
    assert f"/blog/{post['slug']}" in admin.get("/sitemap.xml").text


def test_sitemap_robots_static_and_resume(visitor: TestClient) -> None:
    """Sitemap robots static and resume."""
    sitemap = visitor.get("/sitemap.xml")
    assert sitemap.headers["content-type"].startswith("application/xml")
    assert "<loc>https://nathan.example/projects/winston</loc>" in sitemap.text
    assert "Disallow: /admin/" in visitor.get("/robots.txt").text
    css = visitor.get("/static/site.css")
    assert css.status_code == 200 and css.headers["content-type"].startswith("text/css")
    assert visitor.get("/static/..%2Fpublic.py").status_code == 404
    resume = visitor.get("/resume", follow_redirects=False)                # no PDF yet: the generated page
    assert resume.status_code == 302 and resume.headers["location"] == "/cv"
    assert "<loc>https://nathan.example/cv</loc>" in sitemap.text and "<lastmod>" in sitemap.text


def test_the_site_api_is_for_admins_only(visitor: TestClient, tmp_path: Path) -> None:
    """The site api is for admins only."""
    assert visitor.get("/api/site/profile").status_code == 401
    add_user(visitor, "staff")
    staff = sign_in(visitor, "staff")
    assert visitor.get("/api/site/profile", headers=staff).status_code == 403
    assert visitor.post("/api/contact/messages/1/retry", headers=staff).status_code == 403


def test_admin_edits_profile_and_uploads_a_resume(admin: TestClient) -> None:
    """Admin edits profile and uploads a resume."""
    profile = admin.get("/api/site/profile").json()
    pdf = admin.post("/api/site/uploads?filename=Resume.pdf", content=b"%PDF-1.7\n%test")
    assert pdf.status_code == 201, pdf.text
    name = pdf.json()["name"]
    saved = admin.put("/api/site/profile", json={**profile, "resume": name, "pitch": "New pitch"})
    assert saved.status_code == 200 and saved.json()["resume"] == name
    assert "New pitch" in admin.get("/").text
    redirect = admin.get("/resume", follow_redirects=False)
    assert redirect.status_code == 302 and redirect.headers["location"] == f"/uploads/{name}"
    served = admin.get(f"/uploads/{name}")
    assert served.content.startswith(b"%PDF") and served.headers["x-content-type-options"] == "nosniff"
    assert admin.post("/api/site/uploads?filename=x.svg", content=b"<svg/>").status_code == 422
    bad = admin.put("/api/site/profile", json={**profile, "accent": "red"})
    assert bad.status_code == 422
    placeholders = {p["what"] for p in admin.get("/api/site/placeholders").json()}
    assert "your résumé PDF" not in placeholders and "a photo" in placeholders
    upload_id = pdf.json()["id"]
    assert admin.delete(f"/api/site/uploads/{upload_id}").status_code == 204
    assert admin.get(f"/uploads/{name}").status_code == 404


def test_admin_crud_on_projects(admin: TestClient) -> None:
    """Admin crud on projects."""
    made = admin.post("/api/site/projects", json={"slug": "new-thing", "title": "New thing", "featured": True,
                                                    "kind": "engineering", "summary": "S"})
    assert made.status_code == 201
    assert "New thing" in admin.get("/").text
    duplicate = admin.post("/api/site/projects", json={"slug": "new-thing", "title": "Again"})
    assert duplicate.status_code == 422
    project_id = made.json()["id"]
    hidden = admin.put(f"/api/site/projects/{project_id}", json={**made.json(), "visible": False})
    assert hidden.status_code == 200
    assert admin.get("/projects/new-thing").status_code == 404
    assert admin.delete(f"/api/site/projects/{project_id}").status_code == 204
    assert admin.get(f"/api/site/projects/{project_id}").status_code == 404
    export = admin.get("/api/site/export").json()
    assert {"profile", "projects", "experience", "skills", "posts"} <= set(export)


def test_contact_json_form_and_limits(visitor: TestClient, outbox: Outbox) -> None:
    """Contact json form and limits."""
    form = {"name": "Ada", "email": "ada@example.com", "message": "We'd like to talk about a role."}
    taken = visitor.post("/api/contact", json=form)
    assert taken.status_code == 202 and taken.json()["ok"]
    bad = visitor.post("/api/contact", json={**form, "email": "nope"})
    assert bad.status_code == 422 and "email" in bad.json()["detail"]
    trapped = visitor.post("/api/contact", json={**form, "website": "spam"})
    assert trapped.status_code == 202
    plain = visitor.post("/contact", content="name=Ada&email=ada%40example.com&message=Hello+from+the+form",
                         headers={"Content-Type": "application/x-www-form-urlencoded"}, follow_redirects=False)
    assert plain.status_code == 303 and plain.headers["location"] == "/?sent=1#contact"
    assert "your message is on its way" in visitor.get("/?sent=1").text
    for _ in range(3):
        visitor.post("/api/contact", json=form)
    limited = visitor.post("/api/contact", json=form)
    assert limited.status_code == 429
    error = visitor.post("/contact", content="name=&email=x&message=y",
                         headers={"Content-Type": "application/x-www-form-urlencoded"}, follow_redirects=False)
    assert error.headers["location"].startswith("/?error=")
    visitor.headers.update(sign_in(visitor, "admin"))
    messages = visitor.get("/api/contact/messages").json()
    assert len(messages) == 3 and {m["status"] for m in messages} == {"stored"}   # nothing set up here
    status = visitor.get("/api/contact/status").json()
    assert status == {"webhook": False, "email": False, "unread": 3}
    first = messages[0]["id"]
    assert visitor.patch(f"/api/contact/messages/{first}", json={"read": True}, headers=BROWSER).json()["read"]
    assert outbox.sent == []


def test_forwarded_for_is_only_trusted_when_configured(tmp_path: Path) -> None:
    """Forwarded for is only trusted when configured."""
    form = {"name": "Ada", "email": "ada@example.com", "message": "We'd like to talk about a role."}
    with make_client(tmp_path, contact={"trust_forwarded_for": True, "per_ip_limit": 1}) as client:
        assert client.post("/api/contact", json=form, headers={"X-Forwarded-For": "1.1.1.1"}).status_code == 202
        assert client.post("/api/contact", json=form, headers={"X-Forwarded-For": "2.2.2.2"}).status_code == 202
        assert client.post("/api/contact", json=form, headers={"X-Forwarded-For": "2.2.2.2"}).status_code == 429


def test_the_admin_build_is_never_stale(tmp_path: Path) -> None:
    """The admin's page is revalidated on every visit; its hashed assets are cached for good."""
    from fastapi import FastAPI
    from portfolio_api.main import mount_web

    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html>", encoding="utf-8")
    (dist / "assets" / "index-abc123.js").write_text("1", encoding="utf-8")
    app = FastAPI()
    assert mount_web(app, dist)
    with TestClient(app) as client:
        assert client.get("/admin/").headers["cache-control"] == "no-cache"
        assert "immutable" in client.get("/admin/assets/index-abc123.js").headers["cache-control"]


def test_site_assets_carry_a_content_hash(visitor: TestClient) -> None:
    """Pages link the stylesheet with ?v=<hash>, so a deploy never leaves visitors on old CSS."""
    html = visitor.get("/").text
    assert '/static/site.css?v=' in html and '/static/site.js?v=' in html


def test_linkedin_github_and_lookup_endpoints_are_admin_only(visitor: TestClient) -> None:
    """A visitor can't import, refresh GitHub or look up media."""
    for method, path in (("post", "/api/site/linkedin"), ("get", "/api/site/github"),
                         ("post", "/api/site/github/refresh"), ("post", "/api/site/media/lookup")):
        assert getattr(visitor, method)(path, headers=BROWSER).status_code == 401, path


def test_a_bad_linkedin_upload_is_a_clear_422(admin: TestClient) -> None:
    """A file that isn't an export is refused with the reason."""
    answer = admin.post("/api/site/linkedin", headers=BROWSER, content=b"not a zip")
    assert answer.status_code == 422 and "zip" in answer.json()["detail"]


def test_github_status_before_any_fetch(admin: TestClient) -> None:
    """Before a refresh there is nothing cached, and the home page has no GitHub section."""
    status = admin.get("/api/site/github").json()
    assert status["fetched_at"] is None and status["repos"] == []
    assert 'id="github"' not in admin.get("/").text


def test_the_resume_page_is_made_from_the_content(visitor: TestClient) -> None:
    """/cv lists the experience, featured projects and skills, prints on its own, and is in the Person data."""
    page = visitor.get("/cv")
    assert page.status_code == 200
    for piece in ("Nathan Yockey", "Experience", "Selected projects", "Skills", "data-print", "Winston"):
        assert piece in page.text
    assert '<link rel="canonical" href="https://nathan.example/cv">' in page.text


def test_hiring_status_and_social_links_show_on_the_site(admin: TestClient) -> None:
    """Open to work, the scheduling link, interests, focus and JSON-LD come from the profile."""
    profile = admin.get("/api/site/profile").json()
    change = {**profile, "open_to_work": True, "open_roles": ["Backend engineer"], "work_modes": ["remote"],
              "scheduling_url": "https://cal.example/ada", "focus": "Building a **test** thing",
              "interests": [{"title": "Climbing", "note": "Bouldering on weekends"}],
              "links": [{"label": "", "url": "https://x.com/ada_example"},
                        {"label": "", "url": "https://bsky.app/profile/ada.example.com", "feed": True}]}
    saved = admin.put("/api/site/profile", json=change)
    assert saved.status_code == 200, saved.text
    html = admin.get("/").text
    for piece in ("Open to Backend engineer · Remote", "Hire me", 'href="https://cal.example/ada"', "Book a call",
                  "<strong>test</strong>", "Climbing", "Bouldering on weekends", '"@type": "Person"',
                  '"sameAs": ["https://x.com/ada_example"', 'name="twitter:creator" content="@ada_example"'):
        assert piece in html, piece
    bad = admin.put("/api/site/profile", json={**change, "scheduling_url": "javascript:alert(1)"})
    assert bad.status_code == 422


def test_project_and_post_pages_have_share_links_and_schema(admin: TestClient) -> None:
    """Share links are plain links with the page filled in; pages carry their own schema.org item."""
    page = admin.get("/projects/winston").text
    assert "https://www.linkedin.com/sharing/share-offsite/?url=https%3A%2F%2Fnathan.example%2Fprojects%2Fwinston" in page
    assert 'aria-label="Share on Bluesky"' in page and '"@type": "CreativeWork"' in page
    assert "<script src=" not in page.replace('<script src="/static/site.js', "")  # no third-party scripts
    post = admin.post("/api/site/posts", json={"slug": "hello", "title": "Hello", "body": "Hi", "published": True})
    assert post.status_code == 201, post.text
    article = admin.get("/blog/hello").text
    assert '"@type": "BlogPosting"' in article and 'aria-label="Share on X"' in article


def test_feeds_are_admin_only_and_show_from_the_cache(admin: TestClient, visitor: TestClient,
                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    """The feed status and refresh are admin-only; the home page shows cached posts without fetching."""
    from portfolio.integrations import feeds as api

    profile = admin.get("/api/site/profile").json()
    admin.put("/api/site/profile", json={**profile, "links": [
        {"label": "DEV", "url": "https://dev.to/ada", "feed": True}]})
    posts = [{"title": "Testing feeds", "url": "https://dev.to/ada/testing", "published": "2026-12-01T10:00:00+00:00",
              "summary": "A made-up post", "image": ""}]
    monkeypatch.setattr(api, "rss", lambda url, limit=10, timeout=10: posts)
    status = admin.post("/api/site/feeds/refresh").json()
    assert status[0]["count"] == 1 and status[0]["source"] == "https://dev.to/feed/ada"
    assert admin.get("/api/site/feeds").json()[0]["count"] == 1

    def no_network(*_args: object, **_kwargs: object) -> list[dict[str, str]]:
        """Fail: a page tried to read a feed."""
        raise AssertionError("pages must not fetch feeds")

    monkeypatch.setattr(api, "rss", no_network)
    visitor.headers.pop("Authorization", None)
    assert visitor.get("/api/site/feeds").status_code == 401
    home = visitor.get("/").text
    assert 'id="activity"' in home and "Testing feeds" in home and "Dec 1, 2026" in home
