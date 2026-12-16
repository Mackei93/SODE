"""SODE agent role 2: HistoricalLiteratureHunter.

Mines old / low-visibility literature for overlooked findings.

Role contract (spec section 5)
  Mission : Recover overlooked historical findings relevant to a modern question.
  Inputs  : a problem area or orphan claim; historical date ranges
  Outputs : candidate overlooked historical findings with sources
  How     : deep retrieval across back-files; citation archaeology
  Sources : PubMed/MEDLINE back-files, archives, OpenAlex
  Guard   : verify at full-text/abstract level; flag paywalled/unverifiable, never guess content

This is a scaffold stub: it returns an empty, valid result so the pipeline
runs end-to-end. Replace ``run`` with the real implementation.
"""

from __future__ import annotations

from ..contracts import AgentContext, AgentResult
from .base import BaseAgent


class HistoricalLiteratureHunter(BaseAgent):
    role = "historical_literature_hunter"
    summary = "Mines old / low-visibility literature for overlooked findings."

    def run(self, ctx: AgentContext) -> AgentResult:
        # TODO: implement. For now, produce nothing (honest empty result).
        return self._empty()
