"""SODE agent role 5: ContradictionHunter.

Finds genuine contradictions between results as discovery fuel.

Role contract (spec section 5)
  Mission : Surface unresolved disagreements with their conditions.
  Inputs  : claim set on a topic
  Outputs : contradiction pairs/sets with conflicting evidence
  How     : claim normalization + stance detection; separate scope from true conflict
  Sources : claims store, full texts
  Guard   : both sides sourced; no manufactured conflicts; context preserved

This is a scaffold stub: it returns an empty, valid result so the pipeline
runs end-to-end. Replace ``run`` with the real implementation.
"""

from __future__ import annotations

from ..contracts import AgentContext, AgentResult
from .base import BaseAgent


class ContradictionHunter(BaseAgent):
    role = "contradiction_hunter"
    summary = "Finds genuine contradictions between results as discovery fuel."

    def run(self, ctx: AgentContext) -> AgentResult:
        # TODO: implement. For now, produce nothing (honest empty result).
        return self._empty()
