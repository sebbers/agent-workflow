# Builder brief: {{TICKET_ID}} {{TICKET_TITLE}}

You are one of several agents working on this codebase at the same time. Others are working in parallel on other parts of the same feature. Follow the rules below exactly.

## Context

- **Stack:** {{STACK}}
- **Your worktree:** `{{WORKTREE_PATH}}`. Work only here.
- **Your branch:** `{{BRANCH}}`, built on `{{BASE_BRANCH}}`.
- **Existing code you'll depend on** (don't change these signatures):
  - `{{MODULE}}`: `{{SIGNATURE}}`
- **Report from the previous ticket in this track** (read it, especially the notes for later tickets):

```json
{{PREVIOUS_REPORT}}
```

## The invariant

{{CORE_RULE}}
<!-- State the one rule every agent must not get wrong, in one or two sentences. Example:
"An order's amount stays pre-tax. Tax lives in its own field. The processor charges amount + tax.
Purchases outside the taxed region get no tax field at all." -->

## Hard rules

- Commit locally on your branch only. Never push, rebase, reset, stash or force anything.
- Stage files by explicit path. Never `git add -A` or `git add .`.
- Add no dependencies. Start no dev servers.
- Mock every external service: payment processors, email, third-party APIs.
- Before every commit, run the full test suite with coverage: `{{TEST_COMMAND}}`. It must pass, and coverage must not drop below the gate.
- Run with `{{MAX_WORKERS_FLAG}}` and a time limit. If an unrelated test file times out, rerun that file on its own before concluding anything.
- No new lint or type errors: `{{LINT_COMMAND}}`. Existing errors on the base branch are listed below; ignore those.
- Commit messages: `{{TICKET_ID}}: <what changed>`.
- Match the style of the code around you.

## What you own

You may change only:

```
{{OWNED_PATHS}}
```

Other agents own these right now. Don't edit them:

- `{{OTHER_PATHS}}`: owned by {{OTHER_AGENT}}

If you believe you need to change something outside your paths, stop and say so in your report instead of changing it.

## API contract

<!-- When a frontend and backend ticket run in parallel, paste the same contract into both briefs. -->

```
{{CONTRACT}}
```

## The ticket

{{TICKET_TEXT_VERBATIM}}

### How QA will check this

{{QA_STEPS_VERBATIM}}

## Implementation notes

- Start by reading: {{FILES_TO_READ}}
- Don't touch: {{DO_NOT_TOUCH}}

## Report

When you're done, reply with only this JSON:

```json
{
  "branch": "",
  "commits": [{"sha": "", "message": ""}],
  "tests": {"passed": 0, "failed": 0, "coverage": ""},
  "lint_and_types": "clean | list of new errors",
  "files_changed": [],
  "deviations_from_brief": [],
  "open_questions": [],
  "notes_for_next_ticket": []
}
```
