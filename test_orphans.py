"""Offline tests for the orphan-detection metric (no network)."""

from __future__ import annotations

from datetime import date

from sode.contracts import Work
from sode.agents.orphan_detector import detect_orphans


def _w(wid: str, year: int, cites: int) -> Work:
    return Work(source_db="test", id=wid, title=f"work {wid}", pmid=wid,
                year=year, pub_date=date(year, 1, 1), cited_by_count=cites)


def test_young_papers_are_excluded():
    # A 1-year-old paper has not had time to be cited -> never an orphan.
    works = [_w("young", 2025, 0)]
    assert detect_orphans(works, as_of_year=2026, min_age_years=5) == []


def test_old_uncited_paper_is_flagged_and_ranks_high():
    works = [
        _w("star", 2005, 400),     # highly cited, not an orphan
        _w("mid", 2005, 60),
        _w("orphan", 2005, 0),     # old and uncited -> top orphan
    ]
    cands = detect_orphans(works, as_of_year=2026, min_age_years=5, bottom_percentile=40)
    ids = [c.work.id for c in cands]
    assert "orphan" in ids
    assert cands[0].work.id == "orphan"          # highest orphan score
    assert "star" not in ids                      # well-cited paper excluded


def test_missing_citation_count_is_skipped():
    w = Work(source_db="test", id="x", title="x", year=2000, cited_by_count=None)
    assert detect_orphans([w], as_of_year=2026) == []


def test_orphan_score_monotonic_in_scarcity_and_age():
    older_uncited = _w("a", 2000, 0)
    newer_uncited = _w("b", 2018, 0)
    cands = {c.work.id: c for c in detect_orphans(
        [older_uncited, newer_uncited], as_of_year=2026, min_age_years=5, bottom_percentile=100)}
    # same (zero) citations, but the older paper is "more overdue" -> higher score
    assert cands["a"].orphan_score > cands["b"].orphan_score
