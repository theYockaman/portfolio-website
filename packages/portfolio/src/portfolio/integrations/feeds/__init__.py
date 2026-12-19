"""Read public posts: RSS 2.0 and Atom feeds, and Bluesky's public API, with the standard library.

Nothing here signs in. ``rss(url)`` reads any public feed (a DEV, Medium, Hashnode or Substack blog, a Mastodon
profile's ``.rss``, a YouTube channel's feed); ``bluesky(handle)`` reads a profile's public posts from
``public.api.bsky.app``, which needs no account. Both return plain-text items and raise ``ConnectionError`` on any
failure; the caller keeps the last good items.

Feeds are untrusted: answers are capped at ``MAX_BYTES``, a document with a DOCTYPE (where entity tricks live) is
refused, HTML in titles and summaries is reduced to text, and only http(s) links are kept.
"""

from __future__ import annotations

import html
import json
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET  # noqa: S405 - DOCTYPEs are refused before parsing, see parse()
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from typing import Any

MAX_BYTES = 2_000_000
AGENT = "portfolio-website (+https://github.com/theYockaman/portfolio-website)"
BLUESKY = "https://public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed"
ATOM = "{http://www.w3.org/2005/Atom}"
MEDIA = "{http://search.yahoo.com/mrss/}"
SUMMARY_CHARS = 280
TITLE_CHARS = 200


def get(url: str, timeout: float = 10, accept: str = "*/*") -> bytes:
    """The body at an https ``url``, at most ``MAX_BYTES``; ConnectionError on any failure."""
    if not url.lower().startswith("https://"):
        raise ConnectionError("only https feeds are read")
    request = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": accept})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as answer:  # noqa: S310 - https checked above
            body = answer.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise ConnectionError(f"the feed answered {exc.code}") from exc
    except (OSError, ValueError) as exc:
        raise ConnectionError(f"couldn't reach the feed: {exc}") from exc
    if len(body) > MAX_BYTES:
        raise ConnectionError("the feed is too large")
    return body


class _Text(HTMLParser):
    """Collects the text of an HTML fragment, leaving out scripts and styles."""

    SKIP = frozenset({"script", "style"})

    def __init__(self) -> None:
        """Start empty."""
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skipping = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Start leaving out a script's or style's content."""
        if tag in self.SKIP:
            self.skipping += 1

    def handle_endtag(self, tag: str) -> None:
        """Stop leaving it out."""
        if tag in self.SKIP and self.skipping:
            self.skipping -= 1

    def handle_data(self, data: str) -> None:
        """Keep text, drop tags."""
        if not self.skipping:
            self.parts.append(data)


def text(fragment: str, limit: int = SUMMARY_CHARS) -> str:
    """An HTML fragment as one line of plain text, at most ``limit`` characters."""
    reader = _Text()
    try:
        reader.feed(html.unescape(fragment or "") if "&lt;" in (fragment or "") else fragment or "")
        reader.close()
    except Exception:  # noqa: BLE001 - malformed HTML: fall back to the raw text
        reader.parts = [fragment or ""]
    flat = re.sub(r"\s+", " ", "".join(reader.parts)).strip()
    return flat if len(flat) <= limit else flat[: limit - 1].rstrip() + "…"


def safe_link(url: str) -> str:
    """``url`` if it's http(s), else empty."""
    url = (url or "").strip()
    return url if urllib.parse.urlsplit(url).scheme in {"http", "https"} else ""


def iso(stamp: str) -> str:
    """An RSS (RFC 822) or Atom (ISO 8601) time as ISO 8601; empty when it can't be read."""
    stamp = (stamp or "").strip()
    if not stamp:
        return ""
    try:
        return parsedate_to_datetime(stamp).isoformat()
    except (TypeError, ValueError, IndexError):
        pass
    return stamp if re.match(r"^\d{4}-\d{2}-\d{2}", stamp) else ""


def item(title: str, url: str, published: str, summary: str, image: str = "") -> dict[str, str]:
    """One post as the site keeps it."""
    return {"title": text(title, TITLE_CHARS), "url": safe_link(url), "published": iso(published),
            "summary": text(summary), "image": safe_link(image) if image.startswith("https://") else ""}


def parse(document: bytes, limit: int = 10) -> list[dict[str, str]]:
    """The newest ``limit`` items of an RSS 2.0 or Atom document; ValueError when it's neither."""
    head = document[:4096].lower()
    if b"<!doctype" in head or b"<!entity" in document.lower():
        raise ValueError("feeds with a DOCTYPE aren't read")
    try:
        root = ET.fromstring(document)  # noqa: S314 - no DOCTYPE, so no entities; size capped in get()
    except ET.ParseError as exc:
        raise ValueError(f"not a feed: {exc}") from exc
    found: list[dict[str, str]] = []
    if root.tag == f"{ATOM}feed":
        for entry in root.findall(f"{ATOM}entry")[:limit]:
            link = next((a.get("href", "") for a in entry.findall(f"{ATOM}link")
                         if a.get("rel", "alternate") == "alternate"), "")
            summary = entry.findtext(f"{ATOM}summary") or entry.findtext(f"{ATOM}content") or ""
            group = entry.find(f"{MEDIA}group")
            if group is not None and not summary:
                summary = group.findtext(f"{MEDIA}description") or ""
            thumb = group.find(f"{MEDIA}thumbnail") if group is not None else None
            found.append(item(entry.findtext(f"{ATOM}title") or "", link,
                              entry.findtext(f"{ATOM}published") or entry.findtext(f"{ATOM}updated") or "",
                              summary, thumb.get("url", "") if thumb is not None else ""))
        return [f for f in found if f["url"]]
    channel = root.find("channel")
    if root.tag != "rss" or channel is None:
        raise ValueError("not an RSS or Atom feed")
    for entry in channel.findall("item")[:limit]:
        description = entry.findtext("description") or ""
        title = entry.findtext("title") or text(description, 80)    # Mastodon posts have no title
        found.append(item(title, entry.findtext("link") or "", entry.findtext("pubDate") or "", description))
    return [f for f in found if f["url"]]


def rss(url: str, limit: int = 10, timeout: float = 10) -> list[dict[str, str]]:
    """The newest posts in the RSS or Atom feed at ``url``; ConnectionError on any failure."""
    body = get(url, timeout, "application/rss+xml, application/atom+xml, application/xml;q=0.9, */*;q=0.5")
    try:
        return parse(body, limit)
    except ValueError as exc:
        raise ConnectionError(str(exc)) from exc


def bluesky(handle: str, limit: int = 10, timeout: float = 10) -> list[dict[str, str]]:
    """A Bluesky profile's newest public posts (no replies or reposts); ConnectionError on any failure."""
    query = urllib.parse.urlencode({"actor": handle, "limit": limit, "filter": "posts_no_replies"})
    try:
        answer = json.loads(get(f"{BLUESKY}?{query}", timeout, "application/json"))
    except ValueError as exc:
        raise ConnectionError(f"Bluesky sent something that isn't JSON: {exc}") from exc
    found: list[dict[str, str]] = []
    for entry in answer.get("feed") or []:
        post: dict[str, Any] = entry.get("post") or {}
        if entry.get("reason") or not post.get("uri"):
            continue                                            # a repost
        author = (post.get("author") or {}).get("handle") or handle
        key = str(post["uri"]).rsplit("/", 1)[-1]
        record = post.get("record") or {}
        words = str(record.get("text") or "")
        found.append(item(text(words, 80), f"https://bsky.app/profile/{urllib.parse.quote(author)}/post/{key}",
                          str(record.get("createdAt") or ""), words))
    return found
