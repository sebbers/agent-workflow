"""agentflow: guardrails for running several coding agents on one codebase at once."""

from __future__ import annotations

import argparse
import json
import sys

from . import coverage, ownership, worktree
from .git import GitError, added_lines, repo_root


def cmd_worktree(a: argparse.Namespace) -> int:
    if a.action == "new":
        path = worktree.create(a.name, base=a.base)
        print(f"created {path}  (branch {worktree.BRANCH_PREFIX}{a.name})")
    elif a.action == "list":
        for ag in worktree.list_agents():
            print(f"{ag['name']:<24} {ag['branch']:<32} {ag['path']}")
    elif a.action == "rm":
        worktree.remove(a.name, delete_branch=a.delete_branch)
        print(f"removed worktree {a.name}")
    return 0


def cmd_ownership(a: argparse.Namespace) -> int:
    own = ownership.Ownership.load(a.config)
    if a.agent:
        branches = {name: ref for name, _, ref in (s.partition("=") for s in a.agent)}
        branches = {n: (r or f"{worktree.BRANCH_PREFIX}{n}") for n, r in branches.items()}
    else:
        branches = {ag["name"]: ag["branch"] for ag in worktree.list_agents()}
    if not branches:
        print("no agent branches to check", file=sys.stderr)
        return 2
    violations = ownership.check(own, a.base, branches)
    for v in violations:
        print(f"FAIL  {v.agent:<20} {v.path}  ({v.reason})")
    print(f"{len(branches)} branch(es) checked, {len(violations)} violation(s)")
    return 1 if violations else 0


def cmd_diff_coverage(a: argparse.Namespace) -> int:
    lcov = coverage.load_lcov(a.lcov, strip_prefix=a.strip_prefix or str(repo_root()))
    report = coverage.diff_coverage(added_lines(a.base, a.head), lcov, include=a.include)
    if a.json:
        print(json.dumps({"percent": round(report.percent, 1), "covered": report.covered, "total": report.total,
                          "uncovered": {f.path: f.uncovered for f in report.files if f.uncovered},
                          "not_in_report": report.not_in_report}, indent=2))
    else:
        for f in report.files:
            if f.uncovered:
                print(f"  {f.path}: uncovered lines {coverage.ranges(f.uncovered)}")
        for path in report.not_in_report:
            print(f"  {path}: not in the coverage report (no test loaded it, or it isn't code)")
        print(f"diff coverage {report.percent:.1f}% ({report.covered}/{report.total} changed lines), minimum {a.min:.0f}%")
    return 0 if report.percent >= a.min else 1


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="agentflow", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)

    w = sub.add_parser("worktree", help="one worktree + branch per agent")
    w.add_argument("action", choices=["new", "list", "rm"])
    w.add_argument("name", nargs="?")
    w.add_argument("--base", default="HEAD", help="ref to branch from (new)")
    w.add_argument("--delete-branch", action="store_true", help="also delete the merged branch (rm)")
    w.set_defaults(func=cmd_worktree)

    o = sub.add_parser("ownership", help="each agent changed only its own paths, and no two collide")
    o.add_argument("--config", default="ownership.toml")
    o.add_argument("--base", default="main")
    o.add_argument("--agent", action="append", metavar="NAME[=REF]", help="check these (default: every agent worktree)")
    o.set_defaults(func=cmd_ownership)

    c = sub.add_parser("diff-coverage", help="fail if changed lines aren't covered by tests")
    c.add_argument("--lcov", default="coverage/lcov.info")
    c.add_argument("--base", default="main")
    c.add_argument("--head", default="HEAD")
    c.add_argument("--min", type=float, default=90.0, help="minimum percent (default 90)")
    c.add_argument("--include", action="append", metavar="GLOB", help="only count files matching these globs")
    c.add_argument("--strip-prefix", help="prefix to remove from lcov paths (default: repo root)")
    c.add_argument("--json", action="store_true")
    c.set_defaults(func=cmd_diff_coverage)

    a = p.parse_args(argv)
    if a.command == "worktree" and a.action in ("new", "rm") and not a.name:
        p.error(f"worktree {a.action} needs a name")
    try:
        return a.func(a)
    except (GitError, ValueError, FileExistsError, FileNotFoundError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
