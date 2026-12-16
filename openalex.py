"""OpenAlex connector (stub).

Covers: works, citations, concepts, venues (open, no key; set mailto for the polite pool)

Scaffold note: ``_fetch`` raises NotImplementedError on purpose, so no agent
can accidentally consume fabricated results. Wire the real HTTP call here and
make sure it honors ``self._within_firewall(pub_date)`` for backtesting.
"""

from __future__ import annotations

from typing import Any

from .base import BaseConnector


class OpenAlexConnector(BaseConnector):
    #: default base URL for this source
    DEFAULT_BASE_URL = "https://api.openalex.org"

    def _fetch(self, query: str, **params: Any) -> Any:
        raise NotImplementedError(
            "OpenAlex connector is a stub. Implement the HTTP call and apply "
            "the temporal firewall before returning records."
        )
