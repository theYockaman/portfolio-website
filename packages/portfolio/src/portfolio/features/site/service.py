"""The portfolio's content: read it for the public pages, edit it from the admin. Every change is audited.

Text anywhere may hold a placeholder, ``{{fill: what to write here}}``. Public pages show it highlighted, and
``placeholders()`` lists every one (with missing screenshots, the photo and the résumé) for the admin's checklist.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import date
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from portfolio.core.actor import Actor
from portfolio.core.db import Base, utc_now
from portfolio.features.audit.service import record
from portfolio.features.site.models import (
    CertificationRow,
    EducationRow,
    ExperienceRow,
    ImportRow,
    MediaRow,
    PostRow,
    ProfileRow,
    ProjectRow,
    SkillGroupRow,
    UploadRow,
)

SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
DATE = re.compile(r"^(\d{4}(-(0[1-9]|1[0-2]))?)?$")      # "", "2016" or "2016-08"
GITHUB_USER = re.compile(r"^([A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38})?$")
FILL = re.compile(r"\{\{\s*fill:\s*(.*?)\s*\}\}", re.S)
SAFE_URL = re.compile(r"^(https?://|mailto:|/)", re.I)
KINDS = ("case_study", "ai", "engineering", "other")
WORK_MODES = ("remote", "hybrid", "onsite")
LEVELS = ("expert", "advanced", "working", "learning")
LEVEL_TITLES = {"expert": "Expert", "advanced": "Advanced", "working": "Working knowledge", "learning": "Learning"}
Kind = Literal["case_study", "ai", "engineering", "other"]


def safe_url(value: str) -> str:
    """``value`` stripped, if empty or an http(s), mailto or site-relative link; ValueError otherwise."""
    value = value.strip()
    if value and not SAFE_URL.match(value):
        raise ValueError(f"{value!r} must start with https://, http://, mailto: or /")
    return value


def check_date(value: str) -> str:
    """``YYYY``, ``YYYY-MM`` or empty; ValueError otherwise."""
    value = value.strip()
    if not DATE.match(value):
        raise ValueError("dates are YYYY-MM or YYYY, like 2024-03 (leave the end empty for 'present')")
    return value


def clean_list(values: Iterable[str]) -> list[str]:
    """Stripped, non-empty strings."""
    return [value.strip() for value in values if value and value.strip()]


class Link(BaseModel):
    """A labelled link (GitHub, LinkedIn, ...). With ``feed``, the site shows its latest public posts when the
    platform has a public feed (``feed_url`` names one by hand, e.g. a blog's RSS on its own domain)."""

    label: str
    url: str
    feed: bool = False
    feed_url: str = ""

    @field_validator("url")
    @classmethod
    def check_url(cls, value: str) -> str:
        """Only safe link schemes."""
        return safe_url(value)

    @field_validator("feed_url")
    @classmethod
    def check_feed_url(cls, value: str) -> str:
        """Empty, or an https address."""
        value = value.strip()
        if value and not value.lower().startswith("https://"):
            raise ValueError("a feed address must start with https://")
        return value


class Interest(BaseModel):
    """Something you're into outside work."""

    title: str
    note: str = ""

    @field_validator("title")
    @classmethod
    def check_title(cls, value: str) -> str:
        """Not empty."""
        if not value.strip():
            raise ValueError("an interest needs a title")
        return value.strip()


class Image(BaseModel):
    """A screenshot: an upload's name, or empty for a placeholder still to fill."""

    src: str = ""
    alt: str = ""


class ProfileIn(BaseModel):
    """The profile as the admin edits it."""

    name: str = ""
    pitch: str = ""
    roles: list[str] = []
    location: str = ""
    email: str = ""
    availability: str = ""
    about: str = ""
    links: list[Link] = []
    photo: str | None = None
    resume: str | None = None
    accent: str = ""                 # empty: ui-kit's accent
    seo_description: str = ""
    github_username: str = ""
    github_hidden: list[str] = []
    open_to_work: bool = False
    open_roles: list[str] = []
    work_modes: list[str] = []
    scheduling_url: str = ""
    focus: str = ""
    interests: list[Interest] = []

    @field_validator("open_roles")
    @classmethod
    def check_open_roles(cls, value: list[str]) -> list[str]:
        """No blank roles."""
        return clean_list(value)

    @field_validator("work_modes")
    @classmethod
    def check_modes(cls, value: list[str]) -> list[str]:
        """Known modes only, in a fixed order."""
        unknown = set(value) - set(WORK_MODES)
        if unknown:
            raise ValueError(f"work modes are {', '.join(WORK_MODES)}")
        return [mode for mode in WORK_MODES if mode in value]

    @field_validator("scheduling_url")
    @classmethod
    def check_scheduling(cls, value: str) -> str:
        """Empty, or an https address (a Calendly or Cal.com page)."""
        value = value.strip()
        if value and not value.lower().startswith("https://"):
            raise ValueError("the scheduling link must start with https://")
        return value

    @field_validator("github_username")
    @classmethod
    def check_github(cls, value: str) -> str:
        """A GitHub username (letters, digits, single hyphens), or empty."""
        value = value.strip().removeprefix("@")
        if not GITHUB_USER.match(value):
            raise ValueError("that isn't a GitHub username")
        return value

    @field_validator("github_hidden")
    @classmethod
    def check_hidden(cls, value: list[str]) -> list[str]:
        """No blank entries, no repeats."""
        return list(dict.fromkeys(clean_list(value)))

    @field_validator("accent")
    @classmethod
    def check_accent(cls, value: str) -> str:
        """A ``#rrggbb`` color, or empty for ui-kit's accent."""
        value = value.strip()
        if value and not HEX.match(value):
            raise ValueError("accent must be a #rrggbb color, or empty")
        return value.lower()

    @field_validator("roles")
    @classmethod
    def check_roles(cls, value: list[str]) -> list[str]:
        """No blank roles."""
        return clean_list(value)


class Profile(ProfileIn):
    """The stored profile."""

    updated_at: str


class ProjectIn(BaseModel):
    """A project as the admin edits it."""

    slug: str
    title: str
    kind: Kind = "other"
    featured: bool = False
    visible: bool = True
    sort: int = 0
    summary: str = ""
    problem: str = ""
    built: str = ""
    result: str = ""
    tech: list[str] = []
    repo_url: str = ""
    repo_public: bool = False
    live_url: str = ""
    images: list[Image] = []

    @field_validator("slug")
    @classmethod
    def check_slug(cls, value: str) -> str:
        """Lowercase letters, digits and hyphens."""
        if not SLUG.match(value):
            raise ValueError("slug must be lowercase letters, digits and hyphens, like 'cycle-counts'")
        return value

    @field_validator("title")
    @classmethod
    def check_title(cls, value: str) -> str:
        """Not empty."""
        if not value.strip():
            raise ValueError("title must not be empty")
        return value.strip()

    @field_validator("repo_url", "live_url")
    @classmethod
    def check_urls(cls, value: str) -> str:
        """Only safe link schemes."""
        return safe_url(value)

    @field_validator("tech")
    @classmethod
    def check_tech(cls, value: list[str]) -> list[str]:
        """No blank entries."""
        return clean_list(value)


class Project(ProjectIn):
    """A stored project."""

    id: int
    updated_at: str


class ExperienceIn(BaseModel):
    """A job as the admin edits it."""

    company: str
    role: str
    location: str = ""
    start: str = ""
    end: str = ""
    summary: str = ""
    wins: list[str] = []
    tech: list[str] = []
    sort: int = 0

    @field_validator("start", "end")
    @classmethod
    def check_dates(cls, value: str) -> str:
        """``YYYY-MM``, ``YYYY`` or empty."""
        return check_date(value)

    @field_validator("wins", "tech")
    @classmethod
    def check_lists(cls, value: list[str]) -> list[str]:
        """No blank entries."""
        return clean_list(value)


class Experience(ExperienceIn):
    """A stored job."""

    id: int


class EducationIn(BaseModel):
    """A school as the admin edits it."""

    school: str
    degree: str = ""
    start: str = ""
    end: str = ""
    notes: str = ""
    sort: int = 0

    @field_validator("school")
    @classmethod
    def check_school(cls, value: str) -> str:
        """Not empty."""
        if not value.strip():
            raise ValueError("school must not be empty")
        return value.strip()

    @field_validator("start", "end")
    @classmethod
    def check_dates(cls, value: str) -> str:
        """``YYYY-MM``, ``YYYY`` or empty."""
        return check_date(value)


class Education(EducationIn):
    """A stored school."""

    id: int


class CertificationIn(BaseModel):
    """A certification as the admin edits it."""

    name: str
    authority: str = ""
    url: str = ""
    issued: str = ""
    expires: str = ""
    sort: int = 0

    @field_validator("name")
    @classmethod
    def check_name(cls, value: str) -> str:
        """Not empty."""
        if not value.strip():
            raise ValueError("name must not be empty")
        return value.strip()

    @field_validator("url")
    @classmethod
    def check_url(cls, value: str) -> str:
        """Only safe link schemes."""
        return safe_url(value)

    @field_validator("issued", "expires")
    @classmethod
    def check_dates(cls, value: str) -> str:
        """``YYYY-MM``, ``YYYY`` or empty."""
        return check_date(value)


class Certification(CertificationIn):
    """A stored certification."""

    id: int


class MediaIn(BaseModel):
    """A video or post to show, as the admin edits it."""

    url: str
    title: str = ""
    note: str = ""
    visible: bool = True
    sort: int = 0

    @field_validator("url")
    @classmethod
    def check_url(cls, value: str) -> str:
        """An http(s) link."""
        value = value.strip()
        if not value.lower().startswith(("https://", "http://")):
            raise ValueError("the link must start with https://")
        return value


class Media(MediaIn):
    """A stored media item."""

    id: int


class SkillGroupIn(BaseModel):
    """A skill group as the admin edits it."""

    name: str
    skills: list[str] = []
    levels: dict[str, str] = {}    # skill -> one of LEVELS; skills without one show no level
    sort: int = 0

    @field_validator("skills")
    @classmethod
    def check_skills(cls, value: list[str]) -> list[str]:
        """No blank entries."""
        return clean_list(value)

    @field_validator("levels")
    @classmethod
    def check_levels(cls, value: dict[str, str]) -> dict[str, str]:
        """Known levels only; an empty level means none."""
        bad = {level for level in value.values() if level and level not in LEVELS}
        if bad:
            raise ValueError(f"skill levels are {', '.join(LEVELS)}")
        return {skill.strip(): level for skill, level in value.items() if skill.strip() and level}


class SkillGroup(SkillGroupIn):
    """A stored skill group."""

    id: int


class PostIn(BaseModel):
    """A post as the admin edits it."""

    slug: str
    title: str
    summary: str = ""
    body: str = ""
    published: bool = False

    @field_validator("slug")
    @classmethod
    def check_slug(cls, value: str) -> str:
        """Lowercase letters, digits and hyphens."""
        if not SLUG.match(value):
            raise ValueError("slug must be lowercase letters, digits and hyphens")
        return value


class Post(PostIn):
    """A stored post."""

    id: int
    published_at: str | None
    updated_at: str


class Upload(BaseModel):
    """An uploaded file."""

    id: int
    name: str
    original: str
    content_type: str
    size: int
    created_at: str
    url: str = ""


class Placeholder(BaseModel):
    """Something still to fill in before going live."""

    where: str            # "Project: Workbench", "Profile"
    what: str             # "a screenshot", "real number for ..."
    link: str = ""        # the admin page to fix it on


InT = TypeVar("InT", bound=BaseModel)
OutT = TypeVar("OutT", bound=BaseModel)


class Collection(Generic[InT, OutT]):
    """How one editable list maps to its table: the row class, its models, and its audit name."""

    def __init__(self, row: type[Base], model_in: type[InT], model: type[OutT], entity: str,
                 label: str, order: tuple[Any, ...]):
        """Describe one collection."""
        self.row = row
        self.model_in = model_in
        self.model = model
        self.entity = entity
        self.label = label
        self.order = order


PROJECTS = Collection(ProjectRow, ProjectIn, Project, "project", "title",
                      (ProjectRow.sort, ProjectRow.id))
EXPERIENCE = Collection(ExperienceRow, ExperienceIn, Experience, "experience", "company",
                        (ExperienceRow.sort, ExperienceRow.id))
EDUCATION = Collection(EducationRow, EducationIn, Education, "education", "school",
                       (EducationRow.sort, EducationRow.id))
CERTIFICATIONS = Collection(CertificationRow, CertificationIn, Certification, "certification", "name",
                            (CertificationRow.sort, CertificationRow.id))
MEDIA = Collection(MediaRow, MediaIn, Media, "media", "title", (MediaRow.sort, MediaRow.id))
SKILLS = Collection(SkillGroupRow, SkillGroupIn, SkillGroup, "skill_group", "name",
                    (SkillGroupRow.sort, SkillGroupRow.id))
POSTS = Collection(PostRow, PostIn, Post, "post", "title",
                   (PostRow.published_at.desc(), PostRow.id.desc()))
COLLECTIONS: dict[str, Collection[Any, Any]] = {
    "projects": PROJECTS, "experience": EXPERIENCE, "education": EDUCATION, "certifications": CERTIFICATIONS,
    "skills": SKILLS, "media": MEDIA, "posts": POSTS}


class SiteContent(BaseModel):
    """Everything the public pages show."""

    profile: Profile
    projects: list[Project]
    experience: list[Experience]
    education: list[Education] = []
    certifications: list[Certification] = []
    skills: list[SkillGroup]
    media: list[Media] = []
    posts: list[Post]
    github: dict[str, Any] = {}     # see github.public_view: empty when there's nothing to show
    feeds: list[dict[str, Any]] = []   # see feeds.public_view: one entry per profile with cached posts

    def kind(self, kind: str, *, featured: bool = True) -> list[Project]:
        """Visible projects of one kind, featured or not."""
        return [p for p in self.projects if p.kind == kind and p.featured == featured]

    @property
    def others(self) -> list[Project]:
        """The "All projects" list: every visible project that isn't featured."""
        return [p for p in self.projects if not p.featured]

    @property
    def featured(self) -> list[Project]:
        """Featured projects, in display order."""
        return [p for p in self.projects if p.featured]

    @property
    def current_job(self) -> Experience | None:
        """The first job on the timeline with no end date."""
        return next((job for job in self.experience if is_present(job.end)), None)

    @property
    def years_experience(self) -> int:
        """Whole years since the earliest job on the timeline started (0 without dates)."""
        starts = [job.start for job in self.experience if job.start]
        if not starts:
            return 0
        return max(0, months_between(min(starts), "") // 12)

    def evidence(self, skill: str) -> dict[str, int]:
        """How the content backs a skill up: projects that list it, and years in jobs that list it."""
        key = skill.casefold()
        projects = sum(1 for p in self.projects if key in {t.casefold() for t in p.tech})
        months = sum(months_between(job.start, job.end) for job in self.experience
                     if job.start and key in {t.casefold() for t in job.tech})
        return {"projects": projects, "years": months // 12}


class SiteService:
    """Read and change the portfolio's content as ``actor``."""

    def __init__(self, session: Session, actor: Actor | None = None):
        """Use the caller's session; changes are audited as ``actor`` (the system by default)."""
        self.session = session
        self.actor = actor or Actor.system("app")

    # The profile

    def profile_row(self) -> ProfileRow:
        """The profile row, made empty on first use."""
        row = self.session.get(ProfileRow, 1)
        if row is None:
            row = ProfileRow(id=1, roles=[], links=[])
            self.session.add(row)
            self.session.flush()
        return row

    def profile(self) -> Profile:
        """The profile."""
        return Profile.model_validate(self.profile_row(), from_attributes=True)

    def save_profile(self, change: ProfileIn) -> Profile:
        """Replace the profile."""
        row = self.profile_row()
        before = Profile.model_validate(row, from_attributes=True).model_dump(mode="json")
        values = change.model_dump(mode="json")
        for key, value in values.items():
            setattr(row, key, value)
        row.updated_at = utc_now()
        changed = {k: [before.get(k), v] for k, v in values.items() if before.get(k) != v
                   and not isinstance(v, (list, dict))}
        record(self.session, self.actor, "profile", 1, "update", change.name, changed)
        self.session.commit()
        return self.profile()

    # Lists: projects, experience, skills, posts

    def items(self, name: str) -> list[Any]:
        """Every item in one collection, in display order."""
        kind = COLLECTIONS[name]
        rows = self.session.scalars(select(kind.row).order_by(*kind.order))
        return [kind.model.model_validate(row, from_attributes=True) for row in rows]

    def item(self, name: str, item_id: int) -> Any | None:
        """One item, or None."""
        kind = COLLECTIONS[name]
        row = self.session.get(kind.row, item_id)
        return kind.model.model_validate(row, from_attributes=True) if row else None

    def by_slug(self, name: str, slug: str) -> Any | None:
        """A project or post by its slug, or None."""
        kind = COLLECTIONS[name]
        row = self.session.scalar(select(kind.row).where(kind.row.slug == slug))  # type: ignore[attr-defined]
        return kind.model.model_validate(row, from_attributes=True) if row else None

    def _check_slug(self, name: str, slug: str | None, item_id: int | None) -> None:
        """ValueError when another item already has ``slug``."""
        if slug is None:
            return
        row_type = COLLECTIONS[name].row
        other = self.session.scalar(select(row_type.id).where(row_type.slug == slug))  # type: ignore[attr-defined]
        if other is not None and other != item_id:
            raise ValueError(f"another item already uses the slug {slug!r}")

    def _apply(self, name: str, row: Any, data: BaseModel) -> None:
        """Copy ``data`` onto ``row``, stamping publish and update times."""
        values = data.model_dump(mode="json")
        if name == "posts" and values.get("published") and not row.published_at:
            row.published_at = utc_now()
        if name == "posts" and not values.get("published"):
            row.published_at = None
        for key, value in values.items():
            setattr(row, key, value)
        if hasattr(row, "updated_at"):
            row.updated_at = utc_now()

    def create(self, name: str, data: BaseModel) -> Any:
        """Add an item to a collection."""
        kind = COLLECTIONS[name]
        self._check_slug(name, getattr(data, "slug", None), None)
        row = kind.row()
        self._apply(name, row, data)
        self.session.add(row)
        self.session.flush()
        record(self.session, self.actor, kind.entity, row.id, "add", getattr(row, kind.label, ""))
        self.session.commit()
        return kind.model.model_validate(row, from_attributes=True)

    def replace(self, name: str, item_id: int, data: BaseModel) -> Any | None:
        """Replace an item; None when it doesn't exist."""
        kind = COLLECTIONS[name]
        row = self.session.get(kind.row, item_id)
        if row is None:
            return None
        self._check_slug(name, getattr(data, "slug", None), item_id)
        self._apply(name, row, data)
        record(self.session, self.actor, kind.entity, item_id, "update", getattr(row, kind.label, ""))
        self.session.commit()
        return kind.model.model_validate(row, from_attributes=True)

    def delete(self, name: str, item_id: int) -> bool:
        """Delete an item; False when it doesn't exist."""
        kind = COLLECTIONS[name]
        row = self.session.get(kind.row, item_id)
        if row is None:
            return False
        record(self.session, self.actor, kind.entity, item_id, "delete", getattr(row, kind.label, ""))
        self.session.delete(row)
        self.session.commit()
        return True

    def reorder(self, name: str, ids: list[int]) -> list[Any]:
        """Set ``sort`` to each id's position in ``ids`` (posts are ordered by date instead)."""
        kind = COLLECTIONS[name]
        if not hasattr(kind.row, "sort"):
            raise ValueError(f"{name} can't be reordered")
        for position, item_id in enumerate(ids):
            row = self.session.get(kind.row, item_id)
            if row is not None:
                row.sort = position  # type: ignore[attr-defined]
        record(self.session, self.actor, kind.entity, "*", "reorder", name)
        self.session.commit()
        return self.items(name)

    def count(self, name: str) -> int:
        """How many items a collection holds."""
        return self.session.scalar(select(func.count()).select_from(COLLECTIONS[name].row)) or 0

    # The public view

    def content(self, *, include_hidden: bool = False) -> SiteContent:
        """Everything the public pages show: visible projects and published posts only."""
        projects = [p for p in self.items("projects") if include_hidden or p.visible]
        posts = [p for p in self.items("posts") if include_hidden or p.published]
        media = [m for m in self.items("media") if include_hidden or m.visible]
        return SiteContent(profile=self.profile(), projects=projects, experience=self.items("experience"),
                           education=self.items("education"), certifications=self.items("certifications"),
                           skills=self.items("skills"), media=media, posts=posts)

    def has_posts(self) -> bool:
        """Whether any post is published (the blog stays hidden until then)."""
        return bool(self.session.scalar(select(func.count()).select_from(PostRow)
                                        .where(PostRow.published.is_(True))))

    # The checklist

    def placeholders(self) -> list[Placeholder]:
        """Everything still marked ``{{fill: ...}}``, every missing screenshot, and a missing photo or résumé."""
        found: list[Placeholder] = []
        profile = self.profile()
        if not profile.photo:
            found.append(Placeholder(where="Profile", what="a photo", link="#/profile"))
        if not profile.resume:
            found.append(Placeholder(where="Profile", what="your résumé PDF", link="#/profile"))
        if not profile.email:
            found.append(Placeholder(where="Profile", what="your contact email", link="#/profile"))
        if not profile.location:
            found.append(Placeholder(where="Profile", what="your location (optional)", link="#/profile"))
        if not any("linkedin" in link.url.lower() for link in profile.links):
            found.append(Placeholder(where="Social", what="your LinkedIn link (optional)", link="#/social"))
        if not self.session.scalar(select(func.count()).select_from(ImportRow).where(ImportRow.source == "linkedin")):
            found.append(Placeholder(where="LinkedIn", what="download your LinkedIn data export and import it",
                                     link="#/import"))
        if not self.count("education"):
            found.append(Placeholder(where="Education", what="your education (the LinkedIn import fills it)",
                                     link="#/education"))
        if not markdown_text(profile.pitch):
            found.append(Placeholder(where="Profile", what="a headline: one line on what you do and for whom",
                                     link="#/profile"))
        if profile.open_to_work and not profile.open_roles:
            found.append(Placeholder(where="Open to work", what="the roles you're open to", link="#/profile"))
        if profile.open_to_work and not profile.work_modes:
            found.append(Placeholder(where="Open to work", what="remote, hybrid or on-site", link="#/profile"))
        if not profile.scheduling_url:
            found.append(Placeholder(where="Open to work", what="a scheduling link, Calendly or Cal.com (optional)",
                                     link="#/profile"))
        if not profile.focus:
            found.append(Placeholder(where="Profile", what="what you're focused on now (optional)", link="#/profile"))
        if not profile.interests:
            found.append(Placeholder(where="Profile", what="interests outside work (optional)", link="#/profile"))
        if not any(link.feed for link in profile.links):
            found.append(Placeholder(where="Social", what="live posts from a social profile or blog (optional)",
                                     link="#/social"))
        found += fills("Profile", "#/profile", profile.model_dump(mode="json"))
        for group in self.items("skills"):
            if group.skills and not group.levels:
                found.append(Placeholder(where=f"Skills: {group.name}", what="skill levels (optional)",
                                         link=f"#/skills/{group.id}"))
        if not profile.github_username:
            found.append(Placeholder(where="GitHub", what="your GitHub username, for live repositories",
                                     link="#/github"))
        for project in self.items("projects"):
            where, link = f"Project: {project.title}", f"#/projects/{project.id}"
            found += fills(where, link, project.model_dump(mode="json"))
            found += [Placeholder(where=where, what=f"a screenshot ({image.alt or 'untitled'})", link=link)
                      for image in project.images if not image.src]
        for job in self.items("experience"):
            where, link = f"Experience: {job.company}", f"#/experience/{job.id}"
            if not job.start:
                found.append(Placeholder(where=where, what="start and end dates", link=link))
            found += fills(where, link, job.model_dump(mode="json"))
        for post in (post for post in self.items("posts") if post.published):
            found += fills(f"Post: {post.title}", f"#/posts/{post.id}", post.model_dump(mode="json"))
        return found

    # Uploads

    def uploads(self) -> list[Upload]:
        """Every upload, newest first."""
        rows = self.session.scalars(select(UploadRow).order_by(UploadRow.id.desc()))
        return [to_upload(row) for row in rows]

    def add_upload(self, name: str, original: str, content_type: str, size: int) -> Upload:
        """Record a stored file."""
        row = UploadRow(name=name, original=original, content_type=content_type, size=size)
        self.session.add(row)
        self.session.flush()
        record(self.session, self.actor, "upload", row.id, "add", original or name)
        self.session.commit()
        return to_upload(row)

    def upload(self, name: str) -> Upload | None:
        """An upload by its stored name."""
        row = self.session.scalar(select(UploadRow).where(UploadRow.name == name))
        return to_upload(row) if row else None

    def remove_upload(self, upload_id: int) -> Upload | None:
        """Forget an upload (the caller deletes the file); None when it doesn't exist."""
        row = self.session.get(UploadRow, upload_id)
        if row is None:
            return None
        found = to_upload(row)
        record(self.session, self.actor, "upload", upload_id, "delete", row.original or row.name)
        self.session.delete(row)
        self.session.commit()
        return found


def to_upload(row: UploadRow) -> Upload:
    """The API's view of an upload."""
    found = Upload.model_validate(row, from_attributes=True)
    found.url = f"/uploads/{row.name}"
    return found


def fills(where: str, link: str, data: Any, field: str = "") -> list[Placeholder]:
    """Every ``{{fill: ...}}`` in ``data`` (nested lists and dicts included)."""
    if isinstance(data, str):
        return [Placeholder(where=where, what=(f"{field}: " if field else "") + match.strip(), link=link)
                for match in FILL.findall(data)]
    if isinstance(data, dict):
        return [p for key, value in data.items() for p in fills(where, link, value, key)]
    if isinstance(data, list):
        return [p for value in data for p in fills(where, link, value, field)]
    return []


DEFAULT_KINDS: dict[str, str] = {
    "case_study": "Work case studies",
    "ai": "AI and automation",
    "engineering": "Engineering",
    "other": "Other projects",
}


def kind_title(kind: str) -> str:
    """The heading for a project kind."""
    return DEFAULT_KINDS.get(kind, kind)


def is_present(end: str) -> bool:
    """Whether an experience entry is current."""
    return not end


def months_between(start: str, end: str) -> int:
    """Whole months from ``start`` to ``end`` (``YYYY`` or ``YYYY-MM``; an empty end is this month)."""
    def parse(value: str) -> int:
        """A date as a count of months."""
        year, _, number = value.partition("-")
        return int(year) * 12 + (int(number) - 1 if number else 0)
    if not start:
        return 0
    today = date.today()
    finish = parse(end) if end else today.year * 12 + today.month - 1
    return max(0, finish - parse(start) + 1)


def markdown_text(value: str) -> str:
    """``value`` without placeholders, stripped: empty when only placeholders are left."""
    return FILL.sub("", value or "").strip()

