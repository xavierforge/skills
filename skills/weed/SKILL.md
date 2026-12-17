---
name: weed
description: Weeds the repo through a reviewer from a different model family than the main harness, either tracing why a repeated review finding keeps recurring and proposing structural prevention, or sweeping the deferred list and cross-module structure when a stretch of work is finished. Changes nothing until the user rules on each proposal. Run manually after a review marks a finding as repeated, or when a milestone is done.
disable-model-invocation: true
---

# /weed: stop repeated mistakes and weed the repo

A bad pattern left in the repo gets copied by the next agent that reads it, so weeding cannot wait for a cleanup day. This skill covers the two weeding moments that need a fresh pair of eyes: a mistake class that review caught more than once, and the cross-module drift that no single diff shows. It is the last skill of the set (`adopt`, `design`, `specify`, `sequence`, `build`, `verify`, `inspect`, `land`, `weed`).

The file formats are not restated here. Read `<skill-base>/../adopt/references/contracts/README.md` first, then `deferred.md` (the deferred list and which fields this skill may edit), `review-phase.md` (review findings and their `Repeated:` field) and `record.md` (the run log of a change). When this skill and a contract disagree, the contract wins.

## Principles

- **Another family does the analysis.** A reviewer from a different family than the main harness sees what the main family systematically misses; the main family reviewing its own output repeats its own blind spots. Never fall back silently to the main family.
- **Evidence first.** Every finding and every proposal points at a file and line, a commit, or a review finding. A mistake remembered from the session or claimed without a pointer is a lead to check, not evidence.
- **Prevent by structure, document last.** Prose is the only enforcer nothing fails on; an agent that skips it gets no error. The order is in Step 4.
- **A check never seen failing is unproven.** A new check counts only after it has failed on the original mistake; otherwise it may be checking nothing.
- **Nothing changes before the user rules.** This skill proposes; the user accepts, rejects or backlogs each item. The only writes come after that ruling.
- **Keep this session small.** The orchestrating session writes a brief of paths, not pasted content, and reads back a structured report. Lookups go to `Explore` (the read-only lookup role).

## Step 1. Choose the mode

Take the mode from the argument (`repeated` or `milestone`) or from what the user asks.

- **Repeated mistake**: a `review/phase-<N>.md` has a finding with `Repeated: yes`. Take the change and finding IDs from the user, or from the latest review file with such a finding.
- **Milestone weeding**: a stretch of work is finished (several changes landed, a release, the end of a project phase). The scope is the whole repo.

If neither fits (no repeated finding exists, and the user did not ask for a milestone sweep), say so and stop.

## Step 2. Reach the other-family reviewer

1. Identify the main harness's family, then pick a reviewer from the other family. Two ways to reach it, in this order:
   - **Roster**: a role whose rendering runs in the other family and that this harness can dispatch. In the stock roster each harness's roles run in that harness's own family, so this usually does not apply.
   - **Command-line tool**: the other vendor's agent CLI, run non-interactively from the repo root in a read-only sandbox, with the brief as its prompt and its final message written to a file outside the repo.
2. Both modes use the other family's ordinary review setting: pass no model or effort override. This session runs in its own model; lookups go to `Explore`.
3. Run a one-line smoke prompt first. If the CLI is missing, not logged in, rate limited or refuses the model, stop and report exactly what failed and the command tried. Do not substitute a main-family agent; the run is only worth its cost because the family differs.

## Step 3. Brief and report

The brief names paths and asks questions; it never pastes file contents, because the reviewer reads the repo itself and pasted excerpts bias it toward what the orchestrator already saw.

**Repeated mistake brief**:

1. The repeated finding: its file path and `F<n>` ID.
2. Where to find earlier occurrences: every `specs/changes/*/review/phase-*.md` and `specs/archive/*/review/phase-*.md`, `specs/deferred.md`, the `record.md` of each change involved, and the commits that fixed each occurrence (`git log` over the files the findings cite).
3. The questions: which earlier findings and deferred entries belong to the same class; why the class recurs (what in the code, its examples or its instructions invites the wrong form); which prevention stops it, at the highest level of Step 4 that can hold.

**Milestone weeding brief**:

0. Run `python3 <skill-base>/../adopt/scripts/progress.py --root <project root> --drift` and put its output in the brief: areas whose code changed outside the flow since their spec was confirmed are where spec and code most likely drifted apart.
1. Start from the `open` entries of `specs/deferred.md`: for each, is it still real, did it grow, was it fixed in passing, does its `Revisit when` now hold. Starting here is cheaper and better aimed than a blank scan; most of what a sweep finds was already seen once and deferred.
2. Then look across modules for what a single diff cannot show: architecture drift from `specs/current/decisions.md` and the domain specs, accumulated exceptions and special cases, duplicated patterns that should have one owner, old internal paths still being copied.
3. `specs/current/invariants.md` and the project's agent instruction file, so findings are judged against the rules the project already holds.

