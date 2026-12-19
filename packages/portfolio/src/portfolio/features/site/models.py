"""The portfolio's content tables: the profile, projects, experience, education, certifications, skills, media,
posts and uploaded files, plus what the LinkedIn import, the GitHub refresh and the social feeds remember."""

from __future__ import annotations

from typing import Any

from sqlalchemy import JSON, Boolean, Integer, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from portfolio.core.db import Base, utc_now


class ProfileRow(Base):
    """The one profile: who the site is about. Always id 1."""

    __tablename__ = "site_profile"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text, default="")
    pitch: Mapped[str] = mapped_column(Text, default="")              # the line under the name
    roles: Mapped[list[Any]] = mapped_column(JSON, default=list)     # "Software engineering", ...
    location: Mapped[str] = mapped_column(Text, default="")
    email: Mapped[str] = mapped_column(Text, default="")
    availability: Mapped[str] = mapped_column(Text, default="")      # "Open to full-time roles"
    about: Mapped[str] = mapped_column(Text, default="")             # Markdown
    links: Mapped[list[Any]] = mapped_column(JSON, default=list)     # [{"label", "url"}]
    photo: Mapped[str | None] = mapped_column(Text, nullable=True)   # an upload's name
    resume: Mapped[str | None] = mapped_column(Text, nullable=True)  # an upload's name (a PDF)
    accent: Mapped[str] = mapped_column(Text, default="")              # empty: ui-kit's accent
    seo_description: Mapped[str] = mapped_column(Text, default="")
    github_username: Mapped[str] = mapped_column(Text, default="")   # shows live public repos when set
    github_hidden: Mapped[list[Any]] = mapped_column(JSON, default=list)  # repo names never shown
    open_to_work: Mapped[bool] = mapped_column(Boolean, default=False)   # shows the "Open to" badge
    open_roles: Mapped[list[Any]] = mapped_column(JSON, default=list)    # "Backend engineer", ...
    work_modes: Mapped[list[Any]] = mapped_column(JSON, default=list)    # "remote", "hybrid", "onsite"
    scheduling_url: Mapped[str] = mapped_column(Text, default="")        # a Calendly or Cal.com page
    focus: Mapped[str] = mapped_column(Text, default="")                 # Markdown: what you're working on now
    interests: Mapped[list[Any]] = mapped_column(JSON, default=list)     # [{"title", "note"}], outside work
    updated_at: Mapped[str] = mapped_column(Text, default=utc_now)


class ProjectRow(Base):
    """A project or case study. ``kind`` groups it on the home page."""

    __tablename__ = "site_projects"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(Text, unique=True)
    title: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text, default="other")         # case_study | ai | engineering | other
    featured: Mapped[bool] = mapped_column(Boolean, default=False)
    visible: Mapped[bool] = mapped_column(Boolean, default=True)
    sort: Mapped[int] = mapped_column(Integer, default=0)
    summary: Mapped[str] = mapped_column(Text, default="")
    problem: Mapped[str] = mapped_column(Text, default="")           # Markdown
    built: Mapped[str] = mapped_column(Text, default="")             # Markdown
    result: Mapped[str] = mapped_column(Text, default="")            # Markdown
    tech: Mapped[list[Any]] = mapped_column(JSON, default=list)      # ["Python", "FastAPI"]
    repo_url: Mapped[str] = mapped_column(Text, default="")
    repo_public: Mapped[bool] = mapped_column(Boolean, default=False)
    live_url: Mapped[str] = mapped_column(Text, default="")
    images: Mapped[list[Any]] = mapped_column(JSON, default=list)    # [{"src": upload name or "", "alt"}]
    updated_at: Mapped[str] = mapped_column(Text, default=utc_now)


class ExperienceRow(Base):
    """One job on the timeline."""

    __tablename__ = "site_experience"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(Text)
    location: Mapped[str] = mapped_column(Text, default="")
    start: Mapped[str] = mapped_column(Text, default="")             # "2023-06"
    end: Mapped[str] = mapped_column(Text, default="")               # "" means present
    summary: Mapped[str] = mapped_column(Text, default="")
    wins: Mapped[list[Any]] = mapped_column(JSON, default=list)      # one measurable win per string
    tech: Mapped[list[Any]] = mapped_column(JSON, default=list)
    sort: Mapped[int] = mapped_column(Integer, default=0)


