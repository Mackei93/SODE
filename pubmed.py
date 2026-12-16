"""PubMed connector -- real implementation via NCBI E-utilities.

Host ``eutils.ncbi.nlm.nih.gov`` is reachable from this environment. PubMed does
not return citation counts (use Europe PMC for those), but it is an excellent,
authoritative second source and honors date-bounded search for backtesting.

Be a good citizen: NCBI allows ~3 requests/sec without a key (more with
``NCBI_API_KEY``). This connector batches esummary and throttles.
"""

from __future__ import annotations

import os
import time
from datetime import date, datetime
from typing import Optional

from ..contracts import Work
from ..provenance import stamp
from . import http

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"


def _common_params() -> dict[str, str]:
    p = {"tool": "SODE", "email": os.environ.get("SODE_CONTACT", "")}
    key = os.environ.get("NCBI_API_KEY")
    if key:
        p["api_key"] = key
    return {k: v for k, v in p.items() if v}


def _parse_pubdate(s: str | None) -> tuple[Optional[int], Optional[date]]:
    if not s:
        return None, None
    # esummary pubdate looks like "2015 Jun 12", "2015 Jun", or "2015"
    for fmt in ("%Y %b %d", "%Y %b", "%Y"):
        try:
            d = datetime.strptime(s[:len(datetime.now().strftime(fmt)) + 4].strip(), fmt).date()
            return d.year, d
        except ValueError:
            continue
    try:
        return int(s[:4]), None
    except ValueError:
        return None, None


class PubMedConnector:
    def __init__(self, cutoff_date: Optional[date] = None, timeout: float = 45.0,
                 min_interval_s: float = 0.4):
        self.cutoff_date = cutoff_date
        self.timeout = timeout
        self.min_interval_s = min_interval_s
        self._last = 0.0

    def _throttle(self) -> None:
        wait = self.min_interval_s - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.monotonic()

    def search_ids(self, query: str, *, limit: int = 100,
                   cutoff: Optional[date] = None) -> list[str]:
        cutoff = cutoff or self.cutoff_date
        params = {"db": "pubmed", "term": query, "retmax": limit,
                  "retmode": "json", **_common_params()}
        if cutoff:
            params.update({"datetype": "pdat", "mindate": "1800/01/01",
                           "maxdate": cutoff.strftime("%Y/%m/%d")})
        self._throttle()
        data, _ = http.get_json(f"{EUTILS}/esearch.fcgi", params, timeout=self.timeout)
        return (data.get("esearchresult", {}) or {}).get("idlist", []) or []

    def summaries(self, pmids: list[str], query: str = "") -> list[Work]:
        works: list[Work] = []
        for i in range(0, len(pmids), 200):
            batch = pmids[i:i + 200]
            params = {"db": "pubmed", "id": ",".join(batch), "retmode": "json",
                      **_common_params()}
            self._throttle()
            data, _ = http.get_json(f"{EUTILS}/esummary.fcgi", params, timeout=self.timeout)
            result = data.get("result", {}) or {}
            for pmid in result.get("uids", []):
                rec = result.get(pmid, {})
                year, pdate = _parse_pubdate(rec.get("pubdate"))
                doi = ""
                for aid in rec.get("articleids", []):
                    if aid.get("idtype") == "doi":
                        doi = aid.get("value", "")
                prov = stamp(actor="pubmed", source=f"PMID:{pmid}", query=query,
                             payload=str(rec), notes="NCBI esummary record")
                works.append(Work(
                    source_db="pubmed", id=pmid, pmid=pmid, doi=doi or None,
                    title=(rec.get("title") or "").rstrip("."),
                    year=year, pub_date=pdate, cited_by_count=None,
                    venue=rec.get("fulljournalname") or rec.get("source"),
                    provenance=[prov],
                ))
        return works

    def search(self, query: str, *, limit: int = 100,
               cutoff: Optional[date] = None) -> list[Work]:
        ids = self.search_ids(query, limit=limit, cutoff=cutoff)
        return self.summaries(ids, query=query)
