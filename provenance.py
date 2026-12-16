"""Helpers for building immutable provenance records.

Every connector fetch and every agent claim should go through :func:`stamp`
so the record carries a timestamp and a content hash. The provenance store
is append-only -- records are created, never edited.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Optional

from .contracts import Provenance


def content_hash(payload: str | bytes) -> str:
    """Stable SHA-256 of fetched content, so a reviewer can detect drift."""
    if isinstance(payload, str):
        payload = payload.encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def stamp(
    actor: str,
    source: str,
    *,
    query: Optional[str] = None,
    payload: Optional[str | bytes] = None,
    notes: str = "",
    synthetic: bool = False,
) -> Provenance:
    """Create a provenance record for something just produced or fetched."""
    return Provenance(
        actor=actor,
        source=source,
        query=query,
        retrieved_at=datetime.now(timezone.utc),
        response_hash=content_hash(payload) if payload is not None else None,
        notes=notes,
        synthetic=synthetic,
    )
