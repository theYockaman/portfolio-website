"""Live GitHub data (with GitHub faked) and the social links, icons and embeds."""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy.orm import Session

from portfolio.core.actor import Actor
from portfolio.core.config import AppConfig
from portfolio.features.site import github, social
from portfolio.features.site.service import SiteService

ADMIN = Actor(user_id=1, name="admin", via="web")


def raw_repo(name: str, **extra: Any) -> dict[str, Any]:
    """A REST repository as GitHub sends it."""
    return {"name": name, "description": f"{name} things", "html_url": f"https://github.com/ada/{name}",
            "language": "Python", "stargazers_count": 2, "forks_count": 0, "pushed_at": "2026-12-01T00:00:00Z",
            "fork": False, "archived": False, "private": False, **extra}


class FakeGitHub:
    """Stands in for integrations.github: canned answers, and a record of what was asked."""

    def __init__(self, fail: bool = False):
        """Answer normally, or fail every call."""
        self.fail = fail
        self.calls: list[str] = []

    def rest(self, path: str, token: str | None = None, timeout: float = 10) -> Any:
        """Canned REST answers."""
        self.calls.append(path)
        if self.fail:
            raise ConnectionError("GitHub answered 403: rate limited")
        if path.endswith("/repos?type=owner&sort=pushed&per_page=100"):
            return [raw_repo("winston"), raw_repo("tools", language="TypeScript", stargazers_count=5),
                    raw_repo("fork-of-x", fork=True), raw_repo("old", archived=True),
                    raw_repo("nexus-trading"), raw_repo("secret", private=True)]
        return {"login": "ada", "name": "Ada", "html_url": "https://github.com/ada", "followers": 3}

    def graphql(self, query: str, variables: dict[str, Any], token: str, timeout: float = 10) -> dict[str, Any]:
        """A canned GraphQL answer: pinned repositories (one private) and two weeks of contributions."""
        self.calls.append("graphql")
        days = [{"date": f"2026-12-{d:02d}", "contributionCount": d % 3, "contributionLevel": "FIRST_QUARTILE"}
                for d in range(1, 15)]
        return {"user": {"pinnedItems": {"nodes": [{"name": "tools", "isPrivate": False},
                                                   {"name": "secret", "isPrivate": True}]},
                         "contributionsCollection": {"contributionCalendar": {
                             "totalContributions": 14,
                             "weeks": [{"contributionDays": days[:7]}, {"contributionDays": days[7:]}]}}}}


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeGitHub:
    """GitHub, faked."""
    found = FakeGitHub()
    monkeypatch.setattr(github.api, "rest", found.rest)
    monkeypatch.setattr(github.api, "graphql", found.graphql)
    return found


def set_user(session: Session, username: str, hidden: list[str] | None = None) -> SiteService:
    """Set the profile's GitHub username and hidden repositories."""
    site = SiteService(session, ADMIN)
    profile = site.profile()
    site.save_profile(profile.model_copy(update={"github_username": username, "github_hidden": hidden or []}))
    return site


def test_public_repositories_only(session: Session, cfg: AppConfig, fake: FakeGitHub) -> None:
    """Forks, archived, private and hidden repositories never show; without a token there's no calendar."""
    site = set_user(session, "ada", hidden=["nexus-trading"])
    status = github.refresh(session, cfg)
    assert status["error"] == "" and "graphql" not in fake.calls
    view = github.public_view(session, site.profile())
    names = [r["name"] for r in view["recent"]]
    assert names == ["winston", "tools"] or set(names) == {"winston", "tools"}
    assert view["count"] == 2 and view["stars"] == 7 and view["calendar"] is None and view["pinned"] == []
    assert "secret" not in str(view)


def test_a_token_adds_pinned_and_the_calendar(session: Session, cfg: AppConfig, fake: FakeGitHub) -> None:
    """With a token: pinned repositories (public ones only) and the contribution calendar."""
    site = set_user(session, "ada")
    with_token = cfg.model_copy(update={"github": cfg.github.model_copy(update={"token": "ghp_test"})})
    github.refresh(session, with_token)
    view = github.public_view(session, site.profile())
    assert [r["name"] for r in view["pinned"]] == ["tools"]
    assert view["calendar"]["total"] == 14 and len(view["calendar"]["cells"]) == 14
    assert {cell["y"] for cell in view["calendar"]["cells"]} <= set(range(7))


