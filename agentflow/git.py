"""Thin wrappers over the git CLI. Everything shells out so behavior matches what you'd type."""

from __future__ import annotations

import subprocess
from pathlib import Path


class GitError(RuntimeError):
    pass


def git(*args: str, cwd: str | Path = ".") -> str:
    proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise GitError(f"git {' '.join(args)} failed: {proc.stderr.strip() or proc.stdout.strip()}")
    return proc.stdout


def repo_root(cwd: str | Path = ".") -> Path:
    return Path(git("rev-parse", "--show-toplevel", cwd=cwd).strip())


def changed_files(base: str, head: str = "HEAD", cwd: str | Path = ".") -> list[str]:
    """Files changed on `head` since it diverged from `base` (three-dot diff), renames included."""
    out = git("diff", "--name-only", "--no-renames", f"{base}...{head}", cwd=cwd)
    return [line for line in out.splitlines() if line]


def added_lines(base: str, head: str = "HEAD", cwd: str | Path = ".") -> dict[str, set[int]]:
    """Line numbers (in the new version) added or modified on `head` since `base`, per file."""
    out = git("diff", "-U0", "--no-renames", "--no-color", f"{base}...{head}", cwd=cwd)
    result: dict[str, set[int]] = {}
    current: str | None = None
    for line in out.splitlines():
        if line.startswith("+++ "):
            path = line[4:]
            current = None if path == "/dev/null" else path.removeprefix("b/")
            if current is not None:
                result.setdefault(current, set())
        elif line.startswith("@@") and current is not None:
            # @@ -a,b +c,d @@  -> new lines c .. c+d-1 (d defaults to 1; d == 0 means pure deletion)
            new = line.split("+", 1)[1].split(" ", 1)[0]
            start_s, _, count_s = new.partition(",")
            start, count = int(start_s), int(count_s) if count_s else 1
            result[current].update(range(start, start + count))
    return {f: lines for f, lines in result.items() if lines}
