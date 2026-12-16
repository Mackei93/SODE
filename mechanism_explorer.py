"""SODE agent role 7: MechanismExplorer.

Explains WHY a connection might be true; flags the weakest link.

Role contract (spec section 5)
  Mission : Construct sourced mechanistic chains for a candidate connection.
  Inputs  : a candidate connection
  Outputs : plausible mechanistic chains, each step sourced; weakest link identified
  How     : pathway/network reasoning over curated biology knowledge
  Sources : Reactome, KEGG-like data, STRING, Open Targets, literature
  Guard   : every step cited or explicitly flagged as assumption

This is a scaffold stub: it returns an empty, valid result so the pipeline
runs end-to-end. Replace ``run`` with the real implementation.
"""

from __future__ import annotations

from ..contracts import AgentContext, AgentResult
from .base import BaseAgent


class MechanismExplorer(BaseAgent):
    role = "mechanism_explorer"
    summary = "Explains WHY a connection might be true; flags the weakest link."

    def run(self, ctx: AgentContext) -> AgentResult:
        # TODO: implement. For now, produce nothing (honest empty result).
        return self._empty()
