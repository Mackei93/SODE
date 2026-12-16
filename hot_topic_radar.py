"""SODE agent role 1: HotTopicRadar.

Top-down: spots which topics are accelerating (measured, not predicted).

Role contract (spec section 5)
  Mission : Surface emerging high-impact problem areas from measured bibliometric momentum.
  Inputs  : domain registry, bibliometric feeds, time window
  Outputs : ranked emerging problem areas with MEASURED momentum indicators
  How     : burst detection + field-normalized growth; flag hot AND under-exploited
  Sources : OpenAlex, Crossref, PubMed, NIH iCite
  Guard   : reports measured momentum only; 'hot' never implies true or novel

This is a scaffold stub: it returns an empty, valid result so the pipeline
runs end-to-end. Replace ``run`` with the real implementation.
"""

from __future__ import annotations

from ..contracts import AgentContext, AgentResult
from .base import BaseAgent


class HotTopicRadar(BaseAgent):
    role = "hot_topic_radar"
    summary = "Top-down: spots which topics are accelerating (measured, not predicted)."

    def run(self, ctx: AgentContext) -> AgentResult:
        # TODO: implement. For now, produce nothing (honest empty result).
        return self._empty()