class EducationRow(Base):
    """A school, as LinkedIn lists it."""

    __tablename__ = "site_education"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    school: Mapped[str] = mapped_column(Text)
    degree: Mapped[str] = mapped_column(Text, default="")            # "B.S. Engineering"
    start: Mapped[str] = mapped_column(Text, default="")             # "2016" or "2016-08"
    end: Mapped[str] = mapped_column(Text, default="")
    notes: Mapped[str] = mapped_column(Text, default="")             # Markdown: activities, honors
    sort: Mapped[int] = mapped_column(Integer, default=0)


class CertificationRow(Base):
    """A license or certification."""

    __tablename__ = "site_certifications"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    authority: Mapped[str] = mapped_column(Text, default="")         # who issued it
    url: Mapped[str] = mapped_column(Text, default="")               # where to verify it
    issued: Mapped[str] = mapped_column(Text, default="")            # "2024-03"
    expires: Mapped[str] = mapped_column(Text, default="")
    sort: Mapped[int] = mapped_column(Integer, default=0)


class MediaRow(Base):
    """A video or post picked to show on the site: YouTube and Vimeo embed, anything else is a link card."""

    __tablename__ = "site_media"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    url: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text, default="")
    note: Mapped[str] = mapped_column(Text, default="")              # a line about it
    visible: Mapped[bool] = mapped_column(Boolean, default=True)
    sort: Mapped[int] = mapped_column(Integer, default=0)


class ImportRow(Base):
    """What one item looked like when an import last wrote it, so a re-import can tell your edits from its own."""

    __tablename__ = "site_imports"
    __table_args__ = (UniqueConstraint("source", "key"), {"sqlite_autoincrement": True})

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(Text)                        # "linkedin"
    key: Mapped[str] = mapped_column(Text)                           # "positions:acme|engineer|2020-01"
    collection: Mapped[str] = mapped_column(Text)                    # "experience", or "profile"
    item_id: Mapped[int] = mapped_column(Integer)
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)  # the imported fields' values
    imported_at: Mapped[str] = mapped_column(Text, default=utc_now)


class GitHubCacheRow(Base):
    """The last public GitHub data fetched for the profile's username. Always id 1."""

    __tablename__ = "site_github_cache"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(Text, default="")
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    fetched_at: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str] = mapped_column(Text, default="")


class FeedCacheRow(Base):
    """The last good posts from one public feed (a Bluesky profile, a blog's RSS), and the last error."""

    __tablename__ = "site_feed_cache"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(Text, unique=True)            # the feed's address: what was fetched
    platform: Mapped[str] = mapped_column(Text, default="")           # "bluesky", "devto", ...
    items: Mapped[list[Any]] = mapped_column(JSON, default=list)      # [{"title", "url", "published", "summary"}]
    fetched_at: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str] = mapped_column(Text, default="")


class SkillGroupRow(Base):
    """A named group of skills ("Supply chain systems": Oracle OTM, ...)."""

    __tablename__ = "site_skill_groups"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    skills: Mapped[list[Any]] = mapped_column(JSON, default=list)
    levels: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)  # skill -> "expert" | "advanced" | ...
    sort: Mapped[int] = mapped_column(Integer, default=0)


class PostRow(Base):
    """A blog post. The blog stays hidden until one is published."""

    __tablename__ = "site_posts"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(Text, unique=True)
    title: Mapped[str] = mapped_column(Text)
    summary: Mapped[str] = mapped_column(Text, default="")
    body: Mapped[str] = mapped_column(Text, default="")              # Markdown
    published: Mapped[bool] = mapped_column(Boolean, default=False)
    published_at: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[str] = mapped_column(Text, default=utc_now)


class UploadRow(Base):
    """A file in ``var/uploads``, served at ``/uploads/<name>``."""

    __tablename__ = "site_uploads"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text, unique=True)             # the stored file name
    original: Mapped[str] = mapped_column(Text, default="")
    content_type: Mapped[str] = mapped_column(Text)
    size: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[str] = mapped_column(Text, default=utc_now)
