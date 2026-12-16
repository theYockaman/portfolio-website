"""Import a LinkedIn data export ("Get a copy of your data"): profile, positions, education, skills, certifications.

LinkedIn's API doesn't give out personal profiles and scraping breaks its terms, so this reads the zip LinkedIn
emails you instead (``docs/linkedin-import.md``). Only what a portfolio shows is read: the name, headline,
summary and area from ``Profile.csv``; never the address, birth date, phone or email in it, and no other file.

Re-importing is safe. Every imported item remembers what LinkedIn said last (``site_imports``). Field by field:

- LinkedIn and the site agree: nothing to do.
- The site still shows what LinkedIn said last time (you haven't touched it): it takes LinkedIn's new value.
- You changed it since: it's kept, and reported as a conflict. ``overwrite_edited`` takes LinkedIn's anyway.

An item you deleted after importing it stays deleted. A job, school or certification you typed in by hand is
matched by company and title (school; certification name) instead of being added twice.
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from portfolio.core.actor import Actor
from portfolio.core.db import utc_now
from portfolio.features.site.models import ImportRow
from portfolio.features.site.service import COLLECTIONS, ProfileIn, SiteService

SOURCE = "linkedin"
FILES = ("Profile.csv", "Positions.csv", "Education.csv", "Skills.csv", "Certifications.csv")
MAX_FILE_BYTES = 5 * 1024 * 1024        # per CSV, uncompressed: a real export's are a few KB
SKILLS_GROUP = "More skills"
BULLET = re.compile(r"^\s*[•\-*–▪●◦]\s+")
DATE_FORMATS = ("%b %Y", "%B %Y", "%m/%Y", "%Y-%m", "%Y")
LONG_DATE_FORMATS = ("%b %d, %Y", "%B %d, %Y", "%m/%d/%Y", "%Y-%m-%d", "%d %b %Y")


class ImportProblem(ValueError):
    """The upload isn't a LinkedIn data export this can read."""


# Reading the export -----------------------------------------------------------------------------------------------


def read_zip(data: bytes) -> dict[str, list[dict[str, str]]]:
    """The rows of each CSV this import uses, by file name; ImportProblem when it isn't an export."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ImportProblem("that isn't a zip file: upload the .zip LinkedIn emailed you, unopened") from exc
    found: dict[str, list[dict[str, str]]] = {}
    with archive:
        for info in archive.infolist():
            name = info.filename.replace("\\", "/").rsplit("/", 1)[-1]
            wanted = next((f for f in FILES if f.lower() == name.lower()), None)
            if wanted is None or info.is_dir():
                continue
            if info.file_size > MAX_FILE_BYTES:
                raise ImportProblem(f"{name} is larger than a LinkedIn export's ever is")
            with archive.open(info) as handle:
                text = handle.read(MAX_FILE_BYTES + 1).decode("utf-8-sig", errors="replace")
            found[wanted] = rows(text)
    if not found:
        raise ImportProblem("no Profile, Positions, Education, Skills or Certifications file in that zip: "
                            "see docs/linkedin-import.md for which export to ask for")
    return found


def rows(text: str) -> list[dict[str, str]]:
    """CSV rows as dicts. Some exports start with a "Notes:" paragraph before the header: it's skipped."""
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if "," in line and not line.lower().startswith("notes")), 0)
    reader = csv.DictReader(io.StringIO("\n".join(lines[start:])))
    return [{(k or "").strip(): (v or "").strip() for k, v in row.items()} for row in reader]


def to_date(value: str) -> str:
    """LinkedIn's "Jan 2020", "2020" or "1/2020" as ``2020-01`` / ``2020``; "" when it can't be read."""
    value = value.strip()
    for fmt in DATE_FORMATS:
        try:
            parsed = datetime.strptime(value, fmt)
        except ValueError:
            continue
        return f"{parsed.year:04d}" if fmt == "%Y" else f"{parsed.year:04d}-{parsed.month:02d}"
    for fmt in LONG_DATE_FORMATS:
        try:
            parsed = datetime.strptime(value, fmt)
        except ValueError:
            continue
        return f"{parsed.year:04d}-{parsed.month:02d}"
    return ""


def split_description(text: str) -> tuple[str, list[str]]:
    """A position's description as (summary, wins): bulleted lines become wins, the rest the summary."""
    summary: list[str] = []
    wins: list[str] = []
    for line in text.splitlines():
        if BULLET.match(line):
            wins.append(BULLET.sub("", line).strip())
        elif line.strip():
            summary.append(line.strip())
    return " ".join(summary), wins


def norm(value: str) -> str:
    """For matching: lowercase, single spaces."""
    return " ".join(value.lower().split())


