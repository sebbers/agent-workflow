# Fixer brief: {{TRACK_NAME}}

A reviewer found the problems below in your track. Fix them on `{{TRACK_BRANCH}}`, in `{{WORKTREE_PATH}}`.

The hard rules and ownership fences from the builder brief still apply: local commits only, explicit paths, full suite with coverage before every commit, no new lint or type errors, and change only:

```
{{OWNED_PATHS}}
```

## Findings to fix

```json
{{FINDINGS_TO_FIX}}
```

<!-- The engineer decides which findings go here. Deferred findings stay out and get a ticket. -->

For each finding, add or change a test that fails without your fix and passes with it.

## Report

Reply with only this JSON. A separate reviewer will check every item, so be accurate about partial fixes.

```json
{
  "items": [
    {"finding": "", "status": "fixed | partly fixed | not fixed", "commit": "", "test": "", "notes": ""}
  ],
  "tests": {"passed": 0, "failed": 0, "coverage": ""}
}
```
