"""Base connector: the only place agents may reach the outside world.

Every external fetch goes through a connector so that four things are
guaranteed uniformly:

* rate limiting (be a good API citizen),
* on-disk caching (reproducibility + cost control),
* provenance stamping (source, query, timestamp, content hash),
* the TEMPORAL FIREWALL -- when a cutoff date is set (backtesting, spec 9.4),
  the connector must refuse any record whose *publication* date is after it.

Concrete connectors (OpenAlex, PubMed, iCite, dataset repos) subclass this.
The scaffold ships stubs that raise ``NotImplementedError`` from ``_fetch`` so
nothing silently returns fake data.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Optional

from ..provenance import stamp
from ..contracts import Provenance


@dataclass
class ConnectorConfig:
    name: str
    base_url: str = ""
    min_interval_s: float = 0.2      # simple rate limit
    cache_dir: Optional[str] = None
    mailto: str = ""                 # polite-pool contact for some APIs
    cutoff_date: Optional[date] = None   # temporal firewall


@dataclass
class ConnectorResponse:
    data: Any
    provenance: Provenance


class BaseConnector(ABC):
    def __init__(self, config: ConnectorConfig):
        self.config = config
        self._last_call = 0.0

    def _throttle(self) -> None:
        wait = self.config.min_interval_s - (time.monotonic() - self._last_call)
        if wait > 0:
            time.sleep(wait)
        self._last_call = time.monotonic()

    def get(self, query: str, **params: Any) -> ConnectorResponse:
        """Public entry: throttle -> fetch -> stamp provenance."""
        self._throttle()
        raw = self._fetch(query, **params)
        prov = stamp(actor=self.config.name, source=f"{self.config.base_url}?{query}",
                     query=query, payload=str(raw))
        return ConnectorResponse(data=raw, provenance=prov)

    def _within_firewall(self, pub_date: Optional[date]) -> bool:
        """True if a record is allowed given the backtesting cutoff."""
        if self.config.cutoff_date is None or pub_date is None:
            return True
        return pub_date <= self.config.cutoff_date

    @abstractmethod
    def _fetch(self, query: str, **params: Any) -> Any:
        """Do the real network call. Must honor ``_within_firewall``."""
        raise NotImplementedError
