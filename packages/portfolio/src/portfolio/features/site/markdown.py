"""A small, safe Markdown subset for project write-ups and posts. Standard library only.

Supported: ``#``-``####`` headings, paragraphs, ``-``/``*`` and ``1.`` lists, ``>`` quotes, fenced code blocks,
``**bold**``, ``*italic*``, ```code```, ``[text](url)`` and ``{{fill: ...}}`` placeholders. Everything is escaped
first, so raw HTML in the source shows as text; links keep only http(s), mailto and site-relative addresses.
"""

from __future__ import annotations

import html
import re

LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
BOLD = re.compile(r"\*\*(.+?)\*\*")
ITALIC = re.compile(r"(?<![*\w])\*(?!\s)(.+?)(?<!\s)\*(?![*\w])")
CODE = re.compile(r"`([^`]+)`")
FILL = re.compile(r"\{\{\s*fill:\s*(.*?)\s*\}\}", re.S)
SAFE = re.compile(r"^(https?://|mailto:|/|#)", re.I)
HEADING = re.compile(r"^(#{1,4})\s+(.*)$")
BULLET = re.compile(r"^\s*[-*]\s+(.*)$")
NUMBERED = re.compile(r"^\s*\d+[.)]\s+(.*)$")


def inline(text: str) -> str:
    """Escape ``text`` and apply inline formatting."""
    codes: list[str] = []

    def keep_code(match: re.Match[str]) -> str:
        """Set code spans aside so nothing inside them is formatted."""
        codes.append(f"<code>{match.group(1)}</code>")
        return f"\x00{len(codes) - 1}\x00"

    out = html.escape(text, quote=True)
    out = CODE.sub(keep_code, out)
    out = FILL.sub(lambda m: f'<mark class="fill" title="Placeholder: fill this in">{m.group(1)}</mark>', out)

    def link(match: re.Match[str]) -> str:
        """A link with a safe address, else just its text."""
        label, url = match.group(1), html.unescape(match.group(2))
        if not SAFE.match(url):
            return label
        external = url.lower().startswith("http")
        rel = ' rel="noopener noreferrer"' if external else ""
        return f'<a href="{html.escape(url, quote=True)}"{rel}>{label}</a>'

    out = LINK.sub(link, out)
    out = BOLD.sub(r"<strong>\1</strong>", out)
    out = ITALIC.sub(r"<em>\1</em>", out)
    return re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], out)


def render(source: str, *, heading_offset: int = 1) -> str:
    """``source`` Markdown as HTML. Headings shift down by ``heading_offset`` (so ``#`` becomes ``h2``)."""
    lines = source.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    paragraph: list[str] = []
    items: list[str] = []
    list_tag = ""
    quote: list[str] = []
    index = 0

    def flush() -> None:
        """Close any open paragraph, list or quote."""
        nonlocal list_tag
        if paragraph:
            out.append(f"<p>{inline(' '.join(paragraph))}</p>")
            paragraph.clear()
        if items:
            out.append(f"<{list_tag}>" + "".join(f"<li>{inline(i)}</li>" for i in items) + f"</{list_tag}>")
            items.clear()
            list_tag = ""
        if quote:
            out.append(f"<blockquote><p>{inline(' '.join(quote))}</p></blockquote>")
            quote.clear()

    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if stripped.startswith("```"):
            flush()
            code: list[str] = []
            index += 1
            while index < len(lines) and not lines[index].strip().startswith("```"):
                code.append(lines[index])
                index += 1
            out.append(f"<pre><code>{html.escape(chr(10).join(code))}</code></pre>")
        elif not stripped:
            flush()
        elif heading := HEADING.match(stripped):
            flush()
            level = min(len(heading.group(1)) + heading_offset, 6)
            out.append(f"<h{level}>{inline(heading.group(2))}</h{level}>")
        elif (bullet := BULLET.match(line)) or (numbered := NUMBERED.match(line)):
            tag = "ul" if bullet else "ol"
            if paragraph or quote or (items and list_tag != tag):
                flush()
            list_tag = tag
            items.append((bullet or numbered).group(1))  # type: ignore[union-attr]
        elif stripped.startswith(">"):
            if paragraph or items:
                flush()
            quote.append(stripped.lstrip(">").strip())
        elif items and line.startswith((" ", "\t")):
            items[-1] += " " + stripped
        else:
            if items or quote:
                flush()
            paragraph.append(stripped)
        index += 1
    flush()
    return "\n".join(out)


LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")


def _sentence(line: str) -> str:
    """A list item as a sentence of its own, so items do not run together."""
    item = LIST_ITEM.match(line)
    if not item:
        return line
    text = line[item.end() :].strip()
    return text if not text or text[-1] in ".!?:;" else text + "."


def plain(source: str, limit: int = 160) -> str:
    """``source`` without Markdown, cut to ``limit`` characters (for meta descriptions)."""
    text = "\n".join(_sentence(line) for line in source.splitlines())
    text = FILL.sub(r"\1", text)
    text = LINK.sub(r"\1", text)
    text = re.sub(r"[*`#>]", "", text)
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rsplit(" ", 1)[0] + "…"
