---
name: sequence
description: Breaks an approved change spec into phases and vertical-slice tasks recorded in the change's tasks.md, assigns every spec Detail block to the phase that delivers it, fills the execution contract in record.md, and gets the user's single approval of scope, phase boundaries, reserved decisions and limits. Run manually after spec is approved and before build.
disable-model-invocation: true
---

# /sequence: turn an approved spec into phases and tasks

The plan is the progress board for one change. People read it to see what is being built and how far it got; `build` reads it to dispatch one fresh agent per task. Both read the same single record, `specs/changes/<name>/tasks.md`: there is no second plan file, because two plans drift and nobody knows which one is current.

The formats are not restated here. Read `<skill-base>/../adopt/references/contracts/README.md` first, then `tasks.md` (the task record and who may change which field), `record.md` (the execution contract), `spec.md` (the Detail layer and its phase rules) and `specs-readme.md` (the progress block). When this skill and a contract disagree, the contract wins.

## Principles

- **Phases are the review unit.** The owner reviews and opens one pull request per phase, and the spec lands in `current/` per phase. A phase boundary is a promise: at that point the diff is reviewable and the behaviour can be checked on the real interface.
- **Slice vertically.** A task delivers a behaviour through every layer it needs (data, logic, interface, tests), never one layer for many behaviours. A horizontal task ("all the types", "all the tests") leaves nothing to verify until the last one lands.
- **Thinnest path first.** Integration problems are the expensive ones; a walking skeleton finds them in the first task instead of the last.
- **Every rule reaches a test.** The examples, variation tables and invariants in the spec are the acceptance criteria. A rule no task covers is a rule nobody builds.
- **Keep this session small.** Code lookups go to `Explore` (the read-only lookup role) and come back as paths and one-line notes, not file contents. Read only the `current/` files the spec's Detail blocks target.

## Step 1. Preconditions

1. Find the change: the folder under `specs/changes/` whose name matches the current branch suffix (`<type>/<name>`), or the one the user names. It must hold a `spec.md` the user approved at the end of `specify`. If not, stop and point to `specify`.
2. Read the spec's Open questions. An unticked question whose answer would change scope, phase boundaries or what a task covers blocks planning: stop and point to `specify` to settle it. A question the user agreed can wait for `build` stays open, and every task whose behaviour depends on it ends its Behavior with `(waits on Q<n>)`; `build` blocks such a task until Q<n> is answered. The plan's job is that no other task rests on anything the spec leaves unsettled (the owner check of the `spec.md` contract): one that would goes back to `specify`.
3. If `tasks.md` already exists, this is re-planning, which is a user-approved change: keep every task ID (IDs are never renumbered or reused), keep Status and Evidence of tasks you do not change, give new tasks the next free ID, and never drop a task that has progress without the user saying so.

## Step 2. Survey the code

Dispatch one `Explore` lookup with the spec's examples, tables, invariants and Detail block targets, and ask for: the modules and files each behaviour would touch; the existing test layout and harness, the command that runs one area's tests, and one existing test per behaviour that does the analogous thing; shared contracts several behaviours would depend on (a public type, a wire format, a stored schema, a config key); anything that already implements part of the spec; and, from reading the code around each seam, the hazards (concurrency, cancellation, migrations, configuration-dependent paths, existing tests the change must update, a second code path doing the same thing). It returns paths with one line each. This is what `Files`, `Depends`, `Tests` and `Hazards` are estimated from. Hazards are optional hints, not a requirement: a careful implementer finds them by reading the code, while what the spec leaves unsettled no reading of the code can supply, so Step 1.2 matters more than this survey.

## Step 3. Cut the phases

1. Each phase ends in behaviour that can be verified on the real interface described in `specs/verification.md`. A phase that ends in internal plumbing only gives the owner nothing to check.
2. Size each phase so its diff is reviewable in one sitting, typically three to seven tasks. When a phase is larger, split it into two phases that each end in verifiable behaviour. When it truly cannot be split without leaving a half-built behaviour, it stays one phase and one pull request.
3. Order phases by risk and dependency: the riskiest integration first, polish and secondary variations last.
4. End each phase with `Review at phase end:` listing the example IDs the owner re-checks: the examples this phase delivers, plus earlier ones it could regress.

## Step 4. Write the tasks

