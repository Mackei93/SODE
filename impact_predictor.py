"""SODE agent role 14: ImpactPredictor.

Measured bibliometric context + a clearly-labeled speculative reach range.

Role contract (spec section 5)
  Mission : Attach measured impact context and a ranged, labeled projection.
  Inputs  : validated candidate + bibliometric context
  Outputs : BibliometricIndicator list (measured) + ImpactProjection (speculative, separated)
  How     : uses the bibliometric module; projections are scenario ranges
  Sources : the bibliometric module
  Guard   : NEVER fabricates predicted citation counts; measured and projected stay separate

This is a scaffold stub: it returns an empty, valid result so the pipeline
runs end-to-end. Replace ``run`` with the real implementation.
"""

from __future__ import annotations

from ..contracts import AgentContext, AgentResult
from .base import BaseAgent


class ImpactPredictor(BaseAgent):
    role = "impact_predictor"
    summary = "Measured bibliometric context + a clearly-labeled speculative reach range."

    def run(self, ctx: AgentContext) -> AgentResult:
        # TODO: implement. For now, produce nothing (honest empty result).
        return self._empty()
