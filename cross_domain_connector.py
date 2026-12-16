"""SODE agent role 6: CrossDomainConnector.

Builds concrete bridges across disciplines (not just species).

Role contract (spec section 5)
  Mission : Link findings across domains via shared mechanisms/measurements.
  Inputs  : orphan/frontier claims across domains
  Outputs : cross-disciplinary links with the concrete shared mechanism
  How     : embedding bridging + structured mechanism matching over the domain registry
  Sources : multi-domain embeddings, ontologies (MeSH, GO)
  Guard   : state the shared mechanism; reject superficial keyword overlaps

This is a scaffold stub: it returns an empty, valid result so the pipeline
runs end-to-end. Replace ``run`` with the real implementation.
"""

from __future__ import annotations

from ..contracts import AgentContext, AgentResult
from .base import BaseAgent


class CrossDomainConnector(BaseAgent):
    role = "cross_domain_connector"
    summary = "Builds concrete bridges across disciplines (not just species)."

    def run(self, ctx: AgentContext) -> AgentResult:
        # TODO: implement. For now, produce nothing (honest empty result).
        return self._empty()
