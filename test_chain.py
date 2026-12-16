"""Offline tests for the reasoning/audit chain (no network)."""

from __future__ import annotations

from typing import Optional

from sode.contracts import (Hypothesis, NoveltyAudit, Strategy, Work)
from sode.agents.novelty_auditor import assess_novelty, novelty_from_hits
from sode.agents.citation_auditor import audit_citations
from sode.agents.scientific_critic import critique_hypothesis


class FakeSource:
    def __init__(self, hits: int, works: Optional[list[Work]] = None):
        self._hits = hits
        self._works = works or []

    def count(self, query: str, *, cutoff=None) -> int:
        return self._hits

    def search(self, query: str, *, limit: int = 100, cutoff=None) -> list[Work]:
        return self._works[:limit]


class FakeResolver:
    def __init__(self, table: dict[str, Optional[Work]]):
        self.table = table

    def resolve(self, ref: str, *, cutoff=None) -> Optional[Work]:
        return self.table.get(ref)


def _w(pmid: str, retracted=False) -> Work:
    return Work(source_db="t", id=pmid, title="t", pmid=pmid, retracted=retracted)


# -- novelty ---------------------------------------------------------------- #
def test_novelty_from_hits_monotonic():
    assert novelty_from_hits(0) == 1.0
    assert novelty_from_hits(10) > novelty_from_hits(1000) > novelty_from_hits(100000)


def test_assess_novelty_zero_hits_is_unverified_not_novel():
    audit = assess_novelty("weird query", FakeSource(0))
    assert audit.verdict == "unverified"   # honesty: 0 hits != automatically novel


def test_assess_novelty_heavily_studied_is_known():
    audit = assess_novelty("cancer", FakeSource(500000, [_w("1"), _w("2")]))
    assert audit.verdict == "known"
    assert audit.novelty_score < 0.35
    assert audit.closest_prior_art == ["PMID:1", "PMID:2"]


# -- citations -------------------------------------------------------------- #
def test_audit_citations_flags_broken_and_retracted():
    resolver = FakeResolver({
        "PMID:1": _w("1"),
        "PMID:2": _w("2", retracted=True),
        "PMID:3": None,
    })
    audit = audit_citations(["PMID:1", "PMID:2", "PMID:3"], resolver)
    assert audit.refs_checked == 3
    assert audit.retracted == ["PMID:2"]
    assert audit.broken == ["PMID:3"]
    assert not audit.passed


def test_audit_citations_all_good_passes():
    resolver = FakeResolver({"PMID:1": _w("1"), "PMID:2": _w("2")})
    assert audit_citations(["PMID:1", "PMID:2"], resolver).passed


# -- critic ----------------------------------------------------------------- #
def test_critic_flags_template_with_max_severity():
    h = Hypothesis(id="H", statement="s", strategy=Strategy.BOTTOM_UP,
                   variables={"is_template": True})
    crit = critique_hypothesis(h)
    assert crit.max_severity == 5
    assert any(i.category == "formulation" and i.severity == 5 for i in crit.items)


def test_critic_flags_known_and_retracted():
    from sode.contracts import CitationAudit
    h = Hypothesis(id="H", statement="s", strategy=Strategy.BOTTOM_UP)
    h.novelty = NoveltyAudit(verdict="known", novelty_score=0.1)
    h.citation_audit = CitationAudit(refs_checked=1, retracted=["PMID:9"])
    cats = {i.category for i in critique_hypothesis(h).items}
    assert "novelty" in cats and "citation" in cats
