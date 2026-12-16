"""iCite connector (stub).

Covers: NIH Relative Citation Ratio (RCR), field-normalized, open

Scaffold note: ``_fetch`` raises NotImplementedError on purpose, so no agent
can accidentally consume fabricated results. Wire the real HTTP call here and
make sure it honors ``self._within_firewall(pub_date)`` for backtesting.
"""

from __future__ import annotations

from typing import Any

from .base import BaseConnector


class ICiteConnector(BaseConnector):
    #: default base URL for this source
    DEFAULT_BASE_URL = "https://icite.od.nih.gov/api"

    def _fetch(self, query: str, **params: Any) -> Any:
        raise NotImplementedError(
            "iCite connector is a stub. Implement the HTTP call and apply "
            "the temporal firewall before returning records."
        )
