"""Social profiles and media: which platform a link is, its icon, and how to embed a picked video.

Profiles are plain links the admin adds (any number). Each shows as an icon with ``rel="me"`` and goes into the
JSON-LD ``sameAs`` list. Nothing here signs in anywhere or reads a feed: the only network call is ``lookup``, a
keyless oEmbed request the admin makes to fill in a picked video's or post's title.

Videos embed with the providers' own players in their privacy modes (``youtube-nocookie.com``, Vimeo's
``dnt=1``), built from the video's id, never from HTML a provider sends back.
"""

from __future__ import annotations

import html
import json
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any

from markupsafe import Markup

from portfolio.features.site.icons import EVENODD, PATHS


@dataclass(frozen=True)
class Platform:
    """A social platform: an icon key and the name screen readers hear."""

    key: str
    name: str


# Host (without "www.") -> platform. Subdomains match too (yockey.substack.com).
HOSTS: dict[str, Platform] = {
    "linkedin.com": Platform("linkedin", "LinkedIn"),
    "github.com": Platform("github", "GitHub"),
    "x.com": Platform("x", "X"),
    "twitter.com": Platform("x", "X"),
    "instagram.com": Platform("instagram", "Instagram"),
    "youtube.com": Platform("youtube", "YouTube"),
    "youtu.be": Platform("youtube", "YouTube"),
    "facebook.com": Platform("facebook", "Facebook"),
    "tiktok.com": Platform("tiktok", "TikTok"),
    "threads.net": Platform("threads", "Threads"),
    "threads.com": Platform("threads", "Threads"),
    "bsky.app": Platform("bluesky", "Bluesky"),
    "medium.com": Platform("medium", "Medium"),
    "dev.to": Platform("devto", "DEV"),
    "hashnode.dev": Platform("hashnode", "Hashnode"),
    "hashnode.com": Platform("hashnode", "Hashnode"),
    "stackoverflow.com": Platform("stackoverflow", "Stack Overflow"),
    "gitlab.com": Platform("gitlab", "GitLab"),
    "kaggle.com": Platform("kaggle", "Kaggle"),
    "huggingface.co": Platform("huggingface", "Hugging Face"),
    "leetcode.com": Platform("leetcode", "LeetCode"),
    "substack.com": Platform("substack", "Substack"),
    "dribbble.com": Platform("dribbble", "Dribbble"),
    "behance.net": Platform("behance", "Behance"),
    "reddit.com": Platform("reddit", "Reddit"),
    "twitch.tv": Platform("twitch", "Twitch"),
}
EMAIL = Platform("email", "Email")
LINK = Platform("link", "Website")
MASTODON_PATH = re.compile(r"^/@[A-Za-z0-9_]+/?$")


def host_of(url: str) -> str:
    """The URL's host in lowercase, without ``www.``."""
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    return host.removeprefix("www.").removeprefix("m.")


def platform(url: str) -> Platform:
    """Which platform ``url`` is on (a plain link icon when unknown)."""
    if url.lower().startswith("mailto:"):
        return EMAIL
    host = host_of(url)
    for known, found in HOSTS.items():
        if host == known or host.endswith("." + known):
            return found
    if MASTODON_PATH.match(urllib.parse.urlsplit(url).path):   # https://<any server>/@name
        return Platform("mastodon", "Mastodon")
    return LINK


def icon(key: str, size: int = 20) -> Markup:
    """An inline SVG icon (``currentColor``, hidden from screen readers: the link carries the name)."""
    path = PATHS.get(key, PATHS["link"])
    rule = ' fill-rule="evenodd"' if key in EVENODD else ""
    return Markup(  # noqa: S704 - the path data is ours, not user input
        f'<svg class="icon" viewBox="0 0 24 24" width="{size}" height="{size}" aria-hidden="true" '
        f'focusable="false"><path{rule} d="{path}"/></svg>')


# Embeds -----------------------------------------------------------------------------------------------------------

YOUTUBE_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


def youtube_id(url: str) -> str | None:
    """The video id in a YouTube watch, short, embed, live or youtu.be link."""
    parts = urllib.parse.urlsplit(url)
    host = host_of(url)
    candidate = ""
    if host == "youtu.be":
        candidate = parts.path.strip("/").split("/")[0]
    elif host.endswith("youtube.com") or host.endswith("youtube-nocookie.com"):
        if parts.path == "/watch":
            candidate = urllib.parse.parse_qs(parts.query).get("v", [""])[0]
        else:
            segments = parts.path.strip("/").split("/")
            if len(segments) >= 2 and segments[0] in {"shorts", "embed", "live"}:
                candidate = segments[1]
    return candidate if YOUTUBE_ID.match(candidate) else None


def vimeo_id(url: str) -> str | None:
    """The video id in a vimeo.com link."""
    if host_of(url) not in {"vimeo.com", "player.vimeo.com"}:
        return None
    match = re.search(r"/(?:video/)?(\d{5,12})(?:/|$)", urllib.parse.urlsplit(url).path)
    return match.group(1) if match else None


@dataclass(frozen=True)
class Embed:
    """A video player to show in an iframe."""

    provider: str
    src: str


def embed(url: str) -> Embed | None:
    """The privacy-mode player for a YouTube or Vimeo link; None for anything else (shown as a link card)."""
    if found := youtube_id(url):
        return Embed("YouTube", f"https://www.youtube-nocookie.com/embed/{found}")
    if found := vimeo_id(url):
        return Embed("Vimeo", f"https://player.vimeo.com/video/{found}?dnt=1")
    return None


# Keyless oEmbed: the admin's "Fill in the title" for a picked video or post. ------------------------------------

OEMBED: dict[str, str] = {
    "youtube": "https://www.youtube.com/oembed?format=json&url=",
    "vimeo": "https://vimeo.com/api/oembed.json?url=",
    "x": "https://publish.twitter.com/oembed?omit_script=1&url=",
    "bluesky": "https://embed.bsky.app/oembed?format=json&url=",
}
TAGS = re.compile(r"<[^>]+>")


def oembed_endpoint(url: str) -> str | None:
    """The keyless oEmbed address for ``url``, or None when its platform has none."""
    key = "vimeo" if vimeo_id(url) else platform(url).key
    base = OEMBED.get(key)
    return base + urllib.parse.quote(url, safe="") if base else None


def lookup(url: str, timeout: float = 5) -> dict[str, str]:
    """``{title, author, provider}`` for a video or post, from its platform's keyless oEmbed.

    Raises ValueError when the platform has no keyless oEmbed, ConnectionError when the request fails. Only
    text is kept: the provider's HTML is never stored or shown.
    """
    endpoint = oembed_endpoint(url)
    if endpoint is None:
        raise ValueError("this site has no keyless oEmbed: type the title yourself")
    request = urllib.request.Request(endpoint, headers={"User-Agent": "portfolio-website", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as answer:  # noqa: S310 - fixed https endpoints
            data: dict[str, Any] = json.loads(answer.read(200_000))
    except (OSError, ValueError) as exc:
        raise ConnectionError(f"couldn't look it up: {exc}") from exc
    title = str(data.get("title") or "")
    if not title and data.get("html"):   # posts (X, Bluesky) have no title: use the post's text
        text = html.unescape(TAGS.sub(" ", str(data["html"]).split("</p>")[0]))
        title = " ".join(text.split())[:140]
    return {"title": title, "author": str(data.get("author_name") or ""),
            "provider": str(data.get("provider_name") or "")}
