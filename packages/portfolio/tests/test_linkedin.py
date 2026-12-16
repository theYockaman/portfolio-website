"""The LinkedIn data export import: reading the zip, mapping, and re-imports that keep your edits."""

from __future__ import annotations

import io
import zipfile

import pytest
from sqlalchemy.orm import Session

from portfolio.core.actor import Actor
from portfolio.features.site import linkedin
from portfolio.features.site.service import ExperienceIn, SiteService, SkillGroupIn

ADMIN = Actor(user_id=1, name="admin", via="web")

PROFILE = ("First Name,Last Name,Maiden Name,Address,Birth Date,Headline,Summary,Industry,Zip Code,Geo Location,"
           "Twitter Handles,Websites,Instant Messengers\n"
           'Ada,Lovelace,,"1 Private Street",Dec 10 1815,Engineer of engines,"I build things.",Software,00000,'
           '"London, England",,,\n')
POSITIONS = ("Company Name,Title,Description,Location,Started On,Finished On\n"
             'Acme Freight,Systems Analyst,"Ran the TMS.\n• Cut tender time 40%\n• Automated spot bids",'
             '"Des Moines, IA",Jan 2021,\n'
             "Old Co,Intern,,,Jun 2019,Aug 2019\n")
EDUCATION = ("School Name,Start Date,End Date,Notes,Degree Name,Activities\n"
             "State University,2016,2020,Dean's list,B.S. Engineering,Robotics club\n")
SKILLS = "Name\nPython\nOracle OTM\nSQL\n"
CERTS = ("Name,Url,Authority,Started On,Finished On,License Number\n"
         "Cloud Practitioner,https://example.com/verify/1,Example Cloud,Mar 2024,,ABC123\n")


def export(**files: str) -> bytes:
    """A LinkedIn-style zip; the defaults hold every file, keyword arguments replace one (name without .csv)."""
    found = {"Profile": PROFILE, "Positions": POSITIONS, "Education": EDUCATION, "Skills": SKILLS,
             "Certifications": CERTS} | files
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, text in found.items():
            archive.writestr(f"Basic_LinkedInDataExport_12-15-2026/{name}.csv", "﻿" + text)
        archive.writestr("Basic_LinkedInDataExport_12-15-2026/Connections.csv", "Notes:\nnot read\n")
    return buffer.getvalue()


@pytest.fixture
def site(session: Session) -> SiteService:
    """A SiteService acting as a test admin."""
    return SiteService(session, ADMIN)


def run(session: Session, data: bytes, apply: bool = True, overwrite: bool = False) -> linkedin.Result:
    """Plan or apply an import."""
    return linkedin.LinkedInImport(session, ADMIN).run(data, apply=apply, overwrite_edited=overwrite)


def test_dates_and_descriptions_are_mapped() -> None:
    """LinkedIn's dates become YYYY-MM or YYYY; bulleted lines become wins."""
    assert linkedin.to_date("Jan 2021") == "2021-01"
    assert linkedin.to_date("2016") == "2016"
    assert linkedin.to_date("3/2020") == "2020-03"
    assert linkedin.to_date("Mar 15, 2024") == "2024-03"
    assert linkedin.to_date("someday") == ""
    assert linkedin.split_description("Ran it.\n• Cut 40%\n- Saved time") == ("Ran it.", ["Cut 40%", "Saved time"])


def test_not_a_zip_or_no_known_files() -> None:
    """Anything but a LinkedIn export is refused with a helpful message."""
    with pytest.raises(linkedin.ImportProblem, match="zip"):
        linkedin.parse(b"not a zip")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("other.csv", "a,b\n")
    with pytest.raises(linkedin.ImportProblem, match="no Profile"):
        linkedin.parse(buffer.getvalue())


def test_preview_changes_nothing(session: Session, site: SiteService) -> None:
    """A preview lists what would happen and writes nothing."""
    result = run(session, export(), apply=False)
    assert not result.applied and result.counts["add"] >= 5
    assert site.count("experience") == 0 and site.count("education") == 0


