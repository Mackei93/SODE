"""Minimal HTTP helper shared by connectors.

Standard library only (``urllib``) so the scaffold keeps zero runtime
dependencies. It wires in the environment's HTTPS proxy and CA bundle, adds a
polite User-Agent, retries transient failures, and returns parsed JSON plus the
raw bytes (so callers can hash them for provenance).

Swap this for ``httpx`` + ``tenacity`` (see pyproject ``connectors`` extra) if
you want connection pooling and richer retry policies later.
"""

from __future__ import annotations

import json
import os
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

_USER_AGENT = "SODE/2.0 (+scientific-orphan-discovery; research tool)"


def _build_opener() -> urllib.request.OpenerDirector:
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    ca = (os.environ.get("REQUESTS_CA_BUNDLE")
          or os.environ.get("SSL_CERT_FILE")
          or "/root/.ccr/ca-bundle.crt")
    try:
        ctx = ssl.create_default_context(cafile=ca if os.path.exists(ca) else None)
    except Exception:
        ctx = ssl.create_default_context()
    handlers: list[urllib.request.BaseHandler] = [urllib.request.HTTPSHandler(context=ctx)]
    if proxy:
        handlers.append(urllib.request.ProxyHandler({"https": proxy, "http": proxy}))
    return urllib.request.build_opener(*handlers)


_OPENER = _build_opener()


class HttpError(RuntimeError):
    def __init__(self, status: int, url: str, body: str = ""):
        super().__init__(f"HTTP {status} for {url}: {body[:200]}")
        self.status = status
        self.url = url


def get(url: str, params: dict[str, Any] | None = None, *,
        headers: dict[str, str] | None = None, timeout: float = 45.0,
        retries: int = 5, backoff: float = 2.5) -> tuple[bytes, str]:
    """GET a URL. Returns (raw_bytes, final_url). Retries transient errors."""
    if params:
        url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    hdrs = {"User-Agent": _USER_AGENT, "Accept": "application/json"}
    if headers:
        hdrs.update(headers)

    last_exc: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=hdrs)
            with _OPENER.open(req, timeout=timeout) as resp:
                return resp.read(), resp.geturl()
        except urllib.error.HTTPError as e:
            # 4xx (except 429) are not worth retrying
            if e.code not in (429, 500, 502, 503, 504):
                raise HttpError(e.code, url, e.read().decode("utf-8", "replace")) from e
            last_exc = e
        except (urllib.error.URLError, TimeoutError, ssl.SSLError) as e:
            last_exc = e
        time.sleep(backoff * (attempt + 1))
    raise HttpError(0, url, f"exhausted retries: {last_exc}")


def get_json(url: str, params: dict[str, Any] | None = None, **kw: Any) -> tuple[Any, bytes]:
    """GET and parse JSON. Returns (parsed, raw_bytes)."""
    raw, _ = get(url, params, **kw)
    return json.loads(raw.decode("utf-8", "replace")), raw