1. **T1 is the thinnest end-to-end path**: one minimal case of the core example through every layer, verifiable on the real interface. Later tasks widen it (more parameters, more providers, error cases, streaming), each one an increment on a working system.
2. **Title names the implementation, Behavior names the result.** The title says what is built (`Anthropic adapter parameter translation`); Behavior says what the system can do once it is done, in words the owner can check. If the title needs an "and", it is two tasks.
3. **One task is one behaviour slice.** One commit, crossing modules when the behaviour needs it, its done state fitting the Behavior line plus the items it covers. Split only when two behaviours can fail, ship or need decisions independently; every extra task costs a fresh agent re-reading the same code for no better result.
4. **Depends is the real dependency, not the reading order.** List only tasks whose output this task needs: a shared contract it builds on, code it extends. `build` keeps going on independent tasks while one is blocked, and false dependencies stall it for nothing.
5. **Covers names what the tests come from.** List the E, V and INV IDs the task must satisfy. Its tests are written from those examples; a covered variation table is tested in every cell, even though the owner reads only the cells that differ. A table whose rows or columns are delivered by different tasks (one provider each, say) would make the first task inherit cells a later one delivers: split it in the spec into one table per owning task, each with its own V ID and the same cells, and show the split at the approval gate. An invariant is covered by every task that could break it, not only by the one that introduces it.
6. **Files is the expected area**, from the survey: paths or directories, tests included. It guides the agent's reading; it is not a fence. A project document that a project rule requires to be updated with the behaviour (an assumption in the spec) is in the Files of the task that changes it.
7. **Tests sets the order and the focused gate.** `red first` for a reproducible bug, a change to existing behaviour, or a task covering an invariant; `either order` for a plain addition. Then the focused command and the analogous test to imitate. Add `check before dependents` when later tasks build on a shared contract this task introduces, so `build` has it checked before they start.
8. **Hazards are optional hints** the survey found at this task's seams, `path: what to watch for`, or `none`; never a substitute for settling behaviour in the spec. Start with `migration` or `concurrent state` when the task is one; `build` then gives it to the stronger implementer from the first try.
9. New tasks start as `- [ ]` with `Status: pending` and an empty `Evidence:`; the header gets `Baseline` (the full sha of `git merge-base HEAD <default branch>`), `Branch`, and `Worktree` when the change lives in one. In local mode, where git keeps no `current/`, also copy each `current/` file a Replace or Remove block targets into `specs/changes/<name>/baseline/current/` (keeping copies saved earlier), so the merge script can tell whether another change touched it since.

## Step 5. Assign the Detail blocks

Move every `####` block in the spec's Detail from `### Unassigned` to the `### Phase <N>` whose tasks deliver that behaviour, text unchanged. When a block describes behaviour that spans phases, split it into two blocks (each in final form for its phase, the later one a Replace of the earlier) or place it whole in the later phase. Every phase in `tasks.md` gets a `### Phase <N>` heading under Detail, even one that lands no block, because `land` merges phase by phase. `### Unassigned` ends empty. Splitting a block changes its text: show the user both halves at the approval gate.

## Step 6. Execution contract

Create `record.md` in the contract's shape if it does not exist, and fill the table from `spec.md` and the plan just written: Outcome from the spec's goal, Done when from its examples and the real interface in `specs/verification.md`, Invariants from the spec's Invariants list, delegated and reserved decisions from the spec and the contract example. Propose Limits from the size of the change (retries per example 2 is a sound default for `verify`; implementation tries are fixed at two per brief and are not a limit). On re-planning, keep the approved table unless the new scope changes a row; show any changed row at the gate.

## Step 7. Check

1. Run `python3 <skill-base>/../adopt/scripts/progress.py --root <project root>`. It validates `tasks.md` against the contract (header lines `Baseline` and `Branch`, task line shape, unique task IDs, all seven fields present, `Tests` naming its focused command, Status one of the four states, checkbox matching Status, a `Review at phase end:` line in every phase) and against the spec (every Covers and review ID exists, every example, table and new invariant is covered, every `Depends` ID exists and comes earlier, nothing is left under Unassigned, every phase has its `### Phase <N>` heading) and regenerates the progress block in `specs/README.md` and `handoff.md`. Fix every `file:line` it reports and rerun until it exits 0.
2. Check by hand what the script does not: every task has `Hazards`; every block's text is byte-identical to before the move (unless split and shown to the user); every `Review at phase end:` ID is covered within that phase or earlier.

## Step 8. Approval gate

Show the user the plan in the form the owner reads: per phase, its title, the task titles each with its Behavior line, the examples to re-check; then the execution contract table. Leave Depends, Covers, Files, Tests and Hazards out of the summary, except the tasks marked `check before dependents` or a hazard the owner should know; they are in `tasks.md` for whoever wants them. This is the only approval before `build` runs unattended: ask for approval of the scope, the phase boundaries, the decisions reserved for the user and the limits, take corrections before anything else, and wait for an unambiguous yes; a hedged answer is not approval. Once approved, any later change to phases, titles, Behavior, Depends, Covers, Files, Tests or Hazards is re-planning and needs the user's approval again.

After approval, write `Approved: <YYYY-MM-DD>, phase 1 <hash>, ...` under the contract table, with each phase's hash from `progress.py --root <project root> --hashes <name>` (the version approved: `build` refuses once a phase's approved spec content drifts from it), rerun `progress.py --root <project root>` so `handoff.md` reflects the approval, and commit `tasks.md`, `record.md`, `spec.md`, `handoff.md` and `specs/README.md` together on the change branch, the subject saying what was planned in plain words (`docs(specs): plan parameter dropping`); in local mode nothing is committed. Never push.

## Hand off

End by naming the next skill: run `build`, which starts phase 1 without asking anything, and tell the user they can leave while it runs. Without approval nothing is committed; take the corrections and show the gate again.
