"""Social feeds: which links have a public feed, reading RSS, Atom and Bluesky safely, and the cache."""

from __future__ import annotations

import json

import pytest
from sqlalchemy.orm import Session

from portfolio.features.site import feeds
from portfolio.features.site.service import Link, ProfileIn, SiteService
from portfolio.integrations import feeds as api

RSS = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>Ada's blog</title>
<item><title>Shipping a &lt;b&gt;thing&lt;/b&gt;</title><link>https://dev.example/ada/shipping</link>
<pubDate>Tue, 01 Dec 2026 10:00:00 +0000</pubDate>
<description>&lt;p&gt;How I &lt;script&gt;alert(1)&lt;/script&gt;shipped it.&lt;/p&gt;</description></item>
<item><title>Bad link</title><link>javascript:alert(1)</link></item>
</channel></rss>"""

MASTODON = b"""<?xml version="1.0"?><rss version="2.0"><channel>
<item><link>https://social.example/@ada/1</link><description>&lt;p&gt;Hello from the fediverse&lt;/p&gt;</description>
<pubDate>Wed, 02 Dec 2026 10:00:00 +0000</pubDate></item></channel></rss>"""

ATOM = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:media="http://search.yahoo.com/mrss/">
<entry><title>A video</title><link rel="alternate" href="https://www.youtube.com/watch?v=abcdefghijk"/>
<published>2026-12-03T10:00:00+00:00</published>
<media:group><media:description>What it shows</media:description>
<media:thumbnail url="https://i.ytimg.example/vi/abcdefghijk/hqdefault.jpg"/></media:group></entry></feed>"""

BOMB = b"""<?xml version="1.0"?><!DOCTYPE lolz [<!ENTITY lol "lol">]><rss><channel><item><title>&lol;</title>
</item></channel></rss>"""


def link(url: str, feed: bool = True, feed_url: str = "") -> Link:
    """A profile link that wants its posts shown."""
    return Link(label="", url=url, feed=feed, feed_url=feed_url)


def test_feed_addresses_come_from_the_profile_links() -> None:
    """Each platform with a public feed gets its address; LinkedIn, Instagram and X stay links."""
    cases = {
        "https://bsky.app/profile/ada.example.com": ("bluesky", "ada.example.com", "bluesky"),
        "https://social.example/@ada": ("mastodon", "https://social.example/@ada.rss", "rss"),
        "https://dev.to/ada": ("devto", "https://dev.to/feed/ada", "rss"),
        "https://medium.com/@ada": ("medium", "https://medium.com/feed/@ada", "rss"),
        "https://ada.hashnode.dev/": ("hashnode", "https://ada.hashnode.dev/rss.xml", "rss"),
        "https://ada.substack.com": ("substack", "https://ada.substack.com/feed", "rss"),
        "https://www.youtube.com/channel/UCabcdefghijklmnopqrstuv": (
            "youtube", "https://www.youtube.com/feeds/videos.xml?channel_id=UCabcdefghijklmnopqrstuv", "rss"),
    }
    for url, (platform, feed, kind) in cases.items():
        source = feeds.source_for(link(url))
        assert source is not None and (source.platform, source.feed, source.kind) == (platform, feed, kind), url
    for url in ("https://www.linkedin.com/in/ada", "https://instagram.com/ada", "https://x.com/ada",
                "https://www.youtube.com/@ada", "http://dev.to/ada"):
        assert feeds.source_for(link(url)) is None, url
    assert "no public feed" in feeds.why_not(link("https://www.linkedin.com/in/ada"))
    assert "channel" in feeds.why_not(link("https://www.youtube.com/@ada"))
    own = feeds.source_for(link("https://ada.example", feed_url="https://ada.example/rss.xml"))
    assert own is not None and own.feed == "https://ada.example/rss.xml"
    with pytest.raises(ValueError, match="https"):
        Link(label="", url="https://ada.example", feed_url="http://ada.example/rss")


