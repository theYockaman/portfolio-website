"""Read public data from GitHub's REST and GraphQL APIs with the standard library.

``rest`` works without a token (60 requests an hour per address); ``graphql`` needs one. Both raise
``ConnectionError`` on any failure, with GitHub's message; the caller decides about retries.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

API = "https://api.github.com"


def headers(token: str | None) -> dict[str, str]:
    """GitHub's recommended headers, plus the token when there is one."""
    found = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
             "User-Agent": "portfolio-website"}
    if token:
        found["Authorization"] = f"Bearer {token}"
    return found


def send(request: urllib.request.Request, timeout: float) -> Any:
    """The JSON answer to ``request``; ConnectionError on any failure."""
    try:
        with urllib.request.urlopen(request, timeout=timeout) as answer:  # noqa: S310 - fixed https endpoint
            return json.loads(answer.read())
    except urllib.error.HTTPError as exc:
        detail = exc.read()[:300].decode("utf-8", "replace")
        raise ConnectionError(f"GitHub answered {exc.code}: {detail}") from exc
    except (OSError, ValueError) as exc:
        raise ConnectionError(f"couldn't reach GitHub: {exc}") from exc


def rest(path: str, token: str | None = None, timeout: float = 10) -> Any:
    """``GET https://api.github.com<path>``."""
    return send(urllib.request.Request(API + path, headers=headers(token)), timeout)


def graphql(query: str, variables: dict[str, Any], token: str, timeout: float = 10) -> dict[str, Any]:
    """Run a GraphQL query (a token is required); returns ``data``."""
    body = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    request = urllib.request.Request(API + "/graphql", data=body, method="POST",
                                     headers={**headers(token), "Content-Type": "application/json"})
    answer = send(request, timeout)
    if answer.get("errors"):
        raise ConnectionError(f"GitHub: {answer['errors'][0].get('message', 'query failed')}")
    return answer.get("data") or {}
