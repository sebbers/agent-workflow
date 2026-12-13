# agent-workflow

How I run several coding agents on one codebase at the same time without them breaking each other's work, and the small tool that enforces it.

- **[CASE_STUDY.md](CASE_STUDY.md):** building California sales tax across three payment processors with about 46 agents in one day: how the work was split, the briefs, the reviewer loop, what the guardrails caught, and what I'd change.
- **[templates/](templates/):** the builder, reviewer and fixer briefs, and an example ownership file.
- **`agentflow`:** a dependency-free Python CLI that turns the rules from the case study into checks.

## Why this exists

Built from scratch, based on a problem I've solved at work: shipping California sales tax at Digital Anarchy across three payment processors with about 46 coding agents in one day, without them breaking each other's work. The rules come from that build. agentflow was built afterwards to turn its lessons into checks: file ownership as a check instead of a request in a brief, coverage on changed lines instead of total coverage, and a hard time limit on every test run. agentflow was written by coding agents, and no company code is included.

## The rules

1. **The foundation goes first, alone.** Parallel agents building on code that's still changing waste the day.
2. **Tickets that share files run in sequence; tracks that don't, run in parallel.**
3. **One worktree and branch per agent.** Nothing is pushed during the build.
4. **Every agent owns explicit paths**, and no two agents change the same file.
5. **Contracts before code.** When frontend and backend run in parallel, both briefs get the same API contract.
6. **A read-only, skeptical reviewer after every build round and every fix round**, with a list of the specific ways this kind of code fails.
7. **A clean merge isn't a passing build.** Run the full suites after every merge.
8. **Every test run has a time limit**, and the limit kills the whole process group.
9. **Gate on coverage of the changed lines**, not total coverage.
10. **The human decides scope, order, which findings to fix, and does the QA.**

## agentflow

```bash
pip install git+https://github.com/sebbers/agent-workflow
```

Requires Python 3.11+ and git. No other dependencies.

### One worktree per agent

```bash
agentflow worktree new checkout-be --base main   # .agent-worktrees/checkout-be on branch agent/checkout-be
agentflow worktree list
agentflow worktree rm checkout-be --delete-branch  # refuses to delete a branch that isn't merged
```

`.agent-worktrees/` is added to the repo's local git excludes, so it never shows up as untracked.

### Ownership

Give each agent its paths in `ownership.toml` (see [`templates/ownership.example.toml`](templates/ownership.example.toml)):

```toml
[agents.checkout-be]
paths = ["src/checkout/**", "test/checkout/**"]

[agents.admin-fe]
paths = ["web/admin/**"]

[shared]
paths = ["CHANGELOG.md"]
```

```
$ agentflow ownership --base main
FAIL  checkout-be          web/admin/TaxesPage.tsx  (outside this agent's assigned paths)
FAIL  admin-fe             web/admin/TaxesPage.tsx  (also changed by checkout-be)
2 branch(es) checked, 2 violation(s)
```

With no `--agent`, it checks every `agent/*` worktree. Pass `--agent name=ref` to check specific branches, for example in CI.

### Diff coverage

```
$ agentflow diff-coverage --lcov coverage/lcov.info --base main --min 90
  src/tax/quote.ts: uncovered lines 41-44, 58
diff coverage 87.5% (35/40 changed lines), minimum 90%
```

It counts only executable lines the branch added or changed, using any lcov report (Jest, Vitest, c8, `coverage lcov`, Go). Changed files the report never saw are listed, since that usually means no test loaded them. `--include 'src/**'` limits the count; `--json` for CI.

All three commands exit non-zero on failure, so they work as CI steps or as a check an orchestrator runs before merging an agent's branch.

## Development

```bash
python -m venv .venv && .venv/bin/pip install -e . pytest
.venv/bin/pytest
```

## License

MIT
