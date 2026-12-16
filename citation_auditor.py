"""SODE agent role 10: Citation Auditor -- REAL IMPLEMENTATION.

Verifies every reference attached to a candidate actually resolves and is not
retracted (spec agent 10). A candidate with broken or retracted references is
blocked until fixed.

Role contract (spec section 5)
  Mission : guarantee citation integrity before a candidate advances.
  Inputs  : the reference ids (PMIDs/DOIs) on a hypothesis' provenance/claims.
  Outputs : CitationAudit (broken / retracted / misrepresented) per hyp.
  How     : resolve each ref via Europe PMC; check the retracted flag.
  Sources : Europe PMC (production should add a dedicated retraction database).
  Guard   : broken/retracted refs fail the audit; 'misrepresented' (ref does
            not support the claim) needs NLP/LLM and is left as a TODO.
"""

from __future__ import annotations

from datetime import date
from typing import Optional, Protocol

from ..contracts import AgentContext, AgentResult, CitationAudit, Work
from .base import BaseAgent


class _Resolver(Protocol):
    def resolve(self, ref: str, *, cutoff: Optional[date] = None) -> Optional[Work]: ...


def audit_citations(refs: list[str], resolver: _Resolver, *,
                    cutoff: Optional[date] = None) -> CitationAudit:
    # Network errors propagate to the caller (so 'unreachable' is never silently
    # reported as 'broken'); resolve() returns None only for a genuine not-found.
    audit = CitationAudit(refs_checked=len(refs))
    for ref in refs:
        work = resolver.resolve(ref, cutoff=cutoff)
        if work is None:
            audit.broken.append(ref)
        elif work.retracted:
            audit.retracted.append(ref)
    return audit


class CitationAuditor(BaseAgent):
    role = "citation_auditor"
    summary = "Verifies references resolve and are not retracted (live)."

    def run(self, ctx: AgentContext) -> AgentResult:
        hyps = ctx.blackboard.get("hypotheses", [])
        if not hyps:
            return self._empty("no hypotheses to audit")
        from ..connectors import EuropePMCConnector
        resolver = EuropePMCConnector(cutoff_date=ctx.cutoff_date)

        calls = 0
        total_refs = 0
        for h in hyps:
            refs = _collect_refs(h)
            total_refs += len(refs)
            calls += len(refs)
            try:
                h.citation_audit = audit_citations(refs, resolver, cutoff=ctx.cutoff_date)
            except Exception as e:
                return AgentResult(role=self.role, ok=False,
                                   notes=f"citation audit failed after {calls} calls: {e}")
        return AgentResult(role=self.role, ok=True,
                           produced={"refs_checked": total_refs},
                           notes=f"citation-audited {len(hyps)} hypothesis(es), {total_refs} refs",
                           api_calls=calls)


def _collect_refs(hyp) -> list[str]:
    """PMIDs/DOIs to verify, taken from the works backing the hypothesis."""
    refs: list[str] = []
    for w in hyp.variables.get("source_works", []):
        if isinstance(w, str):
            refs.append(w)
    for p in hyp.all_provenance():
        s = p.source or ""
        if s.startswith("PMID:") or s.lower().startswith("doi:"):
            refs.append(s)
    return list(dict.fromkeys(refs))
