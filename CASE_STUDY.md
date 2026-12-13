# Case study: building California sales tax with ~46 coding agents in one day

A California law change meant the commerce platform I run had to start charging sales tax to California customers on January 1, 2027. The change touched checkout across three payment processors (Stripe, PayPal, Braintree), subscription renewals, refunds, receipts and PDFs, the admin tools, and a report for filing tax returns. It was planned as 27 tickets, 99 story points.

I built about 20 of those tickets on one day, November 5, by running coding agents in parallel, then QA'd them by hand the same afternoon. This is how that day was set up, what the guardrails caught, and what I'd change. No company code is included. The tools in this repo were built afterwards, from the lessons that day taught.

**Where it stands:** merged and through QA in our test environment by November 11. Production launch is tied to the law's effective date, behind a feature flag that keeps tax off until it's set.

## The numbers

| | |
|---|---|
| Agents run on Nov 5 | ~46 (33 in five orchestrated workflow runs, 11 long-running named agents, a few helpers) |
| Orchestrated run time | ~3 hours across five workflow runs |
| Backend | 52 commits, 118 files, ~700 new tests (about 3,600 → 4,350), coverage gate held |
| Frontend | 33 commits, 70 files, ~1,830 tests at the end |
| Review findings | 5 bugs, 22 risks, 12 nits across three review rounds; every fix re-verified by a second reviewer |
| Kickoff → test environment | Oct 20 → Nov 11 (planning and ticket writing were most of that) |

## What I did before any agent ran

Most of the leverage came before the first agent started.

1. **A phased plan and plain-language tickets.** The law change became a plan with seven phases (rules research, tax engine and fallback rates, charging tax per processor, showing tax everywhere, existing subscribers, refunds and reporting, go-live). I rewrote every ticket so a non-technical QA tester could follow it, each ending in a "How QA can check this" section with exact UI strings, error messages and edge cases. Those tickets were pasted into agent briefs verbatim, so the acceptance criteria an agent built against were the ones QA would test.
2. **I checked the rules against the tax authority's own pages**, not summaries of them.
3. **I set the scope.** Only tickets that could be tested locally, nothing touching the production database, and the phases that needed production data or a go-live decision were left for later.
4. **I threw away a first attempt.** An earlier single-session build of the phases passed its tests, but I started over from `main` with the parallel setup rather than build on branches I hadn't reviewed closely.

## How the work was split

**The foundation went first, alone.** The tax engine that everything else calls was built by one agent, reviewed, and fixed before any parallel work started. Parallel agents building on a foundation that's still changing is the fastest way to waste a day.

**Tickets that share files go in sequence; tracks that don't, go in parallel.** The checkout tickets all touched the same checkout, subscription and worker files, so they ran as one chain of stacked branches in one track, one after another. PayPal and the admin pages didn't share files with checkout, so they ran as separate tracks at the same time.

```
                         ┌─ checkout track:  ticket A → B → C → D → E ─► reviewer ─┐
foundation ─► review ─►  ├─ PayPal track:    backend → frontend ───────► reviewer ─┼─► fix round ─► re-review ─► merge + full suites
 (1 agent)     + fix     └─ admin track:     backend → frontend ───────► reviewer ─┘
```

**One worktree per agent.** Every agent worked in its own git worktree, named by side and ticket or topic (`be-588`, `fe-592`, `be-pdf`), on its own local branch. Reviewers got their own read-only worktrees. Nothing was ever pushed during the build.

**Ownership fences in every brief.** Each brief said which paths that agent owned and named what it must not touch because another agent owned it in parallel: "Don't touch the purchase page; another agent owns it." `agentflow ownership` turns that into a check instead of a request.

**API contracts written before the code.** Where a frontend and backend ticket ran in parallel, the brief for both contained the same request and response shapes and error codes, so neither had to wait for the other.

The day ran as five orchestrated workflow runs (checkout/PayPal/admin, a fix round, receipts and display, a fix round, refunds and reporting), plus long-running named agents for side work: debugging a 3D Secure failure, fixing checkout error handling, and the review-driven fixes for refunds. They ran as tmux panes I could attach to and watch.

## The brief

Every builder brief had the same blocks. The template is in [`templates/builder-brief.md`](templates/builder-brief.md).

- **Context:** the stack, the existing modules the ticket depends on with their signatures, and the branch to build on.
- **The invariant, repeated in every brief:** an order's amount stays pre-tax, tax lives in its own field, the processor charges amount plus tax, and non-California purchases get no tax field at all. Stating the core money rule once per brief stopped every agent from re-deciding it.
- **Hard rules:** local commits only, never push, rebase, reset or stash; stage files by explicit path; stay in your worktree; add no dependencies; mock every payment processor, email and external API; run the full suite with the coverage gate before every commit; no new lint or type errors.
- **Ownership fences**, as above.
- **The ticket and its QA steps, verbatim.**
- **A structured report back:** branch, commits, tests and coverage, files changed, deviations from the brief, open questions, and notes for whoever builds the next ticket. Each builder's report was passed into the next builder's brief and the reviewer's.

