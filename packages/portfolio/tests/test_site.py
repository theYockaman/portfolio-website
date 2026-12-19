"""The site feature: content editing, placeholders, the Markdown renderer, uploads and the seed."""

from __future__ import annotations

import json
import tarfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy.orm import Session

from portfolio.core.actor import Actor
from portfolio.core.config import AppConfig
from portfolio.features.audit.models import AuditRow
from portfolio.features.site import markdown, seed, uploads
from portfolio.features.site.jobs import archive_uploads
from portfolio.features.site.service import (
    ExperienceIn,
    PostIn,
    ProfileIn,
    ProjectIn,
    SiteService,
    SkillGroupIn,
)

REPO = Path(__file__).resolve().parents[3]
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


@pytest.fixture
def site(session: Session) -> SiteService:
    """A SiteService acting as a test admin."""
    return SiteService(session, Actor(user_id=1, name="admin", via="web"))


def test_projects_add_edit_reorder_delete_and_audit(site: SiteService, session: Session) -> None:
    """Projects add edit reorder delete and audit."""
    first = site.create("projects", ProjectIn(slug="one", title="One", kind="ai", featured=True))
    second = site.create("projects", ProjectIn(slug="two", title="Two"))
    assert [p.slug for p in site.items("projects")] == ["one", "two"]
    assert [p.slug for p in site.reorder("projects", [second.id, first.id])] == ["two", "one"]
    changed = site.replace("projects", first.id, ProjectIn(slug="one", title="One, renamed", kind="ai"))
    assert changed is not None and changed.title == "One, renamed"
    with pytest.raises(ValueError, match="slug"):
        site.create("projects", ProjectIn(slug="two", title="Copy"))
    assert site.delete("projects", second.id)
    assert not site.delete("projects", second.id)
    actions = [row.action for row in session.query(AuditRow).filter_by(entity="project").order_by(AuditRow.id)]
    assert actions == ["add", "add", "reorder", "update", "delete"]


def test_fields_are_checked() -> None:
    """Fields are checked."""
    with pytest.raises(ValidationError, match="slug"):
        ProjectIn(slug="Not A Slug", title="x")
    with pytest.raises(ValidationError, match="https"):
        ProjectIn(slug="x", title="x", repo_url="javascript:alert(1)")
    with pytest.raises(ValidationError, match="accent"):
        ProfileIn(accent="blue")
    with pytest.raises(ValidationError, match="YYYY-MM"):
        ExperienceIn(company="c", role="r", start="March 2024")
    assert ProfileIn(roles=[" a ", ""]).roles == ["a"]


def test_public_content_hides_hidden_projects_and_drafts(site: SiteService) -> None:
    """Public content hides hidden projects and drafts."""
    site.create("projects", ProjectIn(slug="shown", title="Shown", featured=True, kind="ai"))
    site.create("projects", ProjectIn(slug="hidden", title="Hidden", visible=False))
    site.create("projects", ProjectIn(slug="other", title="Other"))
    draft = site.create("posts", PostIn(slug="draft", title="Draft"))
    content = site.content()
    assert [p.slug for p in content.projects] == ["shown", "other"]
    assert [p.slug for p in content.kind("ai")] == ["shown"]
    assert [p.slug for p in content.others] == ["other"]
    assert content.posts == [] and not site.has_posts()
    published = site.replace("posts", draft.id, PostIn(slug="draft", title="Draft", published=True))
    assert published is not None and published.published_at
    assert site.has_posts()


