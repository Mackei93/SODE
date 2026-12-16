"""End-to-end orchestrator tests: honest zero, and the demo path."""

from __future__ import annotations

from sode.orchestrator import ResearchDirector


def test_plain_run_returns_honest_zero():
    """With only stubs wired in, a normal cycle produces no discoveries."""
    result = ResearchDirector().run_cycle(demo=False)
    assert result.is_zero
    assert result.zero_reason
    # all 15 configured agents ran
    assert len(result.agent_results) == 15


def test_demo_run_produces_ranked_discoveries():
    """Demo fixtures exercise gate-then-weight + ranking."""
    result = ResearchDirector().run_cycle(demo=True)
    assert not result.is_zero
    ids = [d.hypothesis.id for d in result.discoveries]
    # the strong synthetic candidate must outrank / survive over the hype-only one
    assert "DEMO-STRONG" in ids
    top = result.discoveries[0]
    assert top.hypothesis.id == "DEMO-STRONG"
    assert top.rank == 1
    assert top.score is not None and top.score.gates_passed


def test_demo_hype_candidate_is_capped_or_dropped():
    result = ResearchDirector().run_cycle(demo=True)
    strong = next(d for d in result.discoveries if d.hypothesis.id == "DEMO-STRONG")
    hype = next((d for d in result.discoveries if d.hypothesis.id == "DEMO-HYPE"), None)
    if hype is not None:
        # if it survived, the anti-hype cap must have limited it below the strong one
        assert hype.score.total < strong.score.total
