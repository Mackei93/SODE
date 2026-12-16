"""Discovery ranking (spec section 7): gate-then-weight + anti-hype cap.

This is the one module with fully-implemented logic in the scaffold, because
it encodes the core policy of the whole system:

1. Integrity gates are a HARD filter applied first (handled in gates.py).
2. Survivors get a weighted sum of six 0..1 sub-scores.
3. The ANTI-HYPE CAP: if novelty or evidence is below threshold, the score is
   capped no matter how high "reach potential" is. Fashionable is never enough.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .contracts import Discovery, Score, SubScores
from .gates import Gate, run_gates
from .contracts import AgentContext


@dataclass
class WeightProfile:
    """The initial v2 weight profile (spec 7.2). Values must sum to 1.0."""

    name: str = "initial-v2"
    weights: dict[str, float] = field(default_factory=lambda: {
        "scientific_novelty": 0.25,
        "citation_reach_potential": 0.25,
        "evidence_strength": 0.20,
        "computational_testability": 0.15,
        "biological_significance": 0.10,
        "cost_efficiency": 0.05,
    })
    # Anti-hype caps (spec 7.4): below these, reach cannot rescue the score.
    min_novelty: float = 0.35
    min_evidence_strength: float = 0.30
    # The capped total a hype-only candidate is limited to.
    hype_cap_total: float = 0.40

    def validate(self) -> None:
        total = sum(self.weights.values())
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f"weights must sum to 1.0, got {total}")


def weighted_total(sub: SubScores, profile: WeightProfile) -> float:
    w = profile.weights
    d = sub.as_dict()
    return sum(d[k] * w[k] for k in w)


def apply_anti_hype_cap(sub: SubScores, total: float, profile: WeightProfile
                        ) -> tuple[float, str | None]:
    """Cap the total when novelty or evidence is too weak (spec 7.4)."""
    if sub.scientific_novelty < profile.min_novelty:
        return min(total, profile.hype_cap_total), (
            f"novelty {sub.scientific_novelty:.2f} < {profile.min_novelty}"
        )
    if sub.evidence_strength < profile.min_evidence_strength:
        return min(total, profile.hype_cap_total), (
            f"evidence {sub.evidence_strength:.2f} < {profile.min_evidence_strength}"
        )
    return total, None


def score_discovery(discovery: Discovery, ctx: AgentContext, profile: WeightProfile,
                    gates: list[Gate] | None = None) -> Score:
    """Full gate-then-weight scoring for one discovery."""
    profile.validate()
    passed, failures = run_gates(discovery, ctx, gates)

    sub = _subscores_for(discovery)
    raw_total = weighted_total(sub, profile)
    total, capped_reason = apply_anti_hype_cap(sub, raw_total, profile)

    if not passed:
        # Gate failures zero the effective total: a dropped candidate is dropped.
        total = 0.0

    return Score(
        subscores=sub,
        total=round(total, 4),
        gates_passed=passed,
        capped_reason=capped_reason,
        gate_failures=failures,
    )


def rank(discoveries: list[Discovery]) -> list[Discovery]:
    """Sort surviving discoveries. Ties: evidence, then novelty, then cost."""
    survivors = [d for d in discoveries if d.score and d.score.gates_passed and d.score.total > 0]

    def key(d: Discovery):
        s = d.score
        assert s is not None
        return (
            s.total,
            s.subscores.evidence_strength,
            s.subscores.scientific_novelty,
            s.subscores.cost_efficiency,
        )

    survivors.sort(key=key, reverse=True)
    for i, d in enumerate(survivors, start=1):
        d.rank = i
    return survivors


def _subscores_for(discovery: Discovery) -> SubScores:
    """Read sub-scores the auditors already computed onto the hypothesis.

    In the scaffold, agents leave their sub-scores on the hypothesis object
    (or on the blackboard). If an auditor has not run, that criterion stays 0.
    Real implementations replace this with the documented per-criterion rubric.
    """
    h = discovery.hypothesis
    novelty = h.novelty.novelty_score if h.novelty else 0.0

    # evidence strength: crude proxy = resolvable sources + reproduced validation
    n_sources = sum(1 for p in h.all_provenance() if p.is_resolvable())
    evidence = min(1.0, 0.15 * n_sources) if n_sources else 0.0
    if h.validation and h.validation.reproduced:
        evidence = min(1.0, evidence + 0.4)
    if h.critique and h.critique.max_severity >= 4:
        evidence *= 0.5  # unaddressed severe objection caps evidence

    testability = 0.0
    if h.datasets:
        testability = min(1.0, 0.25 * sum(1 for d in h.datasets if d.resolvable))

    reach = 0.0
    if h.bibliometrics:
        # measured momentum only; projections never feed the score as fact
        reach = min(1.0, 0.1 * len(h.bibliometrics))

    return SubScores(
        scientific_novelty=round(novelty, 4),
        citation_reach_potential=round(reach, 4),
        evidence_strength=round(evidence, 4),
        computational_testability=round(testability, 4),
        biological_significance=round(float(discovery.hypothesis.variables.get("bio_sig", 0.0)), 4),
        cost_efficiency=round(float(discovery.hypothesis.variables.get("cost_eff", 0.0)), 4),
    )