def test_placeholders_list_what_is_left(site: SiteService) -> None:
    """Placeholders list what is left."""
    site.save_profile(ProfileIn(name="N", email="n@example.com", location="Remote",
                                links=[{"label": "LinkedIn", "url": "https://linkedin.com/in/n"}]))
    site.create("projects", ProjectIn(slug="p", title="P", result="{{fill: real numbers}}",
                                      images=[{"src": "", "alt": "the board"}]))
    site.create("experience", ExperienceIn(company="C", role="R", start="2024-01",
                                           wins=["Saved {{ fill: hours }} a week"]))
    site.create("posts", PostIn(slug="d", title="D", body="{{fill: draft text}}"))
    found = {(p.where, p.what) for p in site.placeholders()}
    assert found == {("Profile", "a photo"), ("Profile", "your résumé PDF"),
                     ("Project: P", "result: real numbers"), ("Project: P", "a screenshot (the board)"),
                     ("Experience: C", "wins: hours"),
                     ("LinkedIn", "download your LinkedIn data export and import it"),
                     ("Education", "your education (the LinkedIn import fills it)"),
                     ("GitHub", "your GitHub username, for live repositories"),
                     ("Profile", "a headline: one line on what you do and for whom"),
                     ("Profile", "what you're focused on now (optional)"),
                     ("Profile", "interests outside work (optional)"),
                     ("Open to work", "a scheduling link, Calendly or Cal.com (optional)"),
                     ("Social", "live posts from a social profile or blog (optional)")}


def test_hiring_fields_are_checked_and_listed(site: SiteService) -> None:
    """Open-to-work, scheduling, interests and skill levels are validated, and the checklist asks for what's left."""
    with pytest.raises(ValueError, match="work modes"):
        ProfileIn(work_modes=["moon"])
    with pytest.raises(ValueError, match="https://"):
        ProfileIn(scheduling_url="http://cal.example/me")
    with pytest.raises(ValueError, match="#rrggbb"):
        ProfileIn(accent="blue")
    assert ProfileIn(accent="").accent == "" and ProfileIn(work_modes=["onsite", "remote"]).work_modes == [
        "remote", "onsite"]
    with pytest.raises(ValueError, match="skill levels"):
        SkillGroupIn(name="G", skills=["Go"], levels={"Go": "wizard"})
    site.save_profile(ProfileIn(name="Ada Example", pitch="I build tools.", open_to_work=True, focus="Shipping",
                                interests=[{"title": "Climbing"}], scheduling_url="https://cal.example/ada",
                                links=[{"label": "Blog", "url": "https://ada.example", "feed": True}]))
    site.create("skills", SkillGroupIn(name="Languages", skills=["Python"]))
    found = {(p.where, p.what) for p in site.placeholders()}
    assert ("Open to work", "the roles you're open to") in found
    assert ("Open to work", "remote, hybrid or on-site") in found
    assert ("Skills: Languages", "skill levels (optional)") in found
    assert not {what for where, what in found if where == "Social"} - {"your LinkedIn link (optional)"}
    assert ("Profile", "a headline: one line on what you do and for whom") not in found


def test_skill_evidence_comes_from_jobs_and_projects(site: SiteService) -> None:
    """A skill's years and project count come from the content that lists it; nothing is made up."""
    site.create("projects", ProjectIn(slug="a", title="A", tech=["Python", "React"]))
    site.create("projects", ProjectIn(slug="b", title="B", tech=["python"]))
    site.create("experience", ExperienceIn(company="C", role="R", start="2020-01", end="2021-12", tech=["Python"]))
    site.create("experience", ExperienceIn(company="D", role="R", start="2022-01", end="2022-12", tech=["Go"]))
    content = site.content()
    assert content.evidence("Python") == {"projects": 2, "years": 2}
    assert content.evidence("Go") == {"projects": 0, "years": 1}
    assert content.evidence("Rust") == {"projects": 0, "years": 0}
    assert content.years_experience >= 6 and content.current_job is None


def test_markdown_escapes_and_formats() -> None:
    """Markdown escapes and formats."""
    html = markdown.render("# Title\n\nHello **bold** and *it* `<b>` [x](https://e.com) "
                           "[bad](javascript:alert(1)) {{fill: n}}\n\n- one\n- two\n\n1. a\n\n<script>x</script>")
    assert "<h2>Title</h2>" in html
    assert "<strong>bold</strong>" in html and "<em>it</em>" in html
    assert "<code>&lt;b&gt;</code>" in html
    assert '<a href="https://e.com" rel="noopener noreferrer">x</a>' in html
    assert "javascript" not in html and "bad" in html
    assert '<mark class="fill"' in html
    assert "<ul><li>one</li><li>two</li></ul>" in html and "<ol><li>a</li></ol>" in html
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert markdown.plain("**Hi** [there](https://x) {{fill: you}}") == "Hi there you"


