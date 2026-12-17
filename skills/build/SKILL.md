---
name: build
description: Implements the active phase of a planned change by dispatching a fresh implementation agent per task in a disposable worktree, starting unattended because sequence already got the execution contract approved, records gaps and trade-offs in the change's record.md, blocks only the tasks that would stack on an open decision, and ends the phase with a generated handoff and one decision list. Run manually after sequence, and again after answering a phase's decisions; re-invoking resumes at the next task not yet done.
disable-model-invocation: true
---

# /build: implement the active phase, unattended

One stage of the flow (`adopt`, `design`, `specify`, `sequence`, `build`, `verify`, `inspect`, `land`, `weed`). The user approved the execution boundary once, at the end of `sequence`, and may leave; this session orchestrates, fresh agents implement, and the user comes back to a handoff and a decision list instead of a conversation to scroll.

Formats are not restated here. Read `<skill-base>/../adopt/references/contracts/README.md`, then `tasks.md` (which fields `build` may change), `record.md` (the contract, entry shapes, what to record and what not), `handoff.md`, and the "Allowed edits after approval" rule in `spec.md`. When this skill and a contract disagree, the contract wins.

## Principles

- **One approval, then no questions.** `sequence` got `Approved:`; this run never stops to ask. Open questions become record entries and wait for the phase-end list. No loop or goal mechanism of the harness is needed: the run is this instruction, and re-invoking it resumes from the files.
- **The exit condition is fixed before the run.** The contract's `Done when` is set at approval and never relaxed to declare completion. A plateau is a reason to stop and report, not to lower the bar.
- **One active phase.** Work only on the lowest phase not yet landed; phase N+1 never starts before phase N's pull request is merged.
- **Fresh agent per task, disposable checkout per attempt.** A reused agent makes every later call more expensive; a worker that writes only in its own worktree can never damage the main checkout's uncommitted bookkeeping.
- **Small fixes ride along.** A worker that notices a small unrelated problem (a typo, a stale comment, a dead import) fixes it in its commit and lists it in its report, without asking; only a fix that changes externally observable behaviour becomes a decision, as in Step 4.
- **Check the work, not the narration.** A task counts only when the repo shows its commit and the gate passes on it. Never ask a worker to re-check its own work as a substitute for `verify`: a self re-check does not find its own root cause.
- **Implemented is not done.** Only `verify` checks a task against the real interface; `build` never ticks a checkbox.
- **The files are the memory.** A new session resumes from `handoff.md`, `tasks.md` and `record.md`, never from conversation.

## Step 1. Preconditions

1. **Change and branch.** The current branch is `<type>/<name>` and matches the `Branch:` line of `specs/changes/<name>/tasks.md` (inside the `Worktree:` when one is named). Otherwise stop and point to `specify`, which opens or resumes the change.
2. **Clean tree.** `git status --porcelain` prints nothing. Changes only under `specs/changes/<name>/` and in `specs/README.md` are an interrupted run's bookkeeping: continue with them. Anything else: stop and ask the user to commit or stash; never stash for them.
3. **Plan approved and valid.** `record.md` has an `Approved:` line under its execution contract, `tasks.md` was committed by `sequence` (in local mode, which commits nothing, that it exists), and `python3 <skill-base>/../adopt/scripts/progress.py --root <project root> --check` exits 0; run `progress.py --root <project root>` first when an interrupted run left bookkeeping dirty, and always in local mode, where git cannot see it. Then compare the active phase's hash on the last `Approved:` line with what `progress.py --root <project root> --hashes <name> --phase <N>` prints now: a difference that no decided entry's `Written to` explains means the plan no longer matches its spec. Otherwise stop and point to `sequence`. Nothing is asked here.
4. **Delegation available.** This skill needs a subagent tool. Without one, stop and say so; never implement the tasks inline in this session.
5. **Active phase.** The active phase is the lowest `### Phase <N>` under Detail in `spec.md` not marked `(landed <date>)`. An argument naming another phase is refused: say which phase is active and that a later phase waits until it lands. When an earlier phase is marked landed, its pull request must be merged and `land` must have moved the branch: the `## Pull requests` line of phase N-1 in `record.md` ends with `merged <sha> on <date>` (written by `land` once `gh` confirmed it) and `git merge-base --is-ancestor <that sha> HEAD` succeeds. Otherwise stop: tell the user to merge the previous phase's pull request and run `land` again.
6. **Answers.** When the user answers pending decisions, run Step 2 now; an answer may return tasks to `pending`. Then, if the active phase has no task in `pending`, run Step 6 (which commits the answers) and report the next step its `handoff.md` names; never move on to a later phase.
7. **Gate command.** Find the project's full gate once (build, lint, tests) from the Tests section of `specs/verification.md`, else from its agent instructions, task runner or CI config, and use that exact command in every brief; a task's focused gate is the command in its `Tests` field. Never invent one. Check once that a second worktree can be created as in Step 3.4 and the gate runs there with the same result as in the main checkout. If not (a shared build directory, an untracked env file, an absolute path), stop and say what failed: unattended work needs isolation. In-place mode is used only when the user explicitly asks for it in this session.

