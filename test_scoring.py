"""Tests for the core policy: weights, anti-hype cap, and ranking."""

from __future__ import annotations

from sode.contracts import SubScores
from sode.scoring import WeightProfile, apply_anti_hype_cap, weighted_total


def test_weights_sum_to_one():
    WeightProfile().validate()  # raises if not 1.0


def test_weighted_total_matches_spec_weights():
    sub = SubScores(
        scientific_novelty=1.0,
        citation_reach_potential=1.0,
        evidence_strength=1.0,
        computational_testability=1.0,
        biological_significance=1.0,
        cost_efficiency=1.0,
    )
    # all sub-scores = 1 => weighted total = sum of weights = 1.0
    assert abs(weighted_total(sub, WeightProfile()) - 1.0) < 1e-9


def test_anti_hype_cap_fires_on_low_novelty():
    prof = WeightProfile()
    # high reach, but novelty below threshold -> must be capped
    sub = SubScores(scientific_novelty=0.10, citation_reach_potential=1.0,
                    evidence_strength=0.9)
    raw = weighted_total(sub, prof)
    total, reason = apply_anti_hype_cap(sub, raw, prof)
    assert reason is not None
    assert total <= prof.hype_cap_total
    assert total < raw


def test_anti_hype_cap_fires_on_weak_evidence():
    prof = WeightProfile()
    sub = SubScores(scientific_novelty=0.9, citation_reach_potential=1.0,
                    evidence_strength=0.05)
    total, reason = apply_anti_hype_cap(sub, weighted_total(sub, prof), prof)
    assert reason is not None
    assert total <= prof.hype_cap_total


def test_strong_candidate_not_capped():
    prof = WeightProfile()
    sub = SubScores(scientific_novelty=0.8, citation_reach_potential=0.6,
                    evidence_strength=0.7, computational_testability=0.6,
                    biological_significance=0.5, cost_efficiency=0.5)
    raw = weighted_total(sub, prof)
    total, reason = apply_anti_hype_cap(sub, raw, prof)
    assert reason is None
    assert total == raw
