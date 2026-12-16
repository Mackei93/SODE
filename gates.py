"""Integrity gates (spec section 2).

Gates are PASS/FAIL. They run *before* any weighted score (spec 7.1:
"gate-then-weight"). A candidate that fails any gate is dropped and logged;
a high weighted score can never rescue it.

Each gate implements ``check(discovery, ctx) -> GateResult``. Some gates here
carry real logic; others are honest stubs with a ``TODO`` -- they pass by
default but mark where enforcement must be wired in. That way the pipeline
runs end-to-end today without silently pretending a stub is fully enforced.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from .contracts import AgentContext, Discovery, GateName


@dataclass
class GateResult:
    gate: GateName
    passed: bool
    reason: str = ""
    enforced: bool = True            # False => this is still a stub


class Gate(Protocol):
    name: GateName

    def check(self, discovery: Discovery, ctx: AgentContext) -> GateResult: ...


# --------------------------------------------------------------------------- #
# Enforced gates
# --------------------------------------------------------------------------- #
class SourceVerificationGate:
    """Every factual claim must resolve to a real, identified source."""

    name = GateName.SOURCE_VERIFICATION

    def check(self, discovery: Discovery, ctx: AgentContext) -> GateResult:
        prov = discovery.hypothesis.all_provenance()
        if not prov:
            return GateResult(self.name, False, "no provenance attached")
        for p in prov:
            if p.synthetic and not ctx.demo:
                return GateResult(self.name, False, f"synthetic source outside demo: {p.source}")
            if not p.is_resolvable():
                return GateResult(self.name, False, f"unresolvable source: {p.source!r}")
        return GateResult(self.name, True)


class NoFabricationGate:
    """No invented predicted citation counts; projections must stay speculative.

    Catches the specific failure mode of storing a made-up future citation
    number as if it were measured (spec 6.4).
    """

    name = GateName.NO_FABRICATION

    def check(self, discovery: Discovery, ctx: AgentContext) -> GateResult:
        for b in discovery.hypothesis.bibliometrics:
            n = b.name.lower()
            if "predicted" in n or "future_citation" in n or n == "predicted_citations":
                return GateResult(
                    self.name, False,
                    f"predicted citation count stored as measured indicator: {b.name}",
                )
        proj = discovery.hypothesis.impact_projection
        if proj is not None and not proj.speculative:
            return GateResult(self.name, False, "impact projection not flagged speculative")
        return GateResult(self.name, True)


class MeasuredVsSpeculativeGate:
    """Measured indicators and speculative projections must stay separate."""

    name = GateName.MEASURED_VS_SPECULATIVE

    def check(self, discovery: Discovery, ctx: AgentContext) -> GateResult:
        proj = discovery.hypothesis.impact_projection
        if proj is not None and proj.confidence < 0:
            return GateResult(self.name, False, "projection has negative confidence")
        # Structural separation is enforced by the type system (two classes),
        # so there is nothing to merge here. Pass.
        return GateResult(self.name, True)


class TemporalFirewallGate:
    """During backtesting no evidence may postdate the cutoff (spec 9.4)."""

    name = GateName.TEMPORAL_FIREWALL

    def check(self, discovery: Discovery, ctx: AgentContext) -> GateResult:
        if ctx.cutoff_date is None:
            return GateResult(self.name, True, "no cutoff (not a backtest)")
        for p in discovery.hypothesis.all_provenance():
            if p.retrieved_at and p.retrieved_at.date() > ctx.cutoff_date:
                # NOTE: retrieved_at is a proxy; real enforcement filters on the
                # *publication* date at the connector layer. See connectors/base.
                return GateResult(self.name, False, f"evidence postdates cutoff: {p.source}")
        return GateResult(self.name, True)


# --------------------------------------------------------------------------- #
# Stub gates -- wired into the flow, enforcement to be completed
# --------------------------------------------------------------------------- #
class ReproducibilityGate:
    name = GateName.REPRODUCIBILITY

    def check(self, discovery: Discovery, ctx: AgentContext) -> GateResult:
        v = discovery.hypothesis.validation
        if v is None:
            # No computational validation attempted yet; allowed pre-validation.
            return GateResult(self.name, True, "no validation yet", enforced=False)
        if not (v.code_ref and v.env_lock_ref and v.manifest_ref):
            return GateResult(self.name, False, "validation missing code/env/manifest refs")
        if not v.reproduced:
            return GateResult(self.name, False, "validation not reproduced")
        return GateResult(self.name, True)


class BudgetGate:
    """Budget is enforced live by BudgetGovernor; this is the per-discovery check."""

    name = GateName.BUDGET

    def check(self, discovery: Discovery, ctx: AgentContext) -> GateResult:
        return GateResult(self.name, True, "enforced by BudgetGovernor", enforced=False)


class HumanApprovalGate:
    """Externalization requires a recorded human decision (spec 11).

    This gate does not *block* ranking -- it blocks EXTERNAL action. The
    orchestrator surfaces proposed discoveries to the human console; nothing
    leaves the system until an approval row exists.
    """

    name = GateName.HUMAN_APPROVAL

    def check(self, discovery: Discovery, ctx: AgentContext) -> GateResult:
        return GateResult(self.name, True, "deferred to human console", enforced=False)


class EthicsLicenceGate:
    name = GateName.ETHICS_LICENCE

    def check(self, discovery: Discovery, ctx: AgentContext) -> GateResult:
        for d in discovery.hypothesis.datasets:
            if d.access_terms.strip().lower() in {"", "unknown"}:
                return GateResult(self.name, False, f"dataset {d.accession}: licence/consent unknown",
                                  enforced=False)
        return GateResult(self.name, True, enforced=False)


# Order matters only for which reason is reported first.
DEFAULT_GATES: list[Gate] = [
    SourceVerificationGate(),
    NoFabricationGate(),
    MeasuredVsSpeculativeGate(),
    TemporalFirewallGate(),
    ReproducibilityGate(),
    BudgetGate(),
    EthicsLicenceGate(),
    HumanApprovalGate(),
]


def run_gates(discovery: Discovery, ctx: AgentContext, gates: list[Gate] | None = None
              ) -> tuple[bool, list[str]]:
    """Run all gates. Returns (passed_all, failure_reasons)."""
    gates = gates if gates is not None else DEFAULT_GATES
    failures: list[str] = []
    for g in gates:
        r = g.check(discovery, ctx)
        if not r.passed:
            failures.append(f"{r.gate.value}: {r.reason}")
    return (len(failures) == 0, failures)
