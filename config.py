"""Configuration loading.

All tunable knobs live in ``config/*.json`` (JSON so the scaffold needs zero
dependencies). Everything is versioned and read-only at runtime:

* ``domains.json``  -- the dynamic domain registry (spec 1.2)
* ``sources.json``  -- literature / bibliometric / dataset sources
* ``weights.json``  -- the active weight profile (spec 7.2)
* ``settings.json`` -- budgets, thresholds, which agents are enabled
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# repo-root/config  (this file is src/sode/config.py -> parents[2] is repo root)
CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"


def _load(name: str) -> Any:
    path = CONFIG_DIR / name
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


@dataclass
class Settings:
    domains: list[dict[str, Any]] = field(default_factory=list)
    sources: dict[str, Any] = field(default_factory=dict)
    weights: dict[str, Any] = field(default_factory=dict)
    settings: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def load(cls) -> "Settings":
        return cls(
            domains=_load("domains.json")["domains"],
            sources=_load("sources.json"),
            weights=_load("weights.json"),
            settings=_load("settings.json"),
        )

    # -- convenience accessors ------------------------------------------------
    def enabled_domains(self) -> list[str]:
        return [d["name"] for d in self.domains if d.get("enabled", True)]

    def enabled_agents(self) -> list[str]:
        toggles = self.settings.get("agents", {})
        # default: every known role enabled unless explicitly turned off
        return [role for role, on in toggles.items() if on] or list(toggles.keys())

    def agent_order(self) -> list[str]:
        return self.settings.get("agent_order", [])
