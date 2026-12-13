"""Shared JSON-over-HTTPS POST with retries for the Anthropic and OpenAI adapters (urllib only, no dependencies).

Every adapter takes an optional `transport` callable with the signature of `post_json` minus the retry settings, so
tests can replace the network with a fake. Secrets are redacted from error text.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Callable

from .providers import ApiKeyError, ProviderError

TRANSIENT = (429, 500, 502, 503, 504, 529)  # 529 is Anthropic's "overloaded"


def post_json(url: str, headers: dict, body: dict, *, timeout: float = 900, retries: int = 3, deadline: float | None = None,
              label: str = "", secret: str = "", auth_message: str = "") -> dict:
    """POST `body` as JSON and return the parsed reply. HTTP 401 raises ApiKeyError(auth_message). Transient errors
    (429, 5xx, 529, network) are retried with backoff; with a deadline (time.time() value) each attempt's timeout is capped
    to the time left (at least 60 s) and no retry starts past it."""
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", **headers})
    last = ""
    for attempt in range(retries + 1):
        t = timeout if deadline is None else max(60, min(timeout, deadline - time.time()))
        try:
            with urllib.request.urlopen(req, timeout=t) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}: {e.read().decode(errors='replace')[:1500]}"
            if e.code == 401 or "authentication_error" in last:
                raise ApiKeyError(auth_message or "the API key was rejected") from None
            if e.code not in TRANSIENT:
                break
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last = f"network error: {e}"
        if deadline is not None and time.time() + 2 * 2**attempt >= deadline:
            last += " (wall-clock deadline reached, not retrying)"
            break
        time.sleep(2 * 2**attempt)
    if secret:
        last = last.replace(secret, "***")
    raise ProviderError(f"{label}: {last}")


Transport = Callable[..., dict]
