"""SODE agent role 12: DatasetHunter.

Finds real public datasets that can test the hypothesis.

Role contract (spec section 5)
  Mission : Match required variables to accessible public cohorts.
  Inputs  : a hypothesis + its named variables
  Outputs : DatasetMatch list with accession IDs, n, variables, access terms
  How     : catalog search; variable matching; independence for replication
  Sources : GEO, GTEx, TCGA/cBioPortal, GWAS Catalog, PRIDE, MetaboLights, SRA/ENA, UK Biobank, dbGaP
  Guard   : datasets must be real and resolvable; no invented accessions; record licence/consent

This is a scaffold stub: it returns an empty, valid result so the pipeline
runs end-to-end. Replace ``run`` with the real implementation.
"""

from __future__ import annotations

from ..contracts import AgentContext, AgentResult
from .base import BaseAgent


class DatasetHunter(BaseAgent):
    role = "dataset_hunter"
    summary = "Finds real public datasets that can test the hypothesis."

    def run(self, ctx: AgentContext) -> AgentResult:
        # TODO: implement. For now, produce nothing (honest empty result).
        return self._empty()
