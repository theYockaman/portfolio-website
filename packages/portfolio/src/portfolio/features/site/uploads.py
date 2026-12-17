"""Uploaded files on disk, in ``var/uploads``: images and PDFs only, checked by their first bytes.

SVG and HTML are refused: served from the site's own address they could run scripts. Stored names are generated
(``<safe-stem>-<random>.<ext>``), so an upload can never overwrite another or escape the folder.
"""

from __future__ import annotations

import re
import secrets
from pathlib import Path

# Type -> (extension, how the file starts)
TYPES: dict[str, tuple[str, tuple[bytes, ...]]] = {
    "image/png": ("png", (b"\x89PNG\r\n\x1a\n",)),
    "image/jpeg": ("jpg", (b"\xff\xd8\xff",)),
    "image/gif": ("gif", (b"GIF87a", b"GIF89a")),
    "image/webp": ("webp", (b"RIFF",)),
    "application/pdf": ("pdf", (b"%PDF-",)),
}
NAME = re.compile(r"^[a-z0-9][a-z0-9-]*\.(png|jpg|gif|webp|pdf)$")


def sniff(data: bytes) -> str | None:
    """The content type ``data`` really is, or None when it isn't an allowed one."""
    for content_type, (_ext, starts) in TYPES.items():
        if any(data.startswith(start) for start in starts):
            if content_type == "image/webp" and data[8:12] != b"WEBP":
                continue
            return content_type
    return None


def stem(original: str) -> str:
    """A safe, short file-name stem from the uploader's file name."""
    base = Path(original).stem.lower()
    base = re.sub(r"[^a-z0-9]+", "-", base).strip("-")[:40]
    return base or "file"


def store(folder: Path, original: str, data: bytes, max_bytes: int) -> tuple[str, str]:
    """Write ``data`` into ``folder``; returns (stored name, content type). ValueError when it's refused."""
    if not data:
        raise ValueError("the file is empty")
    if len(data) > max_bytes:
        raise ValueError(f"the file is over {max_bytes // (1024 * 1024)} MB")
    content_type = sniff(data)
    if content_type is None:
        raise ValueError("only PNG, JPEG, GIF, WebP images and PDF files can be uploaded")
    extension = TYPES[content_type][0]
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{stem(original)}-{secrets.token_hex(4)}.{extension}"
    partial = folder / f".{name}.partial"
    partial.write_bytes(data)
    partial.replace(folder / name)
    return name, content_type


def path_for(folder: Path, name: str) -> Path | None:
    """The file for a stored ``name``, or None when the name isn't one we'd generate or it's gone."""
    if not NAME.match(name):
        return None
    path = folder / name
    return path if path.is_file() else None


def remove(folder: Path, name: str) -> None:
    """Delete a stored file, if it's there."""
    path = path_for(folder, name)
    if path is not None:
        path.unlink()