Limits: time is tracked by this session (`date +%s` at the start of the run). Attempts are counted from the files, so they survive an interruption: a task's used tries are its `record.md` entries with an `Attempt:` line under its highest `Attempt: brief <b>`, except `discarded` ones (`record.md` contract); a try `verify` rejected stays used. Spend is enforced by the project's own configuration where it has one (a provider budget, a cap in `specs/verification.md`); otherwise report spend as a best estimate and say it is one. Each limit applies to one run unless its row says otherwise.

## Step 2. Process answers first

Runs from Step 1.6, before any task, whenever the user answers pending decisions (in the invoking message or before the run). Skip a decision `inspect` asked (a finding reads `asked (R<n>)` in `review/phase-<N>.md`): `inspect <N>` closes it. Skip one `verify` recorded that the user answered "the spec is wrong": `specify` closes it, so name `specify` as the next step.

1. Write the conclusion into `spec.md` at the place the answer governs: a section, or a block of a phase not yet landed. A landed block changes only through a new Replace block in a later phase; that is re-planning, so point to `sequence`.
2. Fill `Answer` and `Written to`, then set the heading to `decided`. A decision is not decided until `Written to` names where it lives.
3. On an answer "the code is wrong", first record the rejection on each named task's latest attempt as the result precedence of `tasks.md` says, even while another decision keeps that task blocked. Then set each task the decision names to the state that precedence gives; one back in `pending` after a `verify` failure runs as its next counted try, its brief carrying the failure entry and its `run-<k>/` evidence. A task blocked on an attempt returns to `pending` once the user names a new approach; that direction goes into the next brief.
4. `Acted: yes` decisions the user did not answer stay pending; `land` closes them in bulk at the phase boundary. An objection to one already built means rework: point to `sequence` for a task, since `build` cannot reopen an implemented one.
5. A newly settled term goes into `specs/glossary.md` before it appears anywhere else.

## Step 3. Task loop

Strictly one task at a time, in the active phase. Repeat:

