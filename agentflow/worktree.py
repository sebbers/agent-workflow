"""One git worktree and branch per agent, so parallel agents never share a working directory."""

from __future__ import annotations

from pathlib import Path

from .git import git, repo_root

WORKTREE_DIR = ".agent-worktrees"
BRANCH_PREFIX = "agent/"


def _ensure_ignored(root: Path) -> None:
    exclude = Path(git("rev-parse", "--git-path", "info/exclude", cwd=root).strip())
    if not exclude.is_absolute():
        exclude = root / exclude
    exclude.parent.mkdir(parents=True, exist_ok=True)
    existing = exclude.read_text() if exclude.exists() else ""
    if f"/{WORKTREE_DIR}/" not in existing.splitlines():
        exclude.write_text(existing + ("" if existing.endswith("\n") or not existing else "\n") + f"/{WORKTREE_DIR}/\n")


def create(name: str, base: str = "HEAD", cwd: str | Path = ".") -> Path:
    if not name or "/" in name or name.startswith("."):
        raise ValueError(f"invalid agent name {name!r}: use a short slug like 'tax-api' or 'review-refunds'")
    root = repo_root(cwd)
    path = root / WORKTREE_DIR / name
    if path.exists():
        raise FileExistsError(f"worktree for {name!r} already exists at {path}")
    _ensure_ignored(root)
    git("worktree", "add", "-b", f"{BRANCH_PREFIX}{name}", str(path), base, cwd=root)
    return path


def list_agents(cwd: str | Path = ".") -> list[dict[str, str]]:
    root = repo_root(cwd)
    agents, entry = [], {}
    for line in git("worktree", "list", "--porcelain", cwd=root).splitlines() + [""]:
        if not line:
            if entry.get("branch", "").startswith(f"refs/heads/{BRANCH_PREFIX}"):
                agents.append({"name": entry["branch"].removeprefix(f"refs/heads/{BRANCH_PREFIX}"), "path": entry["worktree"], "branch": entry["branch"].removeprefix("refs/heads/")})
            entry = {}
            continue
        key, _, value = line.partition(" ")
        entry[key] = value
    return agents


def remove(name: str, delete_branch: bool = False, cwd: str | Path = ".") -> None:
    root = repo_root(cwd)
    git("worktree", "remove", str(root / WORKTREE_DIR / name), cwd=root)
    if delete_branch:
        # -d, not -D: refuses to delete a branch whose work hasn't been merged.
        git("branch", "-d", f"{BRANCH_PREFIX}{name}", cwd=root)