def test_first_import_fills_the_site(session: Session, site: SiteService) -> None:
    """The first import adds jobs, schools, certifications, skills and the profile's public fields only."""
    result = run(session, export())
    assert result.applied
    profile = site.profile()
    assert profile.name == "Ada Lovelace" and profile.pitch == "Engineer of engines"
    assert profile.location == "London, England" and profile.about == "I build things."
    assert "Private Street" not in str(profile.model_dump()) and "1815" not in str(profile.model_dump())
    jobs = {job.company: job for job in site.items("experience")}
    assert jobs["Acme Freight"].start == "2021-01" and jobs["Acme Freight"].end == ""
    assert jobs["Acme Freight"].wins == ["Cut tender time 40%", "Automated spot bids"]
    assert jobs["Acme Freight"].summary == "Ran the TMS."
    school = site.items("education")[0]
    assert (school.school, school.degree, school.start, school.end) == ("State University", "B.S. Engineering",
                                                                        "2016", "2020")
    cert = site.items("certifications")[0]
    assert cert.issued == "2024-03" and cert.url == "https://example.com/verify/1"
    assert site.items("skills")[0].skills == ["Python", "Oracle OTM", "SQL"]
    assert run(session, export()).counts == {"unchanged": 6}                   # running it again changes nothing


def test_reimport_keeps_your_edits(session: Session, site: SiteService) -> None:
    """A field you edited is kept and reported; untouched fields take LinkedIn's new values."""
    run(session, export())
    job = next(j for j in site.items("experience") if j.company == "Acme Freight")
    site.replace("experience", job.id, ExperienceIn.model_validate(
        {**job.model_dump(), "wins": ["Cut tender time 42% (measured)"]}))
    newer = POSITIONS.replace("Ran the TMS.", "Ran the TMS and the docks.")
    newer = newer.replace("• Cut tender time 40%", "• Cut tender time 45%")
    result = run(session, export(Positions=newer))
    change = next(c for c in result.changes if c.title.endswith("Acme Freight"))
    assert change.action == "conflict" and change.kept == ["wins"] and change.updated == ["summary"]
    job = site.item("experience", job.id)
    assert job.summary == "Ran the TMS and the docks." and job.wins == ["Cut tender time 42% (measured)"]
    forced = run(session, export(Positions=newer), overwrite=True)
    assert next(c for c in forced.changes if c.title.endswith("Acme Freight")).action == "update"
    assert site.item("experience", job.id).wins == ["Cut tender time 45%", "Automated spot bids"]


def test_deleted_items_stay_deleted_and_hand_made_ones_are_matched(session: Session, site: SiteService) -> None:
    """Deleting an imported job sticks; a job you typed yourself is matched, not added twice."""
    mine = site.create("experience", ExperienceIn(company="Acme Freight", role="Systems Analyst",
                                                  summary="My own words."))
    site.create("skills", SkillGroupIn(name="Supply chain", skills=["Oracle OTM"]))
    first = run(session, export())
    change = next(c for c in first.changes if c.title.endswith("Acme Freight"))
    assert change.action == "conflict" and "summary" in change.kept     # your words kept
    assert site.count("experience") == 2                                 # Acme matched, Old Co added
    assert site.item("experience", mine.id).summary == "My own words."
    more = next(g for g in site.items("skills") if g.name == linkedin.SKILLS_GROUP)
    assert more.skills == ["Python", "SQL"]                              # Oracle OTM is already grouped
    intern = next(j for j in site.items("experience") if j.company == "Old Co")
    site.delete("experience", intern.id)
    again = run(session, export())
    assert next(c for c in again.changes if c.title.endswith("Old Co")).action == "deleted"
    assert site.count("experience") == 1


def test_profile_fields_you_wrote_are_asked_about(session: Session, site: SiteService) -> None:
    """A pitch you wrote before the first import is a conflict, not silently replaced."""
    profile = site.profile()
    site.save_profile(profile.model_copy(update={"pitch": "My own pitch"}))
    result = run(session, export())
    change = next(c for c in result.changes if c.collection == "profile")
    assert change.action == "conflict" and change.kept == ["pitch"] and "name" in change.updated
    assert site.profile().pitch == "My own pitch"


def test_the_checklist_asks_for_the_import(session: Session, site: SiteService) -> None:
    """Until an import has run, the checklist asks for one; afterwards it doesn't."""
    assert any(p.where == "LinkedIn" for p in site.placeholders())
    run(session, export())
    assert not any(p.where == "LinkedIn" for p in site.placeholders())
    assert not any(p.where == "Education" for p in site.placeholders())
