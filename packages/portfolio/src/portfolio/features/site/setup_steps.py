"""The site's setup wizard step: your GitHub username, so the home page can show your public repositories.

Optional: skip it and set it later on the admin's GitHub page. The value goes straight onto the profile, in the
same transaction as the first admin, and the worker's hourly job fetches the repositories.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from portfolio.core.config import AppConfig
from portfolio.core.db import utc_now
from portfolio.features.setup.steps import SetupStep, StepError, StepField
from portfolio.features.site.service import GITHUB_USER, SiteService


def check(values: dict[str, Any]) -> dict[str, Any]:
    """The username without a leading @; StepError when GitHub couldn't have it."""
    name = str(values.get("username", "")).strip().removeprefix("@")
    if not name or not GITHUB_USER.match(name):
        raise StepError("GitHub username: letters, digits and single hyphens, up to 39 characters", "username")
    return {"username": name}


def apply(session: Session, cfg: AppConfig, values: dict[str, Any]) -> None:
    """Put the username on the profile (no commit: setup commits everything at once)."""
    row = SiteService(session).profile_row()
    row.github_username = values["username"]
    row.updated_at = utc_now()


STEPS = [
    SetupStep(
        id="github",
        title="GitHub",
        description="Your public repositories, and how recently you worked on them, show on the home page. "
                    "Private repositories never do. Skip this to add it later on the admin's GitHub page.",
        fields=(StepField(name="username", label="GitHub username", required=True, placeholder="theYockaman",
                          help="As in github.com/<username>."),),
        validate=check,
        apply=apply,
        order=50,
    ),
]