**Report shape**, required in the brief for both modes. One block per finding, ranked by impact:

- `Finding`: one sentence naming the class, not the instance.
- `Evidence`: `file:line` pointers, finding IDs, deferred IDs or commit shas; at least one per finding.
- `Deferred`: the `D<n>` entries it covers, or `none`.
- `Cause` (repeated mode): why it recurs.
- `Prevention`: the level from Step 4, the concrete change, and one clause per higher level saying why it cannot hold.
- `Check`: for a new check, the exact command and how to make it fail on the original mistake (the commit before the fix, or a minimal fixture).
- `Behaviour change`: yes or no, and the trade-off if any.

When the report returns, verify every evidence pointer exists: file pointers through `Explore` when there are more than a handful, commit shas with `git cat-file -e` here, since `Explore` cannot run commands. Drop a finding whose evidence does not hold, and say so.

## Step 4. Order of prevention

Prefer the highest level that can actually hold the class:

1. **Architecture** that makes the wrong form impossible to write: one owner per piece of state, one supported way per task, internals hidden so the wrong import fails, hand-synced lists replaced by one source of truth, old ways deleted so no agent copies them.
2. **Types** so the bad state cannot be constructed.
3. **Lint or CI check** whose error names the file, type or function to use instead. When the pattern is already common, fail only on new occurrences.
4. **Behavioural test** that reproduces the mistake through the behaviour, not the internals.
5. **Documentation or an agent rule**, last, only for judgment that cannot be checked mechanically.

Deleting an old interface once its callers have moved applies only to internal interfaces. An external compatibility contract (a public API, wire format, stored data shape, config key) stays until the user decides to break it.

## Step 5. Propose, then stop

Present one short list, ranked, each item with its finding, evidence, prevention level, the change, the covered `D<n>` entries, and a recommendation (accept, reject or backlog, with one clause why). Mark items that change behaviour or need a trade-off as the user's decision, with the options; propose the rest with a recommendation the user can confirm in bulk.

Then stop and wait. Do not touch code, tests, instruction files or `deferred.md` before the user rules on each item. Sort the ruled items into **Accepted**, **Rejected** (with the reason) and **Backlog** (real but not now, with what it waits on).

## Step 6. Carry out the ruling

1. **Accepted, small and mechanical** (fully specified, a few files, no design choice left): dispatch `too-te` (the default implementer role, for one fully specified task) on a `<type>/<kebab-case-description>` branch, with the exact files, the change, the check's failing and passing commands, and the instruction to commit the fix with its check in one commit and not push.
2. **Accepted, anything larger**: it becomes a change through the normal flow. Write a one-paragraph seed (finding, evidence, chosen prevention) for `design`, or for `specify` when the approach is already settled.
3. **Prove every new check.** Before a check counts as accepted, run it on the original mistake (a throwaway worktree at the commit before the fix, or a minimal fixture) and see it fail, then run it on the current tree and see it pass. A check that cannot be made to fail is not added; report it back to the user as unproven.
4. **Update `specs/deferred.md`** per its contract, editing only the status word and `Resolved`: `done` with the commit sha once the fix is committed; `dropped` with the reason for rejected items and for entries the sweep found obsolete. Entries whose fix goes through a change stay `open` until it lands. Backlog items keep their entry, or get a new `D<n>` entry with a concrete `Revisit when`.
5. **Record enforced rules.** For each rule that gained an enforcer, add or update a row in a `## Rule enforcement` table in the project's agent instruction file (`AGENTS.md`, or `CLAUDE.md` when only that exists; in local mode `CLAUDE.local.md`), outside the `<!-- dev-flow:begin -->` block, since `adopt` replaces that block whole:

```markdown
| Rule | Enforced by |
| --- | --- |
| Adapters never keep their own unsupported-parameter list | `params::unsupported()` is the only source; `scripts/lint-params.sh` fails on a local list |
```

An existing row is updated in place when its enforcer moves up a level. A rule whose mistake can no longer be written loses its row.

This skill never pushes. The `deferred.md` and rule table edits stay uncommitted for the user; say where each accepted item now sits.

## Hand off

End with the counts (accepted, rejected, backlog; checks proven) and the next skill: `design` or `specify` for each accepted structural change, otherwise nothing further.
