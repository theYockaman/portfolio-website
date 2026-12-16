"""The portfolio's content tables: the profile, projects, experience, skills, posts and uploaded files."""

from __future__ import annotations

from typing import Any

from sqlalchemy import JSON, Boolean, Integer, Text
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
    accent: Mapped[str] = mapped_column(Text, default="#2563eb")
    seo_description: Mapped[str] = mapped_column(Text, default="")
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


class SkillGroupRow(Base):
    """A named group of skills ("Supply chain systems": Oracle OTM, ...)."""

    __tablename__ = "site_skill_groups"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    skills: Mapped[list[Any]] = mapped_column(JSON, default=list)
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
