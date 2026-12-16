"""Europe PMC connector -- real implementation.

Europe PMC (https://www.ebi.ac.uk/europepmc) is open, needs no API key, and
crucially returns a MEASURED ``citedByCount`` per article, which the Orphan
Detector needs. Host ``www.ebi.ac.uk`` is reachable from this environment.

Temporal firewall (spec 9.4): when ``to_date`` is given, the cutoff is pushed
into the query (``FIRST_PDATE:[... TO cutoff]``) AND re-checked on each record,
so no post-cutoff evidence leaks into a backtest.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from ..contracts import Work
from ..provenance import stamp
from . import http

SEARCH_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
PAGE_MAX = 1000


def _parse_date(s: str | None) -> Optional[date]:
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%Y-%m", "%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def _to_work(rec: dict, query: str) -> Work:
    pub_date = _parse_date(rec.get("firstPublicationDate"))
    year = None
    if rec.get("pubYear"):
        try:
            year = int(rec["pubYear"])
        except (TypeError, ValueError):
            year = None
    cites = rec.get("citedByCount")
    jinfo = rec.get("journalInfo", {}) or {}
    venue = (jinfo.get("journal", {}) or {}).get("title") or rec.get("bookOrReportDetails", {}).get("publisher")
    src = rec.get("source", "MED")
    nat_id = rec.get("id", "")
    pub_types = [str(t) for t in ((rec.get("pubTypeList", {}) or {}).get("pubType", []) or [])]
    has_abstract = bool(rec.get("abstractText")) or rec.get("hasAbstract") == "Y"
    cc_types = [str((c or {}).get("type", "")).lower()
                for c in ((rec.get("commentCorrectionList", {}) or {}).get("commentCorrection", []) or [])]
    retracted = (any("retract" in t.lower() for t in pub_types)
                 or any("retraction in" in t for t in cc_types))
    prov = stamp(
        actor="europepmc",
        source=f"europepmc:{src}/{nat_id}",
        query=query,
        payload=str(rec),
        notes=f"Europe PMC core record (source={src})",
    )
    return Work(
        source_db="europepmc",
        id=f"{src}/{nat_id}",
        title=(rec.get("title") or "").rstrip("."),
        pmid=rec.get("pmid"),
        doi=rec.get("doi"),
        year=year,
        pub_date=pub_date,
        cited_by_count=int(cites) if isinstance(cites, int) or (isinstance(cites, str) and cites.isdigit()) else None,
        venue=venue,
        is_open_access=(rec.get("isOpenAccess") == "Y"),
        record_source=src,
        pub_types=pub_types,
        has_abstract=has_abstract,
        retracted=retracted,
        provenance=[prov],
    )


class EuropePMCConnector:
    """Search Europe PMC and return typed Work records with citation counts."""

    def __init__(self, cutoff_date: Optional[date] = None, timeout: float = 45.0,
                 peer_reviewed_only: bool = True):
        self.cutoff_date = cutoff_date
        self.timeout = timeout
        #: restrict to MEDLINE peer-reviewed articles (excludes preprints/theses,
        #: which have systematically undercounted citations -> false orphans)
        self.peer_reviewed_only = peer_reviewed_only

    def _build_query(self, query: str, cutoff: Optional[date]) -> str:
        q = f"({query})"
        if self.peer_reviewed_only:
            q += " AND (SRC:MED)"       # unquoted: works with text AND EXT_ID queries
        if cutoff:
            q += f" AND (FIRST_PDATE:[1800-01-01 TO {cutoff.isoformat()}])"
        return q

    def count(self, query: str, *, cutoff: Optional[date] = None) -> int:
        """Total number of matching records (prior-art volume) -- one cheap call."""
        cutoff = cutoff or self.cutoff_date
        data, _ = http.get_json(
            SEARCH_URL,
            {"query": self._build_query(query, cutoff), "format": "json",
             "resultType": "idlist", "pageSize": 1},
            timeout=self.timeout,
        )
        try:
            return int(data.get("hitCount", 0))
        except (TypeError, ValueError):
            return 0

    def resolve(self, ref: str, *, cutoff: Optional[date] = None) -> Optional[Work]:
        """Resolve a single PMID or DOI to a Work (for citation auditing)."""
        ref = ref.strip()
        if ref.lower().startswith("pmid:"):
            ref = ref[5:]
        if ref.isdigit():
            field_query = f"EXT_ID:{ref} AND SRC:MED"
        else:
            doi = ref[4:] if ref.lower().startswith("doi:") else ref
            field_query = f'DOI:"{doi}"'
        prev = self.peer_reviewed_only
        self.peer_reviewed_only = False      # resolve exactly what was asked
        try:
            hits = self.search(field_query, limit=1, cutoff=cutoff)
        finally:
            self.peer_reviewed_only = prev
        return hits[0] if hits else None

    def search(self, query: str, *, limit: int = 100,
               cutoff: Optional[date] = None) -> list[Work]:
        cutoff = cutoff or self.cutoff_date
        q = self._build_query(query, cutoff)

        works: list[Work] = []
        cursor = "*"
        while len(works) < limit:
            page_size = min(PAGE_MAX, limit - len(works))
            data, _ = http.get_json(
                SEARCH_URL,
                {
                    "query": q,
                    "format": "json",
                    "resultType": "core",
                    "pageSize": page_size,
                    "cursorMark": cursor,
                    "sort": "P_PDATE_D asc",   # oldest first -> good for orphan hunting
                },
                timeout=self.timeout,
            )
            results = (data.get("resultList", {}) or {}).get("result", []) or []
            if not results:
                break
            for rec in results:
                w = _to_work(rec, query)
                # firewall safety net: drop anything after the cutoff
                if cutoff and w.pub_date and w.pub_date > cutoff:
                    continue
                works.append(w)
            next_cursor = data.get("nextCursorMark")
            if not next_cursor or next_cursor == cursor:
                break
            cursor = next_cursor
        return works[:limit]
