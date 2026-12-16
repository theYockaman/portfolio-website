"""Post one JSON body to a webhook with the standard library; raises on anything but a 2xx answer."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any


def request(url: str, body: dict[str, Any], token: str | None = None) -> urllib.request.Request:
    """The HTTP request: ``POST url`` with ``body`` as JSON and ``Authorization: Bearer token`` when given."""
    if not url.lower().startswith(("http://", "https://")):
        raise ValueError("a webhook URL starts with http:// or https://")
    headers = {"Content-Type": "application/json", "User-Agent": "portfolio-website"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")


def post(url: str, body: dict[str, Any], token: str | None = None, timeout: float = 5) -> dict[str, Any]:
    """Send it and return the JSON answer (``{}`` when there is none). Raises on failure (the caller retries)."""
    try:
        with urllib.request.urlopen(request(url, body, token), timeout=timeout) as answer:  # noqa: S310
            raw = answer.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read()[:300].decode("utf-8", "replace")
        raise ConnectionError(f"webhook answered {exc.code}: {detail}") from exc
    try:
        found = json.loads(raw) if raw else {}
    except ValueError:
        return {}
    return found if isinstance(found, dict) else {}
