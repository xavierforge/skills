---
name: verify
description: Verifies one implemented phase of a change against the project's real interface, running every example the phase covers in an isolated instance with redacted evidence, sorting results into passed, failed, blocked or inconclusive, recording them in tasks.md and the phase verification file, and handing the user copy-paste steps to re-check by hand. Run manually in a fresh session after build finishes a phase and before review.
disable-model-invocation: true
---

# /verify: prove a phase on the real interface

One stage of the flow (`design`, `specify`, `sequence`, `build`, `verify`, `inspect`, `land`, `weed`). Tests passing is not the claim; the claim is that the behaviour each example describes happens on the interface a user touches. The agent runs every example first and saves the evidence, then the user re-checks by hand with the same steps. Each example serves three times: the user read it before building, `build` turned it into a test, and here it is the re-check step.

The formats are not restated here. Read `<skill-base>/../adopt/references/contracts/README.md` first, then `verification-phase.md` (the phase file and the four results), `verification-instructions.md`, `tasks.md` (verify owns `verified`, the return to `pending` after a failed example, the checkbox and result paths in Evidence), `record.md`, and the Examples part of `spec.md` (Observe, Precondition). When this skill and a contract disagree, the contract wins.

## Principles

- **Real interface or no verdict.** A mock run is never `passed`. When the real interface cannot be reached, the result is `blocked` or the run stops; never fall back to mocks silently, because a plausible mock output is exactly how an unproven task gets marked done.
- **Look where the example says.** Every example names its observation point. A successful response alone proves nothing when the claim is about what was sent upstream; the provider may have ignored the field itself.
- **Precondition before expectation.** When the behaviour under test did not happen (the model made no tool call), the step tested nothing: the result is `inconclusive`, not `passed`.
- **Evidence is redacted and never committed; raw output stays in scratch.** Run output only bloats the repository, and a local file gets shared too, so it is redacted anyway.
- **Scripts count, the verifier judges.** Scripts own compilation, the suite, coverage bookkeeping, evidence existence and freshness (`progress.py --check` and `--gate`, the project's gate). Every result is judged by `kiam-tsa` (the independent verifier role: reads and runs anything, may add test and scratch files, never edits source), which opens the decisive evidence itself; a summary, a worker's or a script's, is never evidence.
- **Keep this session small.** Run in a fresh session, never the one that ran `build`: every verification call would pay for its context. Mechanical runs go to `too-te` (the cheap implementer role for fully specified work); this session receives results and paths, not raw output. One `kiam-tsa` pass per phase; the only earlier check is the one `build` runs on a task whose `Tests` line `sequence` marked `check before dependents`.

## Step 1. Load the phase

1. Find the change from the branch `<type>/<name>`: `specs/changes/<name>/`. No `specs/` folder: stop and point to `adopt`. In tracked mode, when `git check-ignore -q specs/changes/<name>/verification/phase-1/run-1/x` fails, the run folders are not ignored: stop and point to `adopt`, whose re-run adds the line.
2. Pick the phase: the argument if given, else the earliest phase in `tasks.md` with a task in Status `implemented`. None: say there is nothing to verify and stop. Tasks of that phase still `pending` or `blocked (R<n>)` are listed as not covered by this run. A named phase whose tasks are already `verified`, given without a pasted user re-check (Step 10), is a re-run after its code or approved spec changed (the freshness check of `verification-phase.md` fails): it runs every example again, as a new run, and rewrites the phase file.
3. Read `handoff.md`, the phase's tasks, the pending entries of `record.md`, the execution contract's Limits (spend, retries per example), and `specs/verification.md`.
4. From `spec.md`, read only the examples, variation tables and invariants named by the tasks' `Covers` and by the phase's `Review at phase end:` line. That line may name examples of earlier phases; they are re-run as regression checks.

## Step 2. Name the kind of change

Write `Change kind:` before anything runs.

- `behavior change`: the examples are the acceptance criteria. A change with no external behaviour (refactor, weeding) is this kind too; its examples are written toward the next developer, and every existing example must give unchanged results.
- `performance claim` (the agent is better, faster, cheaper): an experiment conclusion. Tell the user that passing examples prove only that the system runs, not that it improved; proving the claim needs a preregistered threshold, an unchanged control arm on the same tasks, deterministic checks first, blind judging for subjective scores, and treating a gap inside noise as inconclusive. This version records the distinction and verifies the behaviour only.

## Step 3. Check the verification instructions can run

Confirm `specs/verification.md` has every section filled for this interface: Launch with a readiness and version check, Authorization, Drive, Observe, Evidence, Cleanup. A section missing, or `Not yet runnable` only because no interface existed yet (greenfield), is bootstrapped here with `adopt`'s run-before-writing procedure (its Step 5): `too-te` runs the commands for real in a throwaway directory, only the ones that succeeded are written, then this run continues with them. A section the bootstrap could not make run for a reason other than a missing key or account: stop and say exactly what is missing and the command that would need it.

Check authorization without printing a secret, as Authorization describes. A key, account or authorization this session lacks never stops the run: the rows of the checks that need it become `blocked`, naming what they need, and every unaffected check still runs.

## Step 4. Agent run

Write one exact script and dispatch `too-te` with it. The script, in order:

1. **Launch isolated.** Record `git rev-parse HEAD` as the Verified head, then build and start an instance per Launch from it, on a port and data directory that cannot collide with anything the user runs. Record each PID or handle in `verification/scratch/`.
2. **Ready and right.** Run the readiness check, then confirm the instance is this build (`git rev-parse --short HEAD`) with this config. A process that answers on a port is not proof it is the right one.
3. **Drive each example.** For each E, each row of a V table, and each INV counterexample of the phase, plus the earlier examples listed for re-check (the regression re-run): send exactly what the example says through Drive, check the Precondition first, then read the named observation point through Observe. An invariant a type makes impossible, which no outside input can reach, is evidenced instead by the violating code failing to compile plus the check of its callers, saved to `run-<k>/`. Raw output goes to `verification/scratch/`; a redacted copy per step goes to `verification/phase-<N>/run-<k>/` per Evidence, `k` being one more than the highest run folder of the phase.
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

Write `verification/phase-<N>.md` in the contract's shape: Verified head, Spec hash (the phase's line from `progress.py --root <project root> --hashes <name> --phase <N>`), Change kind, Environment, Prepared and Untouched, Tested, then the user's steps, then Results.

