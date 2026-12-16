"""Tests for the integrity gates (spec section 2)."""

from __future__ import annotations

from datetime import date, datetime, timezone

from sode.contracts import (AgentContext, BibliometricIndicator, Claim,
                            Discovery, Hypothesis, Provenance, Strategy)
from sode.gates import (NoFabricationGate, SourceVerificationGate,
                        TemporalFirewallGate, run_gates)


def _ctx(demo=False, cutoff=None):
    return AgentContext(cycle_id="t", domains=["demo"], demo=demo, cutoff_date=cutoff)


def _hyp(**kw) -> Hypothesis:
    return Hypothesis(id="H", statement="s", strategy=Strategy.BOTTOM_UP, **kw)


def test_source_verification_rejects_missing_provenance():
    d = Discovery(hypothesis=_hyp())
    r = SourceVerificationGate().check(d, _ctx())
    assert not r.passed


def test_source_verification_rejects_synthetic_outside_demo():
    claim = Claim(text="x", provenance=[Provenance(actor="f", source="doi://demo/1", synthetic=True)])
    d = Discovery(hypothesis=_hyp(supporting_claims=[claim]))
    assert not SourceVerificationGate().check(d, _ctx(demo=False)).passed
    assert SourceVerificationGate().check(d, _ctx(demo=True)).passed


def test_no_fabrication_blocks_predicted_citation_indicator():
    h = _hyp(bibliometrics=[BibliometricIndicator("predicted_citations", 999, "made_up", None)])
    d = Discovery(hypothesis=h)
    assert not NoFabricationGate().check(d, _ctx()).passed


def test_temporal_firewall_blocks_future_evidence():
    future = Provenance(actor="f", source="doi://x", retrieved_at=datetime(2030, 1, 1, tzinfo=timezone.utc))
    claim = Claim(text="x", provenance=[future])
    d = Discovery(hypothesis=_hyp(supporting_claims=[claim]))
    r = TemporalFirewallGate().check(d, _ctx(cutoff=date(2015, 1, 1)))
    assert not r.passed


def test_run_gates_aggregates_failures():
    d = Discovery(hypothesis=_hyp())  # no provenance -> source gate fails
    ok, failures = run_gates(d, _ctx())
    assert not ok
    assert any("source_verification" in f for f in failures)
