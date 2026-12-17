"""Post one JSON body to a webhook with the standard library; raises on anything but a 2xx answer.

``Rejected`` (a 4xx such as 401 or 422) means the body or token is wrong and retrying won't help; any other
``ConnectionError`` (5xx, 408, 429, timeouts, refused connections) is worth retrying.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any


class Rejected(ConnectionError):
    """The webhook refused the body for good (a 4xx other than 408 or 429): sending it again won't help."""

    def __init__(self, status: int, message: str):
        """Keep the HTTP status."""
        super().__init__(message)
        self.status = status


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
        message = f"webhook answered {exc.code}: {detail}"
        if 400 <= exc.code < 500 and exc.code not in (408, 429):
            raise Rejected(exc.code, message) from exc
        raise ConnectionError(message) from exc
    try:
        found = json.loads(raw) if raw else {}
    except ValueError:
        return {}
    return found if isinstance(found, dict) else {}
