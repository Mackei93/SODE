"""SODE agent role 9: Novelty Auditor -- REAL IMPLEMENTATION.

Decides how novel a hypothesis is by measuring how much prior art already
exists for its key terms, using live literature counts (spec agent 9).

Role contract (spec section 5)
  Mission : decide novelty vs prior art; never let hype rescue low novelty.
  Inputs  : a hypothesis with variables['search_terms'] (or its statement).
  Outputs : NoveltyAudit (score, closest prior art, differentiation) per hyp.
  How     : prior-art VOLUME via Europe PMC hitCount + a few closest papers.
  Sources : Europe PMC.
  Guard   : keyword overlap is a PROXY for semantic duplication, not proof --
            a near-zero count may mean 'niche/new' OR 'badly phrased query'.

The scoring module reads ``NoveltyAudit.novelty_score`` directly, so this is
where the 25%-weighted novelty criterion actually comes from.
"""

from __future__ import annotations

import math
from datetime import date
from typing import Optional, Protocol

from ..contracts import AgentContext, AgentResult, NoveltyAudit, Work
from .base import BaseAgent


class _LitSource(Protocol):
    def count(self, query: str, *, cutoff: Optional[date] = None) -> int: ...
    def search(self, query: str, *, limit: int = 100,
               cutoff: Optional[date] = None) -> list[Work]: ...


def novelty_from_hits(hits: int) -> float:
    """Map prior-art volume to a 0..1 novelty proxy.

    hits=0 -> 1.0 (nothing found), 10 -> ~0.75, 100 -> ~0.5, 1000 -> ~0.25,
    10000+ -> ~0. Deliberately gentle; novelty is one input, not a verdict.
    """
    return max(0.0, min(1.0, 1.0 - math.log10(1 + hits) / 4.0))


def assess_novelty(search_terms: str, source: _LitSource, *,
                   cutoff: Optional[date] = None, n_closest: int = 3) -> NoveltyAudit:
    hits = source.count(search_terms, cutoff=cutoff)
    closest = source.search(search_terms, limit=n_closest, cutoff=cutoff)
    score = novelty_from_hits(hits)
    if hits == 0:
        verdict, diff = "unverified", "no prior art matched -- check the query is well-formed, not just 'novel'"
    elif score >= 0.6:
        verdict, diff = "novel", f"only ~{hits} prior-art records for these terms"
    elif score >= 0.35:
        verdict, diff = "incremental", f"~{hits} related records -- partial overlap with prior art"
    else:
        verdict, diff = "known", f"~{hits} prior-art records -- heavily studied already"
    return NoveltyAudit(
        verdict=verdict,
        novelty_score=round(score, 4),
        closest_prior_art=[w.best_id() for w in closest],
        differentiation=diff,
    )


class NoveltyAuditor(BaseAgent):
    role = "novelty_auditor"
    summary = "Checks whether the hypothesis is genuinely new (live prior-art volume)."

    def run(self, ctx: AgentContext) -> AgentResult:
        hyps = ctx.blackboard.get("hypotheses", [])
        if not hyps:
            return self._empty("no hypotheses to audit")
        from ..connectors import EuropePMCConnector
        source = EuropePMCConnector(cutoff_date=ctx.cutoff_date)

        calls = 0
        for h in hyps:
            terms = h.variables.get("search_terms") or h.statement
            try:
                h.novelty = assess_novelty(terms, source, cutoff=ctx.cutoff_date)
            except Exception as e:
                return AgentResult(role=self.role, ok=False,
                                   notes=f"novelty audit failed after {calls} calls: {e}")
            calls += 2
        return AgentResult(role=self.role, ok=True,
                           produced={"audited": len(hyps)},
                           notes=f"novelty-audited {len(hyps)} hypothesis(es)",
                           api_calls=calls)