@dataclass
class Incoming:
    """One item from the export: where it goes, how it's matched, and the fields it sets."""

    collection: str                      # "profile", "experience", "education", "certifications", "skills"
    key: str
    title: str
    fields: dict[str, Any]
    match: tuple[str, ...] = ()          # fields that identify a hand-made item (company, role)


def parse(data: bytes) -> list[Incoming]:
    """Every item in the export, mapped to the site's fields."""
    files = read_zip(data)
    items: list[Incoming] = []
    for row in files.get("Profile.csv", [])[:1]:
        name = " ".join(part for part in (row.get("First Name", ""), row.get("Last Name", "")) if part)
        fields = {"name": name, "pitch": row.get("Headline", ""), "about": row.get("Summary", ""),
                  "location": row.get("Geo Location", "")}
        items.append(Incoming("profile", "profile", "Profile", {k: v for k, v in fields.items() if v}))
    for row in files.get("Positions.csv", []):
        company, role = row.get("Company Name", ""), row.get("Title", "")
        if not company or not role:
            continue
        summary, wins = split_description(row.get("Description", ""))
        start = to_date(row.get("Started On", ""))
        items.append(Incoming(
            "experience", f"position:{norm(company)}|{norm(role)}|{start}", f"{role} · {company}",
            {"company": company, "role": role, "location": row.get("Location", ""), "start": start,
             "end": to_date(row.get("Finished On", "")), "summary": summary, "wins": wins},
            match=("company", "role")))
    for row in files.get("Education.csv", []):
        school = row.get("School Name", "")
        if not school:
            continue
        notes = "\n\n".join(part for part in (row.get("Notes", ""), row.get("Activities", "")) if part)
        degree = row.get("Degree Name", "")
        items.append(Incoming(
            "education", f"education:{norm(school)}|{norm(degree)}", school,
            {"school": school, "degree": degree, "start": to_date(row.get("Start Date", "")),
             "end": to_date(row.get("End Date", "")), "notes": notes},
            match=("school",)))
    for row in files.get("Certifications.csv", []):
        name = row.get("Name", "")
        if not name:
            continue
        url = row.get("Url", "")
        items.append(Incoming(
            "certifications", f"certification:{norm(name)}|{norm(row.get('Authority', ''))}", name,
            {"name": name, "authority": row.get("Authority", ""),
             "url": url if url.lower().startswith(("https://", "http://")) else "",
             "issued": to_date(row.get("Started On", "")), "expires": to_date(row.get("Finished On", ""))},
            match=("name",)))
    skills = list(dict.fromkeys(row.get("Name", "") for row in files.get("Skills.csv", []) if row.get("Name")))
    if skills:
        items.append(Incoming("skills", "skills", SKILLS_GROUP, {"name": SKILLS_GROUP, "skills": skills}))
    return items


# Planning and applying --------------------------------------------------------------------------------------------


class Change(BaseModel):
    """What an import does (or would do) to one item."""

    collection: str
    title: str
    action: str                          # add | update | unchanged | conflict | deleted
    updated: list[str] = []              # fields that take LinkedIn's value
    kept: list[str] = []                 # fields you changed, left as they are
    link: str = ""                       # the admin page for it


class Result(BaseModel):
    """A whole import's changes, and how many of each action."""

    changes: list[Change]
    counts: dict[str, int]
    applied: bool


@dataclass
class Target:
    """Where an incoming item lands: an existing item (or the profile), its current values, its last import."""

    item_id: int | None
    current: dict[str, Any] | None
    record: ImportRow | None
    deleted: bool = False
    extra: dict[str, Any] = field(default_factory=dict)


