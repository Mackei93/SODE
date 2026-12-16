"""SODE agent role 15: ResearchDirector.

Orchestrator/arbiter: plans the cycle, applies gates+ranking, routes to humans, can return zero.

Role contract (spec section 5)
  Mission : Plan and run the cycle; enforce gates, budget, and human approval.
  Inputs  : everything; config; budgets
  Outputs : cycle plan, ranked discovery queue, zero-result decisions, approval dossier
  How     : configurable execution of roles; gate-then-weight; audit trail
  Sources : the whole store
  Guard   : cannot override a failed gate; cannot externalize without human approval; must be able to conclude zero

This is a scaffold stub: it returns an empty, valid result so the pipeline
runs end-to-end. Replace ``run`` with the real implementation.
"""

from __future__ import annotations

from ..contracts import AgentContext, AgentResult
from .base import BaseAgent


class ResearchDirector(BaseAgent):
    role = "research_director"
    summary = "Orchestrator/arbiter: plans the cycle, applies gates+ranking, routes to humans, can return zero."

    def run(self, ctx: AgentContext) -> AgentResult:
        # TODO: implement. For now, produce nothing (honest empty result).
        return self._empty()
