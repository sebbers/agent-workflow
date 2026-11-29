"""File ownership: each agent may change only the paths it was assigned, and assignments may not collide.

ownership.toml:

    [agents.tax-api]
    paths = ["src/tax/**", "tests/tax/**"]

    [agents.checkout-ui]
    paths = ["web/checkout/**"]

    [shared]
    # Files any agent may touch (lockfiles, changelogs). Overlaps here are allowed.
    paths = ["CHANGELOG.md"]
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path

from .git import changed_files


@dataclass
class Ownership:
    agents: dict[str, list[str]]
    shared: list[str] = field(default_factory=list)

    @classmethod
    def load(cls, path: str | Path) -> "Ownership":
        data = tomllib.loads(Path(path).read_text())
        agents = {name: list(cfg.get("paths", [])) for name, cfg in data.get("agents", {}).items()}
        return cls(agents=agents, shared=list(data.get("shared", {}).get("paths", [])))


def matches(path: str, patterns: list[str]) -> bool:
    """Glob match where `**` spans directories and `*` stays inside one segment."""
    return any(_match(path.split("/"), p.split("/")) for p in patterns)


def _match(parts: list[str], pat: list[str]) -> bool:
    if not pat:
        return not parts
    if pat[0] == "**":
        return any(_match(parts[i:], pat[1:]) for i in range(len(parts) + 1))
    return bool(parts) and fnmatchcase(parts[0], pat[0]) and _match(parts[1:], pat[1:])


@dataclass
class Violation:
    agent: str
    path: str
    reason: str


def check_branch(own: Ownership, agent: str, files: list[str]) -> list[Violation]:
    if agent not in own.agents:
        return [Violation(agent, "-", f"agent {agent!r} has no entry in the ownership file")]
    allowed = own.agents[agent] + own.shared
    return [Violation(agent, f, "outside this agent's assigned paths") for f in files if not matches(f, allowed)]


def check_overlap(own: Ownership, changes: dict[str, list[str]]) -> list[Violation]:
    """Two agents changing the same non-shared file means a merge conflict waiting to happen."""
    seen: dict[str, str] = {}
    out: list[Violation] = []
    for agent, files in changes.items():
        for f in files:
            if matches(f, own.shared):
                continue
            if f in seen and seen[f] != agent:
                out.append(Violation(agent, f, f"also changed by {seen[f]}"))
            seen.setdefault(f, agent)
    return out


def check(own: Ownership, base: str, branches: dict[str, str], cwd: str | Path = ".") -> list[Violation]:
    """`branches` maps agent name -> git ref."""
    changes = {agent: changed_files(base, ref, cwd=cwd) for agent, ref in branches.items()}
    violations = [v for agent, files in changes.items() for v in check_branch(own, agent, files)]
    return violations + check_overlap(own, changes)