class LinkedInImport:
    """Plan or run an import as ``actor``."""

    def __init__(self, session: Session, actor: Actor | None = None):
        """Use the caller's session."""
        self.session = session
        self.site = SiteService(session, actor)

    def records(self) -> dict[str, ImportRow]:
        """Every remembered import, by key."""
        found = self.session.scalars(select(ImportRow).where(ImportRow.source == SOURCE))
        return {row.key: row for row in found}

    def target(self, item: Incoming, records: dict[str, ImportRow]) -> Target:
        """Find where ``item`` goes."""
        record = records.get(item.key)
        if item.collection == "profile":
            return Target(1, self.site.profile().model_dump(mode="json"), record)
        if item.collection == "skills":
            return self.skills_target(item, record)
        if record is not None:
            found = self.site.item(item.collection, record.item_id)
            if found is None:
                return Target(None, None, record, deleted=True)
            return Target(record.item_id, found.model_dump(mode="json"), record)
        claimed = {row.item_id for row in records.values() if row.collection == item.collection}
        for existing in self.site.items(item.collection):
            if existing.id in claimed:
                continue
            values = existing.model_dump(mode="json")
            if all(norm(str(values.get(f, ""))) == norm(str(item.fields.get(f, ""))) for f in item.match):
                return Target(existing.id, values, None)
        return Target(None, None, None)

    def skills_target(self, item: Incoming, record: ImportRow | None) -> Target:
        """The "More skills" group, holding the LinkedIn skills no other group already lists."""
        groups = self.site.items("skills")
        group = next((g for g in groups if record and g.id == record.item_id), None)
        if group is None:
            group = next((g for g in groups if norm(g.name) == norm(SKILLS_GROUP)), None)
        elsewhere = {norm(s) for g in groups if group is None or g.id != group.id for s in g.skills}
        item.fields["skills"] = [s for s in item.fields["skills"] if norm(s) not in elsewhere]
        if group is None:
            return Target(None, None, record, deleted=record is not None)
        return Target(group.id, group.model_dump(mode="json"), record)

    def decide(self, item: Incoming, target: Target, overwrite: bool) -> tuple[Change, dict[str, Any]]:
        """The change for one item, and the fields to write."""
        link = self.link(item.collection, target.item_id)
        if target.deleted:
            return Change(collection=item.collection, title=item.title, action="deleted", link=link), {}
        if target.current is None and item.collection == "skills" and not item.fields["skills"]:
            return Change(collection=item.collection, title=item.title, action="unchanged", link=link), {}
        if target.current is None:
            return Change(collection=item.collection, title=item.title, action="add",
                          updated=sorted(item.fields), link=link), dict(item.fields)
        snapshot = target.record.snapshot if target.record else {}
        updated, kept, write = [], [], {}
        for name, new in item.fields.items():
            current = target.current.get(name)
            if comparable(current) == comparable(new):
                continue
            untouched = name in snapshot and comparable(current) == comparable(snapshot[name])
            empty = current in ("", None, [])
            if untouched or empty or overwrite:
                updated.append(name)
                write[name] = new
            else:
                kept.append(name)
        action = "conflict" if kept else "update" if updated else "unchanged"
        return Change(collection=item.collection, title=item.title, action=action, updated=updated, kept=kept,
                      link=link), write

    def link(self, collection: str, item_id: int | None) -> str:
        """The admin page for an item."""
        if collection == "profile":
            return "#/profile"
        return f"#/{collection}/{item_id}" if item_id else f"#/{collection}"

    def run(self, data: bytes, *, apply: bool, overwrite_edited: bool = False) -> Result:
        """Plan the import of ``data`` (a LinkedIn export zip) or, with ``apply``, carry it out."""
        items = parse(data)
        records = self.records()
        changes: list[Change] = []
        for item in items:
            target = self.target(item, records)
            change, write = self.decide(item, target, overwrite_edited)
            if apply and change.action != "deleted":
                item_id = self.write(item, target, write) if write else target.item_id
                if item_id is not None:
                    self.remember(item, item_id, target.record)
                    change.link = self.link(item.collection, item_id)
            changes.append(change)
        if apply:
            self.session.commit()
        counts: dict[str, int] = {}
        for change in changes:
            counts[change.action] = counts.get(change.action, 0) + 1
        return Result(changes=changes, counts=counts, applied=apply)

    def write(self, item: Incoming, target: Target, write: dict[str, Any]) -> int:
        """Save ``write`` onto the item (adding it when new); returns its id. ImportProblem when invalid."""
        try:
            if item.collection == "profile":
                profile = {**self.site.profile().model_dump(mode="json"), **write}
                self.site.save_profile(ProfileIn.model_validate(profile))
                return 1
            kind = COLLECTIONS[item.collection]
            if target.item_id is None:
                values = {**write}
                if "sort" in kind.model_in.model_fields:
                    values["sort"] = self.site.count(item.collection) + 100
                return int(self.site.create(item.collection, kind.model_in.model_validate(values)).id)
            merged = {**(target.current or {}), **write}
            self.site.replace(item.collection, target.item_id, kind.model_in.model_validate(merged))
            return target.item_id
        except ValidationError as exc:
            problem = exc.errors()[0]
            raise ImportProblem(f"{item.title}: {problem.get('loc', [''])[-1]}: {problem['msg']}") from exc

    def remember(self, item: Incoming, item_id: int, record: ImportRow | None) -> None:
        """Store what LinkedIn said, for the next import."""
        if record is None:
            record = ImportRow(source=SOURCE, key=item.key, collection=item.collection, item_id=item_id)
            self.session.add(record)
        record.item_id, record.snapshot, record.imported_at = item_id, dict(item.fields), utc_now()


def comparable(value: Any) -> Any:
    """A value in a form where "", None and [] are equal, and lists compare item by item."""
    if value in (None, ""):
        return ""
    if isinstance(value, list):
        return [str(v).strip() for v in value] or ""
    return str(value).strip()
