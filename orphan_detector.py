"""SODE agent role 4: Orphan Detector -- FIRST REAL IMPLEMENTATION.

Bottom-up core: find findings that are structurally overlooked -- old enough to
have accrued citations, yet cited far below their cohort (spec agent 4).

Role contract (spec section 5)
  Mission : detect orphan candidates (quantified, not a hunch).
  Inputs  : a topic query (ctx.params['orphan_query']) + optional cutoff.
  Outputs : ranked OrphanCandidate list on ctx.blackboard['orphans'].
  How     : fetch works (Europe PMC, with measured citation counts), then
            compute an age-normalized citation-scarcity metric per cohort.
  Sources : Europe PMC (citedByCount); PubMed as cross-check.
  Guard   : 'overlooked' is quantified via cohort percentile; citation counts
            are MEASURED (never fabricated). This is a v0 heuristic -- low
            citations are a proxy for 'overlooked', not proof of importance.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Optional

from ..contracts import AgentContext, AgentResult, Work
from .base import BaseAgent


@dataclass
class OrphanCandidate:
    work: Work
    cites: int
    age_years: int
    cites_per_year: float
    percentile: float        # position in cohort (0 = most isolated)
    orphan_score: float      # higher = more overlooked-yet-mature

    def summary(self) -> str:
        w = self.work
        return (f"[{self.orphan_score:.3f}] {w.best_id():<16} "
                f"cites={self.cites:<4} age={self.age_years}y "
                f"cpy={self.cites_per_year:.2f} pct={self.percentile:.0f}  "
                f"{(w.title or '')[:70]}")


#: publication-type keywords that mark a record as non-research ephemera
_NON_RESEARCH = (
    "abstract", "editorial", "news", "comment", "congress", "erratum",
    "letter", "retraction", "biography", "historical", "meeting", "corrected",
    "newspaper", "bibliography", "directory",
)


def _is_research(work: Work, require_abstract: bool) -> bool:
    """Heuristic filter to keep original research and drop ephemera."""
    for t in work.pub_types:
        if any(k in t.lower() for k in _NON_RESEARCH):
            return False
    if require_abstract and work.has_abstract is False:
        return False  # explicitly abstract-less => editorial/news; None (unknown) is kept
    return True


def _percentile_of(value: float, sorted_vals: list[float]) -> float:
    """Percent of cohort strictly below `value` (0..100)."""
    if not sorted_vals:
        return 0.0
    below = sum(1 for v in sorted_vals if v < value)
    return 100.0 * below / len(sorted_vals)


def detect_orphans(
    works: list[Work],
    *,
    as_of_year: Optional[int] = None,
    min_age_years: int = 5,
    max_age_years: int = 30,
    bottom_percentile: float = 10.0,
    max_candidates: int = 25,
    require_abstract: bool = True,
) -> list[OrphanCandidate]:
    """Pure, offline-testable orphan scoring over a set of works.

    A work is eligible if it has a year and a measured citation count and is at
    least ``min_age_years`` old (younger papers have not had time to be cited).
    An eligible work is an orphan candidate if its age-normalized citation rate
    sits in the bottom ``bottom_percentile`` of the cohort (zero-citation works
    always qualify). Candidates are ranked by an interpretable orphan score:

        scarcity = 1 / (1 + cites_per_year)      # ~1 when uncited
        maturity = min(age / 15, 1)              # older => should be cited by now
        orphan_score = scarcity * maturity
    """
    as_of_year = as_of_year or date.today().year

    eligible: list[tuple[Work, int, int, float]] = []
    for w in works:
        if w.year is None or w.cited_by_count is None:
            continue
        if not (w.title or "").strip():
            continue  # skip records with no title (indexing artifacts)
        if not _is_research(w, require_abstract):
            continue  # drop meeting abstracts, editorials, news, errata, ...
        age = as_of_year - w.year
        # too young: no time to be cited; too old: citation graph under-covers it
        if age < min_age_years or age > max_age_years:
            continue
        cpy = w.cited_by_count / age if age > 0 else float(w.cited_by_count)
        eligible.append((w, w.cited_by_count, age, cpy))

    if not eligible:
        return []

    cpy_sorted = sorted(c for *_, c in eligible)
    import math
    idx = max(0, min(len(cpy_sorted) - 1, int(math.ceil(bottom_percentile / 100 * len(cpy_sorted)) - 1)))
    threshold = cpy_sorted[idx]

    candidates: list[OrphanCandidate] = []
    for w, cites, age, cpy in eligible:
        if cpy > threshold and cites > 0:
            continue  # not in the bottom tail
        scarcity = 1.0 / (1.0 + cpy)
        maturity = min(age / 15.0, 1.0)
        candidates.append(OrphanCandidate(
            work=w, cites=cites, age_years=age, cites_per_year=round(cpy, 3),
            percentile=round(_percentile_of(cpy, cpy_sorted), 1),
            orphan_score=round(scarcity * maturity, 4),
        ))

    candidates.sort(key=lambda c: c.orphan_score, reverse=True)
    return candidates[:max_candidates]


class OrphanDetector(BaseAgent):
    role = "orphan_detector"
    summary = "Bottom-up core: finds under-cited / isolated / un-followed findings."

    def run(self, ctx: AgentContext) -> AgentResult:
        query = ctx.params.get("orphan_query")
        if not query:
            # No seed topic configured -> honest no-op (keeps `run` offline).
            return self._empty("no orphan_query configured; skipped (offline)")

        from ..connectors import EuropePMCConnector
        limit = int(ctx.params.get("orphan_limit", 150))
        min_age = int(ctx.params.get("orphan_min_age", 5))

        max_age = int(ctx.params.get("orphan_max_age", 30))
        conn = EuropePMCConnector(cutoff_date=ctx.cutoff_date)
        try:
            works = conn.search(query, limit=limit, cutoff=ctx.cutoff_date)
        except Exception as e:
            return AgentResult(role=self.role, ok=False,
                               notes=f"literature fetch failed: {e}")
        candidates = detect_orphans(works, min_age_years=min_age, max_age_years=max_age)

        ctx.blackboard.setdefault("works", []).extend(works)
        ctx.blackboard.setdefault("orphans", []).extend(candidates)

        prov = [p for w in works for p in w.provenance]
        return AgentResult(
            role=self.role, ok=True,
            produced={"works": len(works), "orphan_candidates": len(candidates)},
            notes=f"query={query!r}: fetched {len(works)} works, "
                  f"{len(candidates)} orphan candidates",
            provenance=prov[:5], api_calls=1,
        )
