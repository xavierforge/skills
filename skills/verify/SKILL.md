---
name: verify
description: Verifies one implemented phase of a change against the project's real interface, running every example the phase covers in an isolated instance with redacted evidence, sorting results into passed, failed, blocked or inconclusive, recording them in tasks.md and the phase verification file, and handing the user copy-paste steps to re-check by hand. Run manually in a fresh session after build finishes a phase and before review.
disable-model-invocation: true
---

# /verify: prove a phase on the real interface

One stage of the flow (`design`, `spec`, `plan`, `build`, `verify`, `review`, `land`, `retro`). Tests passing is not the claim; the claim is that the behaviour each example describes happens on the interface a user touches. The agent runs every example first and saves the evidence, then the user re-checks by hand with the same steps. Each example serves three times: the user read it before building, `build` turned it into a test, and here it is the re-check step.

The formats are not restated here. Read `<skill-base>/../adopt/references/contracts/README.md` first, then `verification-phase.md` (the phase file and the four results), `verification-instructions.md`, `tasks.md` (verify owns `verified`, the return to `pending` after a failed example, the checkbox and result paths in Evidence), `record.md`, and the Examples part of `spec.md` (Observe, Precondition). When this skill and a contract disagree, the contract wins.

## Principles

- **Real interface or no verdict.** A mock run is never `passed`. When the real interface cannot be reached, the result is `blocked` or the run stops; never fall back to mocks silently, because a plausible mock output is exactly how an unproven task gets marked done.
- **Look where the example says.** Every example names its observation point. A successful response alone proves nothing when the claim is about what was sent upstream; the provider may have ignored the field itself.
- **Precondition before expectation.** When the behaviour under test did not happen (the model made no tool call), the step tested nothing: the result is `inconclusive`, not `passed`.
- **Evidence is redacted and committed; raw output stays in scratch.** Secrets in a committed file cannot be taken back.
- **Scripts count, the verifier judges.** Scripts own compilation, the suite, coverage bookkeeping, evidence existence and freshness (`progress.py --check`, the project's gate). Every result is judged by `kiam-tsa` (the independent verifier role: reads and runs anything, may add test and scratch files, never edits source), which opens the decisive evidence itself; a summary, a worker's or a script's, is never evidence.
- **Keep this session small.** Run in a fresh session, never the one that ran `build`: every verification call would pay for its context. Mechanical runs go to `too-te` (the cheap implementer role for fully specified work); this session receives results and paths, not raw output. One `kiam-tsa` pass per phase; the only earlier check is the one `build` runs on a task whose `Tests` line `plan` marked `check before dependents`.

## Step 1. Load the phase

1. Find the change from the branch `<type>/<name>`: `specs/changes/<name>/`. No `specs/` folder: stop and point to `adopt`.
2. Pick the phase: the argument if given, else the earliest phase in `tasks.md` with a task in Status `implemented`. None: say there is nothing to verify and stop. Tasks of that phase still `pending` or `blocked (R<n>)` are listed as not covered by this run. A named phase whose tasks are already `verified`, given without a pasted user re-check (Step 10), is a re-run after its code or approved spec changed (the freshness check of `verification-phase.md` fails): it runs every example again, as a new run, and rewrites the phase file.
3. Read `handoff.md`, the phase's tasks, the pending entries of `record.md`, the execution contract's Limits (spend, retries per example), and `specs/verification.md`.
4. From `spec.md`, read only the examples, variation tables and invariants named by the tasks' `Covers` and by the phase's `Review at phase end:` line. That line may name examples of earlier phases; they are re-run as regression checks.

## Step 2. Name the kind of change

Write `Change kind:` before anything runs.

- `behavior change`: the examples are the acceptance criteria. A change with no external behaviour (refactor, weeding) is this kind too; its examples are written toward the next developer, and every existing example must give unchanged results.
- `performance claim` (the agent is better, faster, cheaper): an experiment conclusion. Tell the user that passing examples prove only that the system runs, not that it improved; proving the claim needs a preregistered threshold, an unchanged control arm on the same tasks, deterministic checks first, blind judging for subjective scores, and treating a gap inside noise as inconclusive. This version records the distinction and verifies the behaviour only.

## Step 3. Check the verification instructions can run

Confirm `specs/verification.md` has every section filled for this interface: Launch with a readiness and version check, Authorization, Drive, Observe, Evidence, Cleanup. If a section is `Not yet runnable` or missing for what this phase needs, stop and say exactly what is missing and the command that would need it. It is fixed in the project, through `adopt` or by hand, not improvised here.

Check authorization without printing a secret, as Authorization describes. A missing key or authorization does not stop the run: the examples that need it become `blocked`, everything else still runs.

## Step 4. Agent run

Write one exact script and dispatch `too-te` with it. The script, in order:

1. **Launch isolated.** Record `git rev-parse HEAD` as the Verified head, then build and start an instance per Launch from it, on a port and data directory that cannot collide with anything the user runs. Record each PID or handle in `verification/scratch/`.
2. **Ready and right.** Run the readiness check, then confirm the instance is this build (`git rev-parse --short HEAD`) with this config. A process that answers on a port is not proof it is the right one.
3. **Drive each example.** For each E, each row of a V table, and each INV counterexample of the phase, plus the earlier examples listed for re-check (the regression re-run): send exactly what the example says through Drive, check the Precondition first, then read the named observation point through Observe. Raw output goes to `verification/scratch/`; a redacted copy per step goes to `verification/phase-<N>/run-<k>/` per Evidence, `k` being one more than the highest run folder of the phase.
4. **Retry only an unmet precondition**, up to the contract's retries per example, each attempt saved. Never retry a contradicted expectation until it passes: that hides a real failure.
5. **Suite.** Run the Tests commands of `specs/verification.md` (they hold the tests `build` made from earlier examples) with output to `run-<k>/suite.txt`.
6. **Report**, per example: id, precondition held (`yes`, `no`, `n/a`), evidence path; the suite's exit status and failing test names; any step of `specs/verification.md` that failed or needed a change; the exact handles it started. No verdicts.

## Step 5. Independent verifier

Dispatch one fresh `kiam-tsa` with paths only: the phase's E, V and INV ids in `spec.md`, the run folder, the Verified head, the tests the task commits added for those ids. Never `too-te`'s report lines or `build`'s record. It reports, and this session copies its verdicts unchanged:

1. **Results.** For each example, open the decisive evidence at the example's observation point and assign the contract's result. A suite failure is a regression: the `suite` row is `failed`. For a change with no external behaviour, any difference from the earlier phase file is `failed`.
2. **Tests relied upon.** For each test an example's evidence rests on, whether its assertion could fail if the behaviour were wrong; one that could not proves nothing, and its example is `inconclusive`.
3. **One invariant traced** across every caller that reaches it, naming the guard on each path.
4. **One counterexample of its own choosing** against the phase's rules, run and recorded as the `counterexample` row. A test it writes for this runs in an isolated checkout (`git worktree add --detach <temp dir>/verify-<N> <Verified head>`, removed afterwards), never the main one; its patch goes to `verification/scratch/`.
5. **Regression probe.** For each path the phase's diff touches, compare behaviour at the merge base with the default branch (the code before this phase) and at the Verified head, even where the spec is silent, each in an isolated checkout like the one above; tests miss exactly these. A difference no spec line asks for is a regression: the `counterexample` row is `failed` and names it. The paths compared go on the `Verifier:` line.

Every finding cites a spec line (example, table row, invariant, Detail block) or such a regression. A concern that rests on behaviour the spec does not settle is not a failure to fix: it is reported as a question for the owner.

## Step 6. Write the phase file

Write `verification/phase-<N>.md` in the contract's shape: Verified head, Change kind, Environment, Prepared and Untouched, Tested, then the user's steps, then Results.

The steps are what the user will run, so they meet the contract fully: everything prepared beforehand (build, config, test files in `verification/scratch/`), steps that start with launching the user's own instance and its readiness and right-build check, read every observation point the example names without filtering away status or trace, and end with teardown, numbered steps each with one self-contained command block (`cd`, env vars, no blanks to fill), the expected result right after each step, a short query output plus a small Field / Expected / Also passes table, and a closing line on which steps to paste back and what to attach on failure. Write each expectation as the example's own words, so a difference reads directly as "the spec said X, the run showed Y".

Results has one row per example, table row and invariant of this run, plus the `suite` and `counterexample` rows, `blocked` rows saying what they need; the `Verifier:` line records Step 5.2 and 5.3; then every `User re-check:` line of the previous file, carried forward unchanged while `git diff --quiet <its sha> -- specs/verification.md` exits 0 and dropped once the instructions changed. Then scan every file under `verification/phase-<N>/run-<k>/` for secret patterns (`Authorization:`, `Bearer `, `x-api-key`, key prefixes such as `sk-`, private key headers, and the literal key values from the Authorization source, matched without printing them). Any hit: stop, do not stage, fix the redaction step in `specs/verification.md` and re-redact.

## Step 7. Update the task record

The gate, checked on the phase file just written; a missing row is a failure:

- [ ] a Results row for every E, V and INV id in the phase's tasks' `Covers` and in its `Review at phase end:` line (earlier phases' ids there are the regression re-run), each `passed`;
- [ ] the `suite` and `counterexample` rows `passed`;
- [ ] when the contract requires the owner's first-use replay, a `User re-check:` line ending `no differences`.
Gate holds: every task of the phase becomes `verified`, checkbox `[x]`, with the result path (`verification/phase-<N>.md#E<n>`) appended to Evidence. Gate fails: no task becomes `verified` in this run; each failed item is handled below.
- A `failed` example becomes a `record.md` entry in the example's own form: the spec said X, the run showed Y, with the evidence path (the `run-<k>/` folder, which stays on disk after later runs). When the code is wrong, it is an `attempt` entry for the task, and the task goes back to `pending` (checkbox cleared, result path appended to Evidence) so `build` picks it up with that entry. When it is not clear whether the example or the code is wrong (the example may ask for behaviour that cannot or should not hold), it is a `decision | pending` for the user, class `product behavior`, `Acted: no, blocked <T id>`, with options and a recommendation, and the task becomes `blocked (R<n>)` with the result path appended; never re-specify silently.
- A failed re-check of an earlier, landed phase's example is a regression of this phase: the `attempt` entry goes to the task of this phase whose change touches that behaviour (when unclear, the most recently implemented task of the phase), and that task returns to `pending`. A landed phase's task is never reopened.
- Otherwise (`inconclusive` or `blocked`) Status stays `implemented` and the result path is appended to Evidence; Evidence is append-only.
- A failed `suite` or `counterexample` row is an `attempt` entry for the task whose change it implicates, handled like a failed example. A verifier question about unsettled behaviour is a `decision | pending` (`Acted: no, blocked <T id>`), never an `attempt`: a "risk" handed to an implementer as a fix regresses what works, so no code changes until the owner answers. An `inconclusive` result after the retry limit is recorded with what was tried, so the next run does not repeat it.

## Step 8. Fix the verification instructions, only on failure

When a step of `specs/verification.md` failed or drifted from what actually worked in this run, correct that step in the same change, rerun it, and note it in the summary. Change nothing else in it, and never sweep it periodically: the file is updated when the interface changes or a step fails.

## Step 9. Clean up, record, commit

1. Run Cleanup for exactly the handles this run recorded; never by process name, since a name match kills the user's own instances. Confirm afterwards that the evidence under `verification/phase-<N>/run-<k>/` and everything the user's steps use still exist.
2. Run `python3 <skill-base>/../adopt/scripts/progress.py --root <project root>`, which also regenerates `handoff.md`, then `--check`.
3. Stage only this run's files (the phase file, its evidence, `tasks.md`, `record.md`, `handoff.md`, `specs/README.md`, and `specs/verification.md` if Step 8 changed it) and make one commit: `test(specs): record phase <N> verification for <name>`. Never push.

## Step 10. Hand over to the user

Give the user the phase file's path and, in a few lines: which steps to run, what each expected output means and which different values still pass, what to stop afterwards, and which steps to paste back. List the `blocked` steps with what they need, so the user can authorize them or run them.

When the user pastes results back (in this session, or by re-running `verify <N>` with the paste), add a `User re-check:` line under Results: the date, `verification.md at <short sha>` (`git log -1 --format=%h -- specs/verification.md`, the instructions the user replayed), then each difference, or `no differences`. During the first use of the flow the user re-checks everything independently, so mark each difference `(agent run caught it: yes | no)` as the contract shows; that tally decides later which checks can skip the user. Handle each difference like an agent failure (Step 7; a task already `verified` has its checkbox cleared and returns to `pending` when the code is wrong, `blocked (R<n>)` when it is a decision, otherwise `implemented`), check the gate again, then run Step 9 again with the commit `test(specs): record user re-check of phase <N> for <name>`.

## Hand off

End by naming exactly one next step, the first that applies:

- `specs/verification.md` cannot run this phase (Step 3): `adopt`, or the user fixes it by hand, then `verify <N>`.
- A task went back to `pending`: `build`, naming the task ids and their `attempt` entries.
- A failure was recorded as a pending decision: the user answers it, then `build` when the code is wrong, or `spec` when the example is. Otherwise, a `blocked` or `inconclusive` row remains: the user supplies what it names, then `verify <N>`.
- Only the first-use `User re-check:` line is missing: the user runs the steps and pastes them back with `verify <N>`.
- Gate holds: `land` when `review/phase-<N>.md` has `Outcome` not `open` and its `Reviewed head` covers the code (a re-run after a review fix), else `review <N>`.