## The reviewer

A read-only reviewer ran after every build round and every fix round, over the whole track's diff rather than one commit. It was told to be skeptical and given a specific list to look hard for, drawn from how tax code goes wrong: cents vs dollars, float rounding, tax added twice, non-integer amounts sent to Stripe, a California customer charged $0 tax, an address that couldn't be rated still being charged, and any behavior change for non-California customers or with the flag off. It ended: concrete findings only. Each finding needed a file, line, a failing scenario and a suggested fix. The template is in [`templates/reviewer-brief.md`](templates/reviewer-brief.md).

Fix rounds were pipelines: a fixer per track took the findings, marked each one fixed, partly fixed or not fixed, and a fresh reviewer verified every item with a concrete scenario and a test asserting it. The re-reviews confirmed 13 of 13 and 8 of 8.

## What the guardrails caught

The reviewers found real problems in every round. The categories, generalized:

- **Rounding.** Tax computed per unit in one place and per line in another, so quantities above one made the payment record disagree with the stored tax. Multi-seat subscriptions were a cent off between the preview and the real charge because the processor rounds per seat.
- **Preview vs checkout drift.** The tax preview and the real checkout picked prices by slightly different rules. The fix added a parity test that runs the real checkout path and compares.
- **Partial charges.** One processor's tax setup happened per item after earlier items had already been charged.
- **Paths that skipped tax.** One trial signup path never attached tax, so its renewals would never have been taxed.
- **Refunds.** Frontend and backend used different field names and different definitions of "taxed"; a race between the API and the webhook could record a refund twice; a $0 or sub-cent refund could refund a whole payment with one provider.
- **Stale numbers on screen.** The old total stayed visible after the cart changed. Fixed with a "Calculating tax…" state and the buy button disabled until the new quote arrived.
- **Config and time.** A date-only effective-date setting would have started tax eight hours early, so the setting now requires a full timestamp. A cached copy of the rate table could override a newer bundled one.

The agents also surfaced a few pre-existing bugs unrelated to tax. Those went onto their own branches rather than into the tax work.

**What the merge step caught.** Branches that merged without a single git conflict still broke: two frontend tracks had each added the same schema, and git happily kept both. Running the full suites after every merge caught it. A clean merge isn't a passing build.

**What I caught in manual QA.** I spent the afternoon testing every ticket's QA steps by hand on the local stack against Stripe test mode and the PayPal and Braintree sandboxes. That found a pre-existing 3D Secure bug that charged only part of a mixed cart, a checkout failure with no on-screen error, and inconsistent receipt wording. A few days later, testing the fallback rate lookup myself, I found it returned nothing for neighborhoods and unincorporated areas, and had it rebuilt on an offline mapping from Census ZIP data and the HUD USPS crosswalk.

## What went wrong with the setup itself

- **Old compiled tests sent real alert emails.** A stale `dist/` folder held compiled copies of old tests, which ran during agent test runs and sent real alert emails. I noticed the emails; an agent traced them. Fix: the test runner ignores `dist/`, and alert emails are blocked outside production.
- **A frozen test stalls an agent forever.** A frontend fix introduced a render loop that hung the test runner, and the fixer agent sat waiting on it twice. Finding the cause took bisecting the fix commits. Every test run now has a hard time limit, and the limit kills the whole process group, not just the parent.
- **Agents on one machine compete for CPU.** Several full test suites at once caused timeouts until each run was capped at four workers, and agents were told to rerun a timed-out file on its own before concluding anything.
- **Agents pushed when I hadn't asked.** On a later day an agent pushed a branch without asking. The rule since then is explicit in every brief: never push.

## What I decided, and what the agents did

The agents wrote the code, the tests, the reviews and fixes, did the merges and the root-cause debugging, and drafted the QA documents and runbook.

I decided the scope and the order of the day; started each workflow run myself; chose which review findings to fix now and which to defer; rejected fallback designs I didn't think were stable enough for production; took the rounding policy to my manager (lowest rate wins); did the manual QA, including every login and payment approval; and decided how the work was cut into reviewable pull requests: one per phase, tickets layered on top of each other.

## What I'd do differently

- **Turn the fences into checks from the start.** Ownership rules in a brief are a request. `agentflow ownership` makes them a gate, and it would have caught the duplicated schema before the merge did.
- **Gate on diff coverage, not total coverage.** The backend's total-coverage gate held, but a high total can hide untested new code. `agentflow diff-coverage` measures only the lines an agent changed.
- **Write a rollback plan, not just a flag.** The feature flag defaulting to off is a good safety switch, but it isn't a written plan for what to do if tax goes wrong after launch.
- **Time limits on every test run from the first brief**, not after the first hang.

## The tools in this repo

- `agentflow worktree new|list|rm`: one worktree and branch per agent.
- `agentflow ownership`: fails when an agent changed files outside its assigned paths, or two agents changed the same file.
- `agentflow diff-coverage`: fails when the lines a branch changed aren't covered by tests.
- [`templates/`](templates/): the builder, reviewer and fixer briefs.
