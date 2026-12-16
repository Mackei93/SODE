"""Agent registry: maps role names to agent classes and instantiates the
ones enabled in config.
"""

from __future__ import annotations

from .agents import ROLE_CLASSES, BaseAgent


def all_roles() -> list[str]:
    return list(ROLE_CLASSES.keys())


def build_agents(roles: list[str]) -> list[BaseAgent]:
    """Instantiate agents for the given role names, in the given order."""
    agents: list[BaseAgent] = []
    for role in roles:
        cls = ROLE_CLASSES.get(role)
        if cls is None:
            raise KeyError(f"unknown agent role: {role!r}")
        agents.append(cls())
    return agents


def describe() -> list[tuple[str, str]]:
    """(role, summary) for every known agent -- used by `sode agents`."""
    return [(role, cls().summary) for role, cls in ROLE_CLASSES.items()]
