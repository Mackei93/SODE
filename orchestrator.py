"""The Research Director orchestration loop (spec agent 15 / section 4).

One ``run_cycle`` call:

1. builds the shared :class:`AgentContext`,
2. runs the enabled agent roles in configured order (modular, configurable
   execution -- not daemons),
3. collects candidate hypotheses from the blackboard,
4. applies **gate-then-weight** scoring to each,
5. ranks survivors,
6. returns a :class:`CycleResult` -- which may legitimately be ZERO.

With only stubs wired in, a normal run honestly returns zero discoveries.
``--demo`` seeds synthetic fixtures so the scoring/gating/ranking is visible.
"""

from __future__ import annotations

import uuid
from datetime import date
from typing import Optional

from .budget import BudgetGovernor
from .config import Settings
from .contracts import (AgentContext, CycleResult, Discovery, DiscoveryStatus,
                        Hypothesis, Strategy)
from .registry import build_agents
from .scoring import WeightProfile, rank, score_discovery


class ResearchDirector:
    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or Settings.load()
        self.budget = BudgetGovernor()
        self.profile = self._profile_from_config()

    def _profile_from_config(self) -> WeightProfile:
        w = self.settings.weights
        prof = WeightProfile()
        if w.get("weights"):
            prof.weights = w["weights"]
        caps = w.get("caps", {})
        prof.min_novelty = caps.get("min_novelty", prof.min_novelty)
        prof.min_evidence_strength = caps.get("min_evidence_strength", prof.min_evidence_strength)
        prof.validate()
        return prof

    # ---------------------------------------------------------------------- #
    def run_cycle(self, *, demo: bool = False, cutoff: Optional[date] = None,
                  strategy: Optional[Strategy] = None,
                  params: Optional[dict] = None) -> CycleResult:
        cycle_id = f"cycle-{uuid.uuid4().hex[:8]}"
        ctx = AgentContext(
            cycle_id=cycle_id,
            domains=self.settings.enabled_domains(),
            strategy=strategy,
            cutoff_date=cutoff,
            demo=demo,
            params=params or {},
            blackboard={"hypotheses": []},
        )
        result = CycleResult(cycle_id=cycle_id)

        # 1-3. run agents (stubs today); they would push hypotheses to blackboard
        order = self.settings.agent_order() or list(self.settings.enabled_agents())
        for agent in build_agents([r for r in order if r in self.settings.enabled_agents()]):
            res = agent.run(ctx)
            result.agent_results.append(res)
            self.budget.record(res)
            over, why = self.budget.over_budget()
            if over:
                result.zero_reason = f"halted: {why}"
                return result

        hypotheses: list[Hypothesis] = list(ctx.blackboard.get("hypotheses", []))
        if demo:
            from .fixtures import demo_hypotheses
            hypotheses.extend(demo_hypotheses())

        if not hypotheses:
            result.zero_reason = (
                "no candidate hypotheses produced -- honest zero "
                "(agents are stubs; wire real implementations to produce candidates)"
            )
            return result

        # 4-5. gate-then-weight + rank
        scored: list[Discovery] = []
        for h in hypotheses:
            d = Discovery(hypothesis=h)
            d.score = score_discovery(d, ctx, self.profile)
            if d.score.gates_passed and d.score.total > 0:
                scored.append(d)
            else:
                reason = "; ".join(d.score.gate_failures) or "scored 0"
                result.dropped.append((h.id, reason))

        result.discoveries = rank(scored)
        for d in result.discoveries:
            d.status = DiscoveryStatus.PROPOSED  # awaits human approval (spec 11)

        if not result.discoveries:
            result.zero_reason = "all candidates dropped by integrity gates or scored zero"
        return result