def test_failures_keep_the_last_good_data(session: Session, cfg: AppConfig, fake: FakeGitHub) -> None:
    """When GitHub fails the old data stays and the error is reported; a new username drops the old data."""
    site = set_user(session, "ada")
    github.refresh(session, cfg)
    fake.fail = True
    status = github.refresh(session, cfg)
    assert "rate limited" in status["error"] and len(status["repos"]) == 5
    assert github.public_view(session, site.profile())["count"] == 3
    site = set_user(session, "someone-else")
    github.refresh(session, cfg)
    assert github.public_view(session, site.profile()) == {}
    set_user(session, "")
    assert github.refresh(session, cfg)["username"] == ""


def test_github_usernames_are_checked(session: Session) -> None:
    """A username with spaces or slashes is refused; a leading @ is dropped."""
    site = SiteService(session, ADMIN)
    profile = site.profile()
    assert site.save_profile(profile.model_copy(update={"github_username": "ada"})).github_username == "ada"
    from pydantic import ValidationError

    from portfolio.features.site.service import ProfileIn
    with pytest.raises(ValidationError):
        ProfileIn(github_username="ada/../x")
    assert ProfileIn(github_username="@theYockaman").github_username == "theYockaman"


def test_platforms_and_icons() -> None:
    """Links are recognized by host; unknown ones get a plain link icon."""
    assert social.platform("https://www.linkedin.com/in/ada").key == "linkedin"
    assert social.platform("https://x.com/ada").name == "X"
    assert social.platform("https://twitter.com/ada").key == "x"
    assert social.platform("https://ada.substack.com").key == "substack"
    assert social.platform("https://hachyderm.io/@ada").key == "mastodon"
    assert social.platform("mailto:ada@example.com").key == "email"
    assert social.platform("https://ada.dev").key == "link"
    assert 'aria-hidden="true"' in social.icon("github")
    assert "<path" in social.icon("not-a-brand")


def test_embeds_are_built_from_ids() -> None:
    """YouTube and Vimeo links become privacy-mode players; anything else isn't embedded."""
    assert social.embed("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=10").src == \
        "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"
    assert social.embed("https://youtu.be/dQw4w9WgXcQ").provider == "YouTube"
    assert social.embed("https://youtube.com/shorts/dQw4w9WgXcQ") is not None
    assert social.embed("https://vimeo.com/123456789").src == "https://player.vimeo.com/video/123456789?dnt=1"
    assert social.embed("https://www.youtube.com/watch?v=bad\"><script>") is None
    assert social.embed("https://x.com/ada/status/1") is None
    assert social.oembed_endpoint("https://x.com/ada/status/1").startswith("https://publish.twitter.com/oembed")
    assert social.oembed_endpoint("https://www.instagram.com/p/abc/") is None


def test_oembed_lookup_keeps_text_only(monkeypatch: pytest.MonkeyPatch) -> None:
    """A post's oEmbed HTML is reduced to plain text; nothing else from it is kept."""
    import io
    import json

    class Answer(io.BytesIO):
        """A urlopen result."""

        def __enter__(self) -> Answer:
            """Context manager."""
            return self

        def __exit__(self, *args: object) -> None:
            """Context manager."""

    body = {"author_name": "Ada", "provider_name": "Twitter",
            "html": '<blockquote><p>Shipped the &amp; <a href="x">thing</a></p>&mdash; Ada</blockquote><script>x</script>'}
    monkeypatch.setattr(social.urllib.request, "urlopen",
                        lambda request, timeout=0: Answer(json.dumps(body).encode()))
    found = social.lookup("https://x.com/ada/status/1")
    assert found == {"title": "Shipped the & thing", "author": "Ada", "provider": "Twitter"}
    with pytest.raises(ValueError):
        social.lookup("https://www.instagram.com/p/abc/")