1. **Pick** the next task of the phase, in file order, whose Status is `pending`, that no pending `Acted: no` decision names (the result precedence of `tasks.md`), and whose Depends are all `implemented` or `verified`. A task `verify` sent back after a failed example is picked like any other; one that waits on an unticked `Q<n>` is blocked as Step 4 says instead. None left: go to Step 5.
2. **Resume check.** Remove any task worktree an interrupted run left (`git worktree list`), saving its work as a failed attempt first (step 7). When the task's latest `attempt` entry still reads `Result: dispatched` and its saved report (step 5) names a commit that is in HEAD's history but not in the task's `Commits:`, it went through acceptance but not bookkeeping: run the checks of steps 5 and 6 on it in a fresh worktree at that commit, then go to step 8. Never search commit messages for it.
3. **Choose the role.** The try is one more than the used tries; a third is never dispatched (Attempts, below). Try 1 of a brief goes to `too-te` (the default implementer: one task, local implementation choices made freely and reported); try 2 goes to `sai-hu` (the role for integration, diagnosis and second attempts) with the first try's report and failure evidence. A task whose `Hazards` names `migration` or `concurrent state` goes to `sai-hu` from try 1. Pass no model parameter; the role's own definition decides. If the role is not installed, dispatch a general agent with the role's one-line contract prepended and note `(fallback: general)`.
4. **Worktree, brief, dispatch.** Note the start commit (`git rev-parse HEAD`) and create the attempt's checkout outside the main one: `git worktree add --detach <temp dir>/T<n> <start>`; if that fails, stop (Step 1.7). Fill `<skill-base>/references/worker-brief.md`: the worktree and main checkout paths (the worker reads `specs/` there, whose bookkeeping may be uncommitted), the task's Behavior with its covered examples and table rows copied in, paths for everything else (invariants, `current/` files, related record entries, earlier attempt patches, for a task back from `verify` the failed example's `attempt` entry and its `run-<k>/` evidence, a failure in an earlier, landed phase's example included), the analogous test, hazards and gates. The fix is a new commit. Write the try's `attempt` entry (`Result: dispatched`) to `record.md`, then dispatch one fresh agent; never reuse one.
5. **Check the worktree.** Save the worker's report to `verification/scratch/T<n>-attempt-<k>-report.md` first, so an interrupted acceptance can resume. Exactly one new commit since the start commit, its message free of task, example and decision ids and of spec references, nothing under `specs/` in it, and `git -C <worktree> status --porcelain` empty. Run the full gate yourself in the worktree with output to the main checkout's `specs/changes/<name>/verification/scratch/gate-T<n>.log` and read only the exit status and the failing test names. Failures that also fail at the start commit are pre-existing: record them as a flaky or pre-existing entry and go on.
6. **Read before accepting.** Read the report's `Gaps and assumptions` and the commit's diff stat, then the test hunks. Every removed or weakened assertion and every changed fixture needs a justification in the report; one without fails the attempt. Every choice in `Gaps and assumptions` about externally observable behaviour becomes a `record.md` decision (Step 4) before the commit is accepted, never a silent pass, because this is where unsettled product decisions show before any test runs; a costly one discards the attempt as Step 4 says. When the task's `Tests` field says `check before dependents`, dispatch `kiam-tsa` (the independent verifier role; it edits no source) on the worktree's commit with the task's covered items and hazards. A finding that cites a spec line or a regression fails the attempt; a question about behaviour the spec does not settle is a decision that blocks the task (Step 4), never a failed attempt.
7. **Failed attempt.** A missing or extra commit, a stray change, a failing gate, an unjustified test change, a stacking choice or a stopped worker: in the worktree run `git add -A` and save `git diff --cached <start>` (committed and new files alike) to `scratch/T<n>-attempt-<k>.patch`, fill the try's entry (`Result: failed`, what was learned, the patch path), then `git worktree remove --force <worktree>`. Nothing in the main checkout is cleaned, restored or reset.
8. **Accept.** Bring exactly that commit onto the change branch (`git merge --ff-only <sha>`; `git cherry-pick <sha>` if the tip moved) and run the task's focused gate on the resulting tree; on failure undo it with `git reset --keep HEAD~1` and handle it as step 7. Remove the worktree, set `Status: implemented`, append the sha to `Evidence` and `<sha> <patch-id>` to `Commits:` (the `tasks.md` rule), and set the entry's `Result: accepted <sha>`; the checkbox stays `[ ]`. Record the report's entries in `record.md`, each with the next free `R<n>`, after the filter in Step 4.
9. **Explain once.** On accepting the first task that covers the key example (E1, else the phase's first example), copy the report's key example lines (before, now, `file:line`, test, what has not run on the real interface) under a final `## Notes` heading of `handoff.md`, which the progress script keeps. No separate document, no wait for the owner.

In-place mode, only when the user explicitly asked for it in this session: the worker works in the main checkout (both brief paths name it), tasks stay sequential, and a failed attempt is saved and reverted without touching the bookkeeping: `git add -A -- . ':!specs'`, save `git diff --cached <start> -- . ':!specs'` as the patch, then `git restore --source=<start> --staged --worktree -- . ':!specs'` and `git reset --keep <start>`. Never `git reset --hard`; it would erase the uncommitted record.

Attempts. A brief gets at most two tries, `too-te` then `sai-hu`, each in a fresh agent and worktree. When a failure shows the brief lacked information (a wrong path or symbol, an unsettled rule), do not retry: record a `decision` with `Acted: no`, mark the try `discarded, R<n>`, set `blocked (R<n>)`, and leave the fix to planning. A brief rewritten after an answer starts a new sequence: its first `attempt` entry carries the next brief number and says what changed. After two used tries, the second failed here or rejected by `verify`, the task stops: set `blocked (R<n>)` on the last attempt entry and continue with independent tasks. A stronger tier than `sai-hu` is used only when the user decides it in a recorded decision. Never widen the task's done conditions, and never finish it inline.

## Step 4. Trade-offs and findings

Classify each reported gap and unsettled choice with one question: if the user did not know this, would the system silently behave differently from what they believe? Yes is product behaviour. No splits into a system invariant (security, privacy, resource limits, spend, eval validity) and implementation freedom.

Behaviour observable from outside that the brief did not settle is product behaviour, never implementation freedom.

- **Product behaviour, cheap to reverse** (nothing later builds on it): the worker proceeded on its recommendation; record a `decision` with `Acted: yes` and a `Why` the user can judge by scanning.
- **Product behaviour, costly to reverse** (an external format or contract, a stored data shape, a key invariant), or anything in the contract's reserved decisions: record a `decision` with `Acted: no`, discard the attempt (patch kept as evidence, `Result: discarded, R<n>`; not a used try, since the answer starts a new brief), and set `blocked (R<n>)` on that task and the tasks that would build on it. Continue with independent tasks. If a worker already committed such a choice, treat it the same way.
- **Invariant violation**: fixed in the task, never deferred and never a decision. Only a request to relax an invariant is recorded, as a `system invariant` decision with `Acted: no`.
- **Implementation freedom**: not recorded.
- A task whose Behavior says `(waits on Q<n>)` while Q<n> is unticked is not dispatched: record the question as a `decision` with `Acted: no` and set `blocked (R<n>)`; a worker would only guess it.

Record only what the record contract lists: failed approaches, assumptions, flaky tests or tools, behaviour-level gaps, stuck conditions. Not every action, not work that went to plan, not naming or helper splits.

## Step 5. Stop rules

Stop dispatching and go to Step 6 when any holds: no task of the phase is runnable (all implemented, or the rest blocked or waiting on blocked dependencies); a time or spend limit is reached; the gate breaks on a commit already counted. Keep every completed task; nothing done is rolled back to make the stop tidy.

## Step 6. Phase end

Every run ends here, whether the phase finished or stopped.

1. Run `python3 <skill-base>/../adopt/scripts/progress.py --root <project root>`; it regenerates the progress block and `handoff.md`, reading the working tree's `spec.md`, so an answer just written there already routes to `verify`. Fix any `file:line` it reports. Add a line or two to the `## Notes` section at the end of `handoff.md` only for what no file records (an environment quirk, a suspicion not yet an entry).
2. Commit `tasks.md`, `record.md`, `handoff.md`, `spec.md` and `specs/glossary.md` if touched, and `specs/README.md`, with a subject that says what the bookkeeping records in plain words (the commit rule of the contracts README), for example `docs(specs): record parameter translation progress`; in local mode nothing is committed. Never push.
3. Send the user one message:
   - First, the key example explanation from `## Notes`, when there is one.
   - Status: tasks implemented, blocked and why, limits used (time, attempts, spend, saying which figures are estimates).
   - Pending `Acted: no` decisions first, each with what was found in example form (the spec said X, the run showed Y), the options, the recommendation, and an explanation the user can follow without the code.
   - Then the `Acted: yes` decisions, one line each, to scan; those not objected to are closed by `land`.
   - Open assumptions worth a look.
   - The next step, as `handoff.md` names it.

## Context discipline

This session receives summaries and paths only: never worker transcripts, raw test output or large code excerpts. It reads the parts of the spec the current task needs (its covered items by ID, the contract), not the whole spec or the whole record. Gate output goes to a scratch file and is read by exit status and failing names.

## Hand off

The next step is the one the generated `handoff.md` names, always for the active phase:
- Every task of the phase implemented: run `verify` for phase <N> in a fresh session, which starts from `handoff.md` and the pending entries of `record.md`.
- Decisions pending, or tasks blocked after two tries: answer them (naming a new approach for a blocked task), then run `build` again in a fresh session; it resumes at the next task not yet done. A decision `inspect` asked is answered by re-running `inspect <N>` instead.
- Stopped on a time or spend limit: run `build` again; it resumes with the attempt counts in `record.md`.
- Stopped because the previous phase is not merged, or isolation failed: finish `land` and merge, or fix the worktree problem, then run `build` again.
- `Approved:` missing, the phase's approved spec changed since it, or an answer needs re-planning: run `sequence`.
- Every task already implemented or verified: the step `handoff.md` names (`verify`, `inspect <N>` or `land`).
