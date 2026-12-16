"""SODE agent role 13: ComputationalScientist.

Runs the reproducible analysis on public data; enforces controls.

Role contract (spec section 5)
  Mission : Validate the hypothesis computationally with pre-registered controls.
  Inputs  : a pre-registered analysis plan + matched datasets
  Outputs : reproducible Validation (effect sizes, CIs, diagnostics, code/env/seeds/manifest)
  How     : sandboxed execution; multi-cohort replication; sensitivity analyses
  Sources : the matched datasets; pinned compute environment
  Guard   : plan fixed before outcomes; controls for confounding/MT/leakage/selection; report negatives faithfully

This is a scaffold stub: it returns an empty, valid result so the pipeline
runs end-to-end. Replace ``run`` with the real implementation.
"""

from __future__ import annotations

from ..contracts import AgentContext, AgentResult
from .base import BaseAgent


class ComputationalScientist(BaseAgent):
    role = "computational_scientist"
    summary = "Runs the reproducible analysis on public data; enforces controls."

    def run(self, ctx: AgentContext) -> AgentResult:
        # TODO: implement. For now, produce nothing (honest empty result).
        return self._empty()