The steps are what the user will run, so they meet the contract fully: everything prepared beforehand (build, config, test files in `verification/scratch/`), steps that start with launching the user's own instance and its readiness and right-build check, read every observation point the example names without filtering away status or trace, and end with teardown, numbered steps each with one self-contained command block (`cd`, env vars, no blanks to fill), the expected result right after each step, a short query output plus a small Field / Expected / Also passes table, and a closing line on which steps to paste back and what to attach on failure. Write each expectation as the example's own words, so a difference reads directly as "the spec said X, the run showed Y".

Results has one row per example, table row and invariant of this run, plus the `suite` and `counterexample` rows, `blocked` rows saying what they need; the `Verifier:` line records Step 5.2 and 5.3; then every `User re-check:` line of the previous file that still counts under the contract's carry-forward rule (instructions unchanged, and code and approved spec content unchanged since the head it names), unchanged; drop the rest. Then scan every file under `verification/phase-<N>/run-<k>/` for secret patterns (`Authorization:`, `Bearer `, `x-api-key`, key prefixes such as `sk-`, private key headers, and the literal key values from the Authorization source, matched without printing them). Any hit: stop, do not stage, fix the redaction step in `specs/verification.md` and re-redact.

## Step 7. Update the task record

First record every result, then set each task's state once, by the result precedence of `tasks.md`: every failure and every question gets its own entry below, and a decision outranks a code failure, which outranks promotion. Each verifier question about behaviour the spec does not settle becomes a `decision | pending` (`Acted: no, blocked <T id>`), never an `attempt`, and that task becomes `blocked (R<n>)` even when all its rows passed: a "risk" handed to an implementer regresses what works, so no code changes until the owner answers. Then the gate, on the phase file just written: `python3 <skill-base>/../adopt/scripts/progress.py --root <project root> --gate <name> --phase <N>` (its checks are listed in `verification-phase.md`; a `blocked` task fails it). Its exit status decides, never a reading of the file. Gate holds, the promotion: every task of the phase not yet `verified` becomes `verified`, checkbox `[x]`, with the result path (`verification/phase-<N>.md#E<n>`) appended to Evidence. Gate fails: no task becomes `verified` in this run; each failed item is handled below.
- A `failed` example becomes a `record.md` entry in the example's own form: the spec said X, the run showed Y, with the evidence path (the `run-<k>/` folder, which stays on disk until the change lands). When the code is wrong, it is an `attempt` entry for the task, the task's latest `Attempt:` entry gets `Result: rejected by verify, R<n>` (that try stays used, so `build` moves to the next tier), and the task goes back to `pending` (checkbox cleared, result path appended to Evidence) unless a decision blocks it, when it stays `blocked (R<n>)` and the entry is kept for `build`. When it is not clear whether the example or the code is wrong (the example may ask for behaviour that cannot or should not hold), it is a `decision | pending` for the user, class `product behavior`, `Acted: no, blocked <T id>`, with options and a recommendation, and the task becomes `blocked (R<n>)` with the result path appended; never re-specify silently.
- A failed re-check of an earlier, landed phase's example is a regression of this phase: the `attempt` entry goes to the task of this phase whose change touches that behaviour (when unclear, the most recently implemented task of the phase), and that task returns to `pending`. A landed phase's task is never reopened.
- Otherwise (`inconclusive` or `blocked`) Status stays `implemented` and the result path is appended to Evidence; Evidence is append-only.
- A failed `suite` or `counterexample` row is an `attempt` entry for the task whose change it implicates, handled like a failed example. An `inconclusive` result after the retry limit is recorded with what was tried, so the next run does not repeat it.

