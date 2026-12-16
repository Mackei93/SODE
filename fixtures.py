"""Synthetic fixtures for `--demo` runs.

These exist ONLY to show the gate-then-weight machinery working end-to-end.
They are clearly marked synthetic (``Provenance.synthetic=True``) so the
SourceVerificationGate rejects them outside demo mode. They are NOT scientific
claims and must never be presented as discoveries.
"""

from __future__ import annotations

from datetime import datetime, timezone

from .contracts import (
    BibliometricIndicator, Claim, DatasetMatch, EvidenceTier, Hypothesis,
    NoveltyAudit, Provenance, Strategy, ImpactProjection,
)


def _synthetic_prov(source: str) -> Provenance:
    return Provenance(actor="fixture", source=source, synthetic=True,
                      retrieved_at=datetime.now(timezone.utc),
                      notes="SYNTHETIC demo fixture -- not a real source")


def strong_candidate() -> Hypothesis:
    """A synthetic candidate that should pass gates (in demo) and rank well."""
    claim = Claim(
        text="SYNTHETIC: placeholder observation for pipeline testing.",
        evidence_tier=EvidenceTier.PEER_REVIEWED,
        provenance=[_synthetic_prov("doi://demo/strong-1"),
                    _synthetic_prov("doi://demo/strong-2"),
                    _synthetic_prov("doi://demo/strong-3")],
    )
    h = Hypothesis(
        id="DEMO-STRONG",
        statement="SYNTHETIC DEMO hypothesis (strong) -- NOT a real scientific claim.",
        strategy=Strategy.BOTTOM_UP,
        variables={"bio_sig": 0.7, "cost_eff": 0.8},
        predicted_effect="positive association (placeholder)",
        domains=["demo"],
        supporting_claims=[claim],
        datasets=[DatasetMatch(repository="DEMO", accession="DEMO-GSE0001",
                               n=500, variables_present=["x", "y"],
                               access_terms="open (synthetic)", resolvable=True,
                               provenance=[_synthetic_prov("accession://DEMO-GSE0001")])],
        bibliometrics=[BibliometricIndicator("citation_velocity", 12.0, "demo", None),
                       BibliometricIndicator("rcr", 1.8, "demo", None)],
        novelty=NoveltyAudit(verdict="novel", novelty_score=0.72,
                             differentiation="synthetic: distinct from demo prior art"),
        impact_projection=ImpactProjection(
            scenario="base", reach_range=(100.0, 400.0), audience_range=(50.0, 200.0),
            method="synthetic scenario model", confidence=0.4, speculative=True),
    )
    return h


def hype_only_candidate() -> Hypothesis:
    """A 'fashionable but weak' candidate -- must be capped by the anti-hype rule."""
    claim = Claim(
        text="SYNTHETIC: trendy but thin observation.",
        evidence_tier=EvidenceTier.PREPRINT,
        provenance=[_synthetic_prov("doi://demo/hype-1")],
    )
    return Hypothesis(
        id="DEMO-HYPE",
        statement="SYNTHETIC DEMO hypothesis (hype-only) -- NOT a real claim.",
        strategy=Strategy.TOP_DOWN,
        variables={"bio_sig": 0.3, "cost_eff": 0.5},
        domains=["demo"],
        supporting_claims=[claim],
        bibliometrics=[BibliometricIndicator("citation_velocity", 40.0, "demo", None),
                       BibliometricIndicator("rcr", 3.0, "demo", None),
                       BibliometricIndicator("growth", 2.0, "demo", None)],
        # low novelty on purpose -> anti-hype cap should fire
        novelty=NoveltyAudit(verdict="incremental", novelty_score=0.20,
                             differentiation="synthetic: largely overlaps prior art"),
    )


def demo_hypotheses() -> list[Hypothesis]:
    return [strong_candidate(), hype_only_candidate()]
