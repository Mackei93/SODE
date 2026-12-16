"""SODE agent role 11: Scientific Critic -- RULES-BASED (honest stub).

A genuine adversarial critique (spotting subtle confounders, alternative
mechanisms) needs an LLM/expert. This scaffold applies a deterministic
checklist that flags the structural risks it CAN detect, each with a severity.
The scoring module halves evidence strength when an unaddressed objection is
severity >= 4, so weak/template candidates cannot rank as strong discoveries.

Role contract (spec section 5)
  Mission : attack the candidate; it must survive the strongest objection.
  Inputs  : the hypothesis dossier (claims, novelty, citation audit, datasets).
  Outputs : Critique with CritiqueItems per hypothesis.
  Guard   : unaddressed high-severity objections cap the score. Deep semantic
            critique is a TODO (wire an LLM reviewer here).
"""

from __future__ import annotations

from ..contracts import AgentContext, AgentResult, Critique, CritiqueItem
from .base import BaseAgent


def critique_hypothesis(hyp) -> Critique:
    items: list[CritiqueItem] = []

    if hyp.variables.get("is_template"):
        items.append(CritiqueItem(
            issue="Hypothesis text is a template, not an expert/LLM-formulated claim.",
            category="formulation", severity=5))

    if hyp.novelty and hyp.novelty.verdict == "known":
        items.append(CritiqueItem(
            issue=f"Heavily studied already ({hyp.novelty.differentiation}).",
            category="novelty", severity=4))
    if hyp.novelty and hyp.novelty.verdict == "unverified":
        items.append(CritiqueItem(
            issue="No prior art matched -- query may be malformed rather than truly novel.",
            category="novelty", severity=3))

    if hyp.citation_audit and not hyp.citation_audit.passed:
        items.append(CritiqueItem(
            issue="Reference integrity failed (broken or retracted citations).",
            category="citation", severity=5))

    if len(hyp.supporting_claims) <= 1:
        items.append(CritiqueItem(
            issue="Single-source evidence; needs independent corroboration.",
            category="evidence", severity=3))

    if not hyp.datasets:
        items.append(CritiqueItem(
            issue="No public validation dataset identified yet (Dataset Hunter pending).",
            category="testability", severity=2))
    if hyp.validation is None:
        items.append(CritiqueItem(
            issue="No computational validation performed.",
            category="validation", severity=3))

    if hyp.variables.get("orphan_score", 0) > 0:
        items.append(CritiqueItem(
            issue="Low citations are a proxy for 'overlooked' -- may reflect low "
                  "impact or poor quality, not oversight.",
            category="selection-bias", severity=2))

    return Critique(items=items)


class ScientificCritic(BaseAgent):
    role = "scientific_critic"
    summary = "Adversarial reviewer: structural risks checklist (rules-based)."

    def run(self, ctx: AgentContext) -> AgentResult:
        hyps = ctx.blackboard.get("hypotheses", [])
        if not hyps:
            return self._empty("no hypotheses to critique")
        max_sev = 0
        for h in hyps:
            h.critique = critique_hypothesis(h)
            max_sev = max(max_sev, h.critique.max_severity)
        return AgentResult(role=self.role, ok=True,
                           produced={"critiqued": len(hyps)},
                           notes=f"critiqued {len(hyps)} hypothesis(es); "
                                 f"max unaddressed severity = {max_sev}")
