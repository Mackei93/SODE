"""SODE agent role 8: Hypothesis Generator -- HONEST STRUCTURED STUB.

Turns the top orphan leads into *draft* hypothesis objects so the rest of the
chain (novelty/citation audit, critique, scoring) can run on real data.

IMPORTANT HONESTY NOTE
----------------------
Genuinely novel, well-posed scientific hypotheses require semantic reasoning
(an LLM or a domain expert). This scaffold does NOT have that wired in, so it
produces clearly-labelled TEMPLATE drafts, not real scientific claims. Every
hypothesis it makes is flagged ``is_template=True``; the Scientific Critic adds
a mandatory high-severity objection for that, which caps the score. These are
scaffolding to exercise the pipeline, never discoveries.

Role contract (spec section 5)
  Mission : emit falsifiable, testable hypotheses from fused candidates.
  Inputs  : ctx.blackboard['orphans'] + the seed topic.
  Outputs : ctx.blackboard['hypotheses'] (draft templates).
  Guard   : testability enforced structurally; content is a template, not a
            vetted claim (wire an LLM/expert step here for real generation).
"""

from __future__ import annotations

from ..contracts import AgentContext, AgentResult, Claim, EvidenceTier, Hypothesis, Strategy
from .base import BaseAgent


def _hypothesis_from_orphan(cand, seed_topic: str, domains: list[str]) -> Hypothesis:
    w = cand.work
    claim = Claim(
        text=w.title or "(untitled)",
        evidence_tier=EvidenceTier.PEER_REVIEWED,
        provenance=list(w.provenance),
    )
    ref = f"PMID:{w.pmid}" if w.pmid else (f"doi:{w.doi}" if w.doi else w.best_id())
    statement = (
        f"DRAFT TEMPLATE (needs expert/LLM formulation): the under-cited finding in "
        f"\"{(w.title or '').strip()}\" ({w.best_id()}) may be relevant to "
        f"\"{seed_topic}\" and is testable on public data."
    )
    return Hypothesis(
        id=f"H-{w.pmid or w.id}",
        statement=statement,
        strategy=Strategy.BOTTOM_UP,
        variables={
            "search_terms": seed_topic,     # what the Novelty Auditor queries
            "source_works": [ref],          # what the Citation Auditor verifies
            "is_template": True,            # honesty flag -> Critic caps it
            "orphan_score": cand.orphan_score,
            "bio_sig": 0.0, "cost_eff": 0.0,
        },
        predicted_effect="(unspecified in template)",
        domains=domains or ["(from query)"],
        supporting_claims=[claim],
        provenance=list(w.provenance),
    )


class HypothesisGenerator(BaseAgent):
    role = "hypothesis_generator"
    summary = "Formalizes candidates into falsifiable, testable hypotheses (template stub)."

    def run(self, ctx: AgentContext) -> AgentResult:
        orphans = ctx.blackboard.get("orphans", [])
        if not orphans:
            return self._empty("no orphan leads to formalize")
        seed = ctx.params.get("orphan_query", "(unknown topic)")
        top_k = int(ctx.params.get("hypotheses_per_cycle", 5))

        hyps = [_hypothesis_from_orphan(c, seed, ctx.domains) for c in orphans[:top_k]]
        ctx.blackboard.setdefault("hypotheses", []).extend(hyps)
        return AgentResult(role=self.role, ok=True,
                           produced={"hypotheses": len(hyps)},
                           notes=f"generated {len(hyps)} DRAFT template hypothesis(es) "
                                 f"from top orphan leads (not vetted science)")
