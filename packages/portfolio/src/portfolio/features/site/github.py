"""Live GitHub data for the profile's username: public repositories, pinned repositories and contributions.

``refresh`` fetches and stores it in ``site_github_cache`` (the worker runs it hourly, the admin on demand). The
public pages only ever read that cache, so they stay fast and never wait on GitHub, and keep showing the last good
data when GitHub can't be reached.

Only public data is used. Repositories come from ``/users/<name>/repos``, which lists public ones only, and any
item marked private is dropped anyway, so a token that can see private repositories never shows them. Private
work appears only as the hand-made project cards in the admin. Forks, archived repositories and the names in the
profile's ``github_hidden`` list are left out.
"""

from __future__ import annotations

from collections import Counter
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from portfolio.core.config import AppConfig
from portfolio.core.db import utc_now
from portfolio.features.site.models import GitHubCacheRow
from portfolio.features.site.service import Profile, SiteService
from portfolio.integrations import github as api

QUERY = """
query($login: String!) {
  user(login: $login) {
    pinnedItems(first: 6, types: REPOSITORY) {
      nodes { ... on Repository { name isPrivate } }
    }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount contributionLevel } }
      }
    }
  }
}
"""
LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}


def repo(raw: dict[str, Any]) -> dict[str, Any]:
    """The fields the site shows from one REST repository."""
    return {
        "name": str(raw.get("name", "")),
        "description": str(raw.get("description") or ""),
        "url": str(raw.get("html_url", "")),
        "homepage": str(raw.get("homepage") or ""),
        "language": str(raw.get("language") or ""),
        "stars": int(raw.get("stargazers_count") or 0),
        "forks": int(raw.get("forks_count") or 0),
        "topics": [str(t) for t in raw.get("topics") or []][:6],
        "pushed_at": str(raw.get("pushed_at") or raw.get("updated_at") or ""),
        "fork": bool(raw.get("fork")),
        "archived": bool(raw.get("archived")),
        "private": bool(raw.get("private")),
    }


def fetch(username: str, token: str | None, timeout: float = 10) -> dict[str, Any]:
    """Everything the site shows for ``username``. Raises ConnectionError when GitHub can't be read."""
    user = api.rest(f"/users/{username}", token, timeout)
    raw = api.rest(f"/users/{username}/repos?type=owner&sort=pushed&per_page=100", token, timeout)
    data: dict[str, Any] = {
        "user": {"login": str(user.get("login") or username), "name": str(user.get("name") or ""),
                 "url": str(user.get("html_url") or f"https://github.com/{username}"),
                 "followers": int(user.get("followers") or 0)},
        "repos": [repo(item) for item in raw if not item.get("private")],
        "pinned": [],
        "calendar": None,
    }
    if token:
        found = (api.graphql(QUERY, {"login": username}, token, timeout).get("user") or {})
        nodes = (found.get("pinnedItems") or {}).get("nodes") or []
        data["pinned"] = [node["name"] for node in nodes if node and not node.get("isPrivate")]
        calendar = ((found.get("contributionsCollection") or {}).get("contributionCalendar")) or {}
        if calendar:
            data["calendar"] = {
                "total": int(calendar.get("totalContributions") or 0),
                "weeks": [[{"date": day["date"], "count": int(day["contributionCount"]),
                            "level": LEVELS.get(day.get("contributionLevel", "NONE"), 0)}
                           for day in week.get("contributionDays", [])]
                          for week in calendar.get("weeks", [])],
            }
    return data


def cache_row(session: Session) -> GitHubCacheRow:
    """The cache row, made empty on first use."""
    row = session.get(GitHubCacheRow, 1)
    if row is None:
        row = GitHubCacheRow(id=1, data={})
        session.add(row)
        session.flush()
    return row


def refresh(session: Session, cfg: AppConfig) -> dict[str, Any]:
    """Fetch the profile's GitHub data into the cache; returns ``status``. Old data stays when GitHub fails."""
    username = SiteService(session).profile().github_username
    row = cache_row(session)
    if not username:
        row.username, row.data, row.fetched_at, row.error = "", {}, None, ""
        session.commit()
        return status(session)
    try:
        data = fetch(username, cfg.github.token, cfg.github.timeout_seconds)
    except ConnectionError as exc:
        row.error = str(exc)[:500]
        if row.username != username:          # don't keep showing another account's repositories
            row.username, row.data, row.fetched_at = username, {}, None
        session.commit()
        return status(session)
    row.username, row.data, row.fetched_at, row.error = username, data, utc_now(), ""
    session.commit()
    return status(session)


def status(session: Session) -> dict[str, Any]:
    """For the admin: the cached username, when it was fetched, the last error, and every public repository."""
    row = cache_row(session)
    data = row.data or {}
    return {"username": row.username, "fetched_at": row.fetched_at, "error": row.error,
            "repos": [{"name": r["name"], "description": r["description"], "fork": r["fork"],
                       "archived": r["archived"]} for r in data.get("repos", [])],
            "pinned": data.get("pinned", []), "has_calendar": bool(data.get("calendar"))}


def public_view(session: Session, profile: Profile, recent: int = 6) -> dict[str, Any]:
    """What the home page's GitHub section shows; empty when there's nothing (no username, nothing fetched)."""
    row = session.get(GitHubCacheRow, 1)
    if row is None or not profile.github_username or row.username != profile.github_username or not row.data:
        return {}
    hidden = {name.lower() for name in profile.github_hidden}
    shown = [r for r in row.data.get("repos", [])
             if not (r["fork"] or r["archived"] or r["private"]) and r["name"].lower() not in hidden]
    by_name = {r["name"]: r for r in shown}
    pinned = [by_name[name] for name in row.data.get("pinned", []) if name in by_name]
    others = sorted((r for r in shown if r not in pinned), key=lambda r: r["pushed_at"], reverse=True)
    languages = Counter(r["language"] for r in shown if r["language"]).most_common(5)
    return {
        "user": row.data.get("user", {}),
        "pinned": pinned,
        "recent": others[:recent],
        "count": len(shown),
        "stars": sum(r["stars"] for r in shown),
        "languages": languages,
        "calendar": heatmap(row.data.get("calendar")),
        "fetched_at": row.fetched_at,
    }


def heatmap(calendar: dict[str, Any] | None) -> dict[str, Any] | None:
    """The contribution calendar as cells to draw: a column per week, a row per weekday (Sunday on top)."""
    if not calendar or not calendar.get("weeks"):
        return None
    cells = []
    for x, week in enumerate(calendar["weeks"]):
        for day in week:
            try:
                weekday = date.fromisoformat(day["date"]).weekday()
            except (KeyError, ValueError):
                continue
            count = int(day.get("count", 0))
            label = f"{count} contribution{'s' if count != 1 else ''} on {day['date']}"
            cells.append({"x": x, "y": (weekday + 1) % 7, "level": int(day.get("level", 0)), "label": label})
    return {"total": calendar.get("total", 0), "columns": len(calendar["weeks"]), "cells": cells}
