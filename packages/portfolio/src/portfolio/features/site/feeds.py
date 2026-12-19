"""Live posts from the profile's social links: a Bluesky profile, a Mastodon profile, a DEV, Medium, Hashnode or
Substack blog, a YouTube channel, or any RSS or Atom feed named by hand.

A link shows posts when its ``feed`` box is ticked and its platform has a public feed (``source_for`` works out
the address). ``refresh`` reads every such feed into ``site_feed_cache`` (the worker runs it hourly, the admin on
demand); the public pages only read the cache, so they stay fast and keep the last good posts when a feed is down.

LinkedIn, Instagram and X have no public feed that works without signing in, so they stay links: nothing here
scrapes a page or signs in anywhere.
"""

from __future__ import annotations

import re
import urllib.parse
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from portfolio.core.db import utc_now
from portfolio.features.site import social
from portfolio.features.site.models import FeedCacheRow
from portfolio.features.site.service import Link, Profile
from portfolio.integrations import feeds as api

HANDLE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.:_-]{0,252}$")
USER = re.compile(r"^@?[A-Za-z0-9_.-]{1,64}$")
CHANNEL = re.compile(r"^UC[A-Za-z0-9_-]{22}$")
KEEP = 10
# Platforms whose posts can't be read without signing in: shown as links, with this reason in the admin.
NO_FEED = {"linkedin": "LinkedIn has no public feed; it stays a link.",
           "instagram": "Instagram has no public feed; it stays a link.",
           "x": "X has no free public feed; it stays a link.",
           "github": "GitHub has its own section (repositories and activity)."}


@dataclass(frozen=True)
class Source:
    """Where a link's posts come from: ``kind`` "rss" (``feed`` is its address) or "bluesky" (a handle)."""

    platform: str
    name: str
    feed: str
    kind: str = "rss"

    @property
    def key(self) -> str:
        """What the cache row is keyed by."""
        return f"bluesky:{self.feed}" if self.kind == "bluesky" else self.feed


def source_for(link: Link) -> Source | None:
    """Where ``link``'s public posts can be read, or None when its platform has no public feed."""
    where = social.platform(link.url)
    if link.feed_url:
        return Source(where.key, where.name, link.feed_url)
    parts = urllib.parse.urlsplit(link.url)
    host = (parts.hostname or "").lower()
    segments = [s for s in parts.path.split("/") if s]
    if parts.scheme != "https" or not host:
        return None
    if where.key == "bluesky" and len(segments) >= 2 and segments[0] == "profile" and HANDLE.match(segments[1]):
        return Source(where.key, where.name, segments[1], "bluesky")
    if where.key == "mastodon" and len(segments) == 1:
        return Source(where.key, where.name, f"https://{host}/{segments[0]}.rss")
    if where.key == "devto" and len(segments) == 1 and USER.match(segments[0]):
        return Source(where.key, where.name, f"https://dev.to/feed/{segments[0]}")
    if where.key == "medium":
        if host.endswith(".medium.com") and host != "www.medium.com":
            return Source(where.key, where.name, f"https://{host}/feed")
        if segments and segments[0].startswith("@") and USER.match(segments[0]):
            return Source(where.key, where.name, f"https://medium.com/feed/{segments[0]}")
    if where.key == "hashnode" and host.endswith(".hashnode.dev"):
        return Source(where.key, where.name, f"https://{host}/rss.xml")
    if where.key == "substack" and host.endswith(".substack.com"):
        return Source(where.key, where.name, f"https://{host}/feed")
    if where.key == "youtube" and len(segments) >= 2 and segments[0] == "channel" and CHANNEL.match(segments[1]):
        return Source(where.key, where.name, f"https://www.youtube.com/feeds/videos.xml?channel_id={segments[1]}")
    return None


def why_not(link: Link) -> str:
    """Why a link can't show posts, in a sentence for the admin."""
    where = social.platform(link.url)
    if where.key in NO_FEED:
        return NO_FEED[where.key]
    if where.key == "youtube":
        return "Use your channel's address (youtube.com/channel/UC…), or paste its feed address."
    return "No public feed found for this address. Paste the feed's address (RSS or Atom) to use one."


def wanted(profile: Profile) -> list[tuple[Link, Source]]:
    """The links whose posts should show, each with its source (duplicates dropped)."""
    found: dict[str, tuple[Link, Source]] = {}
    for link in profile.links:
        source = source_for(link) if link.feed else None
        if source and source.key not in found:
            found[source.key] = (link, source)
    return list(found.values())


def read(source: Source, timeout: float = 10) -> list[dict[str, str]]:
    """Fetch one source's newest posts; ConnectionError on any failure."""
    if source.kind == "bluesky":
        return api.bluesky(source.feed, KEEP, timeout)
    return api.rss(source.feed, KEEP, timeout)


def refresh(session: Session, profile: Profile, timeout: float = 10) -> list[dict[str, Any]]:
    """Read every wanted feed into the cache, keep the last good posts on failure, forget unused feeds."""
    rows = {row.source: row for row in session.scalars(select(FeedCacheRow))}
    keep: set[str] = set()
    for _link, source in wanted(profile):
        keep.add(source.key)
        row = rows.get(source.key)
        if row is None:
            row = FeedCacheRow(source=source.key, platform=source.platform, items=[], error="")
            session.add(row)
        try:
            row.items = read(source, timeout)
            row.fetched_at = utc_now()
            row.error = ""
        except ConnectionError as exc:
            row.error = str(exc)[:300]
    for key, row in rows.items():
        if key not in keep:
            session.delete(row)
    session.commit()
    return status(session, profile)


def status(session: Session, profile: Profile) -> list[dict[str, Any]]:
    """Every profile link: whether it shows posts, where they come from, and how the last read went."""
    rows = {row.source: row for row in session.scalars(select(FeedCacheRow))}
    found = []
    for link in profile.links:
        source = source_for(link)
        row = rows.get(source.key) if source and link.feed else None
        found.append({
            "label": link.label, "url": link.url, "platform": social.platform(link.url).name,
            "feed": link.feed, "supported": source is not None,
            "source": source.feed if source else "", "reason": "" if source else why_not(link),
            "fetched_at": row.fetched_at if row else None, "error": row.error if row else "",
            "count": len(row.items) if row else 0,
        })
    return found


def public_view(session: Session, profile: Profile, per: int = 3) -> list[dict[str, Any]]:
    """What the home page shows: each feed with cached posts, newest ``per`` posts each."""
    rows = {row.source: row for row in session.scalars(select(FeedCacheRow))}
    found = []
    for link, source in wanted(profile):
        row = rows.get(source.key)
        if row and row.items:
            found.append({"platform": source.platform, "name": source.name, "label": link.label or source.name,
                          "url": link.url, "items": row.items[:per]})
    return found
