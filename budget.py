"""Budget governor (spec section 2.5 / 11).

Meters tokens, API calls, compute seconds and spend against per-cycle caps.
The Research Director checks :meth:`over_budget` between agent runs and halts
the cycle on breach. Humans can raise caps explicitly; nothing raises them
automatically.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .contracts import AgentResult


@dataclass
class BudgetCaps:
    tokens: int = 2_000_000
    api_calls: int = 5_000
    compute_seconds: float = 3_600.0
    spend_usd: float = 50.0          # [CARRY-OVER: confirm against v1 ceilings]


@dataclass
class BudgetGovernor:
    caps: BudgetCaps = field(default_factory=BudgetCaps)
    tokens: int = 0
    api_calls: int = 0
    compute_seconds: float = 0.0
    spend_usd: float = 0.0

    def record(self, result: AgentResult, spend_usd: float = 0.0) -> None:
        self.tokens += result.tokens
        self.api_calls += result.api_calls
        self.compute_seconds += result.compute_seconds
        self.spend_usd += spend_usd

    def over_budget(self) -> tuple[bool, str]:
        if self.tokens > self.caps.tokens:
            return True, f"token cap exceeded ({self.tokens} > {self.caps.tokens})"
        if self.api_calls > self.caps.api_calls:
            return True, f"API cap exceeded ({self.api_calls} > {self.caps.api_calls})"
        if self.compute_seconds > self.caps.compute_seconds:
            return True, "compute cap exceeded"
        if self.spend_usd > self.caps.spend_usd:
            return True, "spend cap exceeded"
        return False, ""

    def summary(self) -> dict[str, object]:
        return {
            "tokens": f"{self.tokens}/{self.caps.tokens}",
            "api_calls": f"{self.api_calls}/{self.caps.api_calls}",
            "compute_seconds": f"{self.compute_seconds:.0f}/{self.caps.compute_seconds:.0f}",
            "spend_usd": f"{self.spend_usd:.2f}/{self.caps.spend_usd:.2f}",
        }