def test_uploads_are_sniffed_and_named_safely(tmp_path: Path) -> None:
    """Uploads are sniffed and named safely."""
    name, content_type = uploads.store(tmp_path, "My Résumé (final).PNG", PNG, 1024)
    assert content_type == "image/png" and name.startswith("my-r-sum-final-") and name.endswith(".png")
    assert uploads.path_for(tmp_path, name) == tmp_path / name
    assert uploads.path_for(tmp_path, "../secret.png") is None
    for bad in (b"<svg onload=alert(1)>", b"<html>", b""):
        with pytest.raises(ValueError):
            uploads.store(tmp_path, "x.svg", bad, 1024)
    with pytest.raises(ValueError, match="over"):
        uploads.store(tmp_path, "big.png", PNG + b"\x00" * 2048, 1024)
    assert uploads.sniff(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "image/webp"
    assert uploads.sniff(b"%PDF-1.7") == "application/pdf"


def test_the_repository_seed_loads(cfg: AppConfig, session: Session) -> None:
    """The repository seed loads."""
    folder = seed.seed_folder(REPO / "content")
    counts = seed.load(session, folder, cfg.paths.uploads)
    assert counts["projects"] >= 8 and counts["experience"] >= 1 and counts["skills"] >= 1
    site = SiteService(session)
    content = site.content()
    assert content.profile.name and content.profile.pitch
    assert {p.slug for p in content.kind("case_study")} == {"cycle-count-scheduling", "spot-bid-cleanup"}
    assert {p.slug for p in content.kind("ai")} == {"winston", "ai-kit", "knowledge-core"}
    assert {p.slug for p in content.kind("engineering")} == {"workbench", "hermit", "ui-kit"}
    assert content.posts == []
    stored = [i.src for p in content.projects for i in p.images if i.src]
    assert stored and all((cfg.paths.uploads / name).is_file() for name in stored)
    with pytest.raises(ValueError, match="replace"):
        seed.load(session, folder, cfg.paths.uploads)
    assert seed.load(session, folder, cfg.paths.uploads, replace=True)["projects"] == counts["projects"]
    exported = seed.export(session)
    assert len(exported["projects"]) == counts["projects"] and "id" not in exported["projects"][0]


def test_seed_text_has_no_finance_or_hobby_projects() -> None:
    """Seed text has no finance or hobby projects (the GitHub hidden list names them only to keep them off)."""
    data = json.loads((REPO / "content" / "site" / "seed.json").read_text(encoding="utf-8"))
    data["profile"].pop("github_hidden", None)
    text = json.dumps(data, ensure_ascii=False).lower()
    for word in ("crypto", "trading", "stock", "fantasy", "pokemon", "magic: the gathering"):
        assert word not in text


def test_archive_uploads_keeps_the_newest(tmp_path: Path) -> None:
    """Archive uploads keeps the newest."""
    folder, backups = tmp_path / "uploads", tmp_path / "backups"
    folder.mkdir()
    (folder / "a-1234abcd.png").write_bytes(PNG)
    start = datetime(2026, 1, 1, tzinfo=UTC)
    made = [archive_uploads(folder, backups, keep=2, now=start + timedelta(days=d)) for d in range(3)]
    assert sorted(backups.glob("uploads-*.tar.gz")) == made[1:]
    with tarfile.open(made[-1]) as archive:
        assert archive.getnames() == ["uploads/a-1234abcd.png"]


def test_seed_images_are_allowed_types() -> None:
    """Seed images are allowed types."""
    images = REPO / "content" / "site" / "images"
    assert images.is_dir()
    for path in images.iterdir():
        assert uploads.sniff(path.read_bytes()[:16]) is not None, path.name