## Step 8. Fix the verification instructions, only on failure

When a step of `specs/verification.md` failed or drifted from what actually worked in this run, correct that step in the same change, rerun it, and note it in the summary. Change nothing else in it, and never sweep it periodically: the file is updated when the interface changes or a step fails.

## Step 9. Clean up, record, commit

1. Run Cleanup for exactly the handles this run recorded; never by process name, since a name match kills the user's own instances. Confirm afterwards that the evidence under `verification/phase-<N>/run-<k>/` and everything the user's steps use still exist.
2. Run `python3 <skill-base>/../adopt/scripts/progress.py --root <project root>`, which also regenerates `handoff.md`, then `--check`.
3. Stage only this run's files (the phase file, `tasks.md`, `record.md`, `handoff.md`, `specs/README.md`, and `specs/verification.md` if Step 3 or 8 changed it), never the run folder, and make one commit whose subject says what was verified in plain words (the commit rule of the contracts README), for example `test(specs): record verification of parameter dropping`; in local mode nothing is staged or committed. Never push.

## Step 10. Hand over to the user

Give the user the phase file's path and, in a few lines: which steps to run, what each expected output means and which different values still pass, what to stop afterwards, and which steps to paste back. List the `blocked` steps with what they need, so the user can authorize them or run them.

When the user pastes results back (in this session, or by re-running `verify <N>` with the paste), add a `User re-check:` line under Results in the contract's shape: the date, `run-<k> at <short Verified head>` (the run the user replayed), `spec <hash>` and `verification.md <hash>` (both from `progress.py --hashes <name> --phase <N>`), then each difference, or `no differences`; the latest line is the verdict. During the first use of the flow the user re-checks everything independently, so mark each difference `(agent run caught it: yes | no)` as the contract shows; that tally decides later which checks can skip the user. Then, in this order: handle each difference like an agent failure (Step 7; a task already `verified` has its checkbox cleared and returns to `pending` when the code is wrong, `blocked (R<n>)` when it is a decision, otherwise `implemented`); run the gate again; when it holds, apply Step 7's promotion; then run Step 9 again with a subject such as `test(specs): record owner re-check of parameter dropping`.

## Hand off

End by naming exactly one next step, the first that applies:

- `specs/verification.md` cannot run this phase and the bootstrap could not fix it (Step 3): the user supplies what is missing, then `verify <N>`.
- Verification recorded a pending blocking decision (a failure, or a verifier question on a task whose rows all passed): the user answers it, then `specify` when the example is wrong, else `build`. Decisions come before tasks sent back to `pending`, as `handoff.md` orders them.
- A task went back to `pending`: `build`, naming the task ids and their `attempt` entries.
- A `blocked` or `inconclusive` row remains: the user supplies what it names, then `verify <N>`.
- Only the first-use `User re-check:` line is missing: the user runs the steps and pastes them back with `verify <N>`.
- Gate holds: `land` when `review/phase-<N>.md` has `Outcome` not `open` and its `Reviewed head` covers the code (a re-run after a review fix), else `inspect <N>`.