def test_rss_and_atom_become_plain_text() -> None:
    """HTML is reduced to text, unsafe links are dropped, dates are ISO, YouTube thumbnails are kept."""
    items = api.parse(RSS)
    assert len(items) == 1
    assert items[0]["title"] == "Shipping a thing" and items[0]["url"] == "https://dev.example/ada/shipping"
    assert items[0]["summary"] == "How I shipped it."
    assert items[0]["published"].startswith("2026-12-01T10:00:00")
    toot = api.parse(MASTODON)[0]
    assert toot["title"] == "Hello from the fediverse"
    video = api.parse(ATOM)[0]
    assert video["title"] == "A video" and video["summary"] == "What it shows"
    assert video["image"].startswith("https://") and video["published"].startswith("2026-12-03")


def test_unsafe_or_broken_feeds_are_refused() -> None:
    """A DOCTYPE (entity tricks), plain text and an http address are all refused."""
    with pytest.raises(ValueError, match="DOCTYPE"):
        api.parse(BOMB)
    with pytest.raises(ValueError, match="not a feed"):
        api.parse(b"not xml at all")
    with pytest.raises(ConnectionError, match="https"):
        api.get("http://ada.example/feed")


def test_bluesky_posts_skip_reposts(monkeypatch: pytest.MonkeyPatch) -> None:
    """Bluesky's public API answer becomes posts with links to bsky.app; reposts are left out."""
    answer = {"feed": [
        {"post": {"uri": "at://did:plc:abc/app.bsky.feed.post/3kpost", "author": {"handle": "ada.example.com"},
                  "record": {"text": "Hello Bluesky", "createdAt": "2026-12-04T10:00:00Z"}}},
        {"post": {"uri": "at://did:plc:xyz/app.bsky.feed.post/3krepost"}, "reason": {"$type": "repost"}},
    ]}
    asked: list[str] = []

    def fake_get(url: str, timeout: float = 10, accept: str = "*/*") -> bytes:
        """Answer like Bluesky's public API, and note what was asked."""
        asked.append(url)
        return json.dumps(answer).encode()

    monkeypatch.setattr(api, "get", fake_get)
    posts = api.bluesky("ada.example.com")
    assert asked[0].startswith("https://public.api.bsky.app/") and "actor=ada.example.com" in asked[0]
    assert posts == [{"title": "Hello Bluesky", "url": "https://bsky.app/profile/ada.example.com/post/3kpost",
                      "published": "2026-12-04T10:00:00Z", "summary": "Hello Bluesky", "image": ""}]


def test_refresh_caches_and_keeps_the_last_good_posts(session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    """Pages read the cache; a failed read keeps the old posts; an unticked link's cache is forgotten."""
    site = SiteService(session)
    profile = site.save_profile(ProfileIn(name="Ada Example", links=[
        {"label": "DEV", "url": "https://dev.to/ada", "feed": True},
        {"label": "LinkedIn", "url": "https://www.linkedin.com/in/ada", "feed": True},
        {"label": "Mastodon", "url": "https://social.example/@ada", "feed": False},
    ]))
    reads: list[str] = []
    monkeypatch.setattr(api, "rss", lambda url, limit=10, timeout=10: reads.append(url) or api.parse(RSS))
    found = feeds.refresh(session, profile)
    assert reads == ["https://dev.to/feed/ada"]
    dev, linkedin, mastodon = found
    assert dev["count"] == 1 and dev["error"] == "" and dev["fetched_at"]
    assert not linkedin["supported"] and "LinkedIn" in linkedin["reason"]
    assert mastodon["supported"] and not mastodon["feed"]
    view = feeds.public_view(session, profile)
    assert [(v["platform"], v["items"][0]["title"]) for v in view] == [("devto", "Shipping a thing")]

    def down(url: str, limit: int = 10, timeout: float = 10) -> list[dict[str, str]]:
        """A feed that is down."""
        raise ConnectionError("the feed answered 503")

    monkeypatch.setattr(api, "rss", down)
    again = feeds.refresh(session, profile)[0]
    assert again["error"] == "the feed answered 503" and again["count"] == 1
    assert feeds.public_view(session, profile)[0]["items"][0]["title"] == "Shipping a thing"

    profile = site.save_profile(ProfileIn(name="Ada Example", links=[{"label": "DEV", "url": "https://dev.to/ada"}]))
    feeds.refresh(session, profile)
    assert feeds.public_view(session, profile) == []
