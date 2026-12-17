---
name: inspect
description: Reviews one verified phase of a change before its pull request, with fresh reviewers checking the diff since a fixed point against the project's written standards and the phase's spec, plus a ship review scaled to the project's development stage; confirms every finding, fixes the confirmed ones in small batches, re-reviews only the fix diff, and records the outcome for land. Run manually in a fresh session after verify and before land.
disable-model-invocation: true
---

# /inspect: one review per phase, then the pull request

One stage of the flow (`design`, `specify`, `sequence`, `build`, `verify`, `inspect`, `land`, `weed`). Bad code left on the branch teaches every later agent to copy it, so each phase is cleaned before it lands. Two scales run in one pass: **Review** (is this diff correct and written the project's way) and **Ship** (is it safe at the project's current stage). The user reads only what is escalated to them.

The formats are not restated here. Read `<skill-base>/../adopt/references/contracts/README.md` first, then `review-phase.md` (the record this skill writes and `land` gates on), `deferred.md`, `record.md` (decision entries), `tasks.md`, `agents-rule-block.md` (`Ship stage`) and the Examples and Detail parts of `spec.md`. The briefs for every dispatched agent are in `<skill-base>/references/reviewer-brief.md`. When this skill and a contract disagree, the contract wins.

## Principles

- **Fresh eyes, claim-free briefs.** Every reviewer is a new agent that gets the diff, the paths it needs and its brief, never this session's conclusions or the author's explanations. A reviewer told why the code is right will agree.
- **Confirm before acting.** A finding is a hypothesis until it is reproduced or its cited lines are read. Acting on unconfirmed findings spends fix agents on problems that do not exist.
- **Severity decides the exit, not the reviewer's wish list.** The finding policy below is fixed in advance, so a reviewer cannot widen the change by recommending it.
- **Reviewers only read.** No reviewer changes a file. A command that would change the working tree (a mutation, a formatter, a generator) is listed in its report and run in Step 4, one at a time, never while a reviewer is reading the tree. Fix batches are serialized for the same reason.
- **Two rounds, never three.** One full round, then one round on the fix diff only. A third full round reads the whole diff again to find what is left of the first two, and it never converges.
- **Keep this session small.** Reviewers run as `kiam-tsa` (the independent verifier role: reads and runs anything, never edits source), each a fresh agent that did not verify this phase; command reruns and fixes go to `too-te` (the cheap implementer role), a fix's second attempt to `sai-hu` (the role for a second attempt, integration and diagnosis); lookups go to `Explore` (the local read-only lookup role). This session receives findings, results and paths, not raw output or file contents.
- **Same vendor by default.** Another vendor's reviewer replaces the Review reviewer only on the conditions of Step 3.
- **Bookkeeping last.** Deferred entries, decision entries and answers written into `spec.md` are kept in this session and written in Step 8, after every reviewer run and history fold, so the clean-tree check and the autosquash never trip on this skill's own edits.

## Step 1. Preconditions

1. Find the change from the branch `<type>/<name>`: `specs/changes/<name>/`. No `specs/` folder: stop and point to `adopt`. An unmerged landing (`land`'s Invocation defines it) means that phase's pull request is not merged yet: stop and point to `land`.
2. `git status --short` must be empty; uncommitted edits would be reviewed as if they were the change. Stop and ask the user to commit or stash.
3. Pick the phase: the argument if given, else the earliest phase in `tasks.md` whose heading in `spec.md` Detail is not marked landed. Every task of that phase must be `verified`; otherwise stop and point to `verify` (tasks `implemented`) or `build` (tasks `pending` or `blocked`), naming the task ids.
4. If `review/phase-<N>.md` exists: when its `Reviewed head` covers the current code (the contract's rule) and `Outcome` is not `open`, say the phase is already reviewed and stop, naming `land`, or `verify <N>` when the verification freshness check of `verification-phase.md` fails. Otherwise run only Step 7's fix round on the diff since its `Reviewed head` (code changed after the review, or open findings were answered), then Steps 8 to 10. When the user answered decisions this review asked (`asked (R<n>)`), close them here, never in `build`: dispatch the fix the answer calls for as a Step 7 batch and run its fix round (an answer that needs no code change sets the finding to `fixed`, Action `answered by R<n>, no code change`, per the contract), then in Step 8 write each conclusion into `spec.md` (a section, or a block of a phase not yet landed; a landed block means re-planning, so point to `sequence`), fill `Answer` and `Written to` and set the heading to `decided`, then Steps 9 and 10. A new full round runs only when the user explicitly asks.

## Step 2. Fixed point, stage, aspects

1. **Fixed point.** `git merge-base HEAD <default branch>`: Step 1.1 already ensured every earlier phase is merged and the branch moved onto the default branch. If phase `N-1` exists and is not marked landed in `spec.md`, stop and point to `land` for it: this diff would carry two phases. An empty `git diff <fixed point> HEAD` means there is nothing to review; stop.
2. **Stage.** The argument if given, else `Ship stage` from the rule block in `AGENTS.md`, `CLAUDE.md` or, in local mode, `CLAUDE.local.md`. Never ask. Each stage includes the aspects of the stages before it:

| Stage | Aspects |
| --- | --- |
| `local-development` | correctness, regression, security, resource limits, test evidence |
| `internal-integration` | compatibility, real client behaviour, configuration, secret handling, observability |
| `production-readiness` | deployment, rollback, monitoring, capacity, data migration, incident response |

Security and resource limits are checked from the first stage: a local eval run can still spend money, exhaust memory or leak a key.

3. **Later stages.** For each stage after the current one, check `specs/deferred.md` for an open entry whose `Revisit when` is `Ship stage reaches <stage>`. If none exists, note one for Step 8: Finding `ship aspects not checked before <stage>: <that stage's aspects>`, Why deferred `not checked at <current stage>`, Evidence the path of this review record. One open entry per stage, not one per review; `weed` closes it.

## Step 3. Round 1

Record `git rev-parse HEAD` as the round-1 head. Dispatch two fresh reviewers in one message, so they run in parallel, each with its brief from `reviewer-brief.md`. Both are `kiam-tsa`, except the Review reviewer runs on another vendor's agent CLI (reached and smoke-tested as `weed` Step 2 describes; on failure, `kiam-tsa` and say so) when one is installed and: a task of the phase covers an INV id; a later phase, `verify` or the user found something an earlier review of this change missed (a `Repeated: yes` finding, or a regression in a reviewed path); or this run settles a disputed finding.

- **Review reviewer**: the two axes, Standards (the project's written rules, structure, conventions) and Spec (the phase's examples, variation tables and invariants, and whether the phase's Detail blocks describe the verified behaviour, since they land verbatim). Fill in the rule files found at the repo root and the E, V and INV ids from the phase's tasks.
- **Ship reviewer**: the aspects of the stage, with the project's gate command from `specs/verification.md` or the repo's test runner.

## Step 4. Confirm every finding

1. After every reviewer has returned, write one script with every command the reviewers cite or listed to run (each tree-changing one restores the files it changed before the next runs) and dispatch `too-te` to run it at the round-1 head, in order, and report each result in one line. A proposed mutation that stays green is a Required finding naming the missing test. Same failure: Evidence `reproduced`. No failure: Evidence `not reproduced`, severity drops to `Optional`, and the finding is kept with the reason, because a silently dropped finding hides the reviewer's miss.
2. A finding without a command is confirmed by reading its cited lines (both ends, rule and hunk) yourself or through `Explore`. A claim of wrong behaviour without a command cannot be Critical or Required, and neither can one that cites no spec line (example, table row, invariant, Detail block) and no regression against the fixed point: that one rests on behaviour the spec does not settle and is asked (Step 6).
3. A command that cannot run here (missing toolchain, offline) keeps the finding as reported and notes `not run (<reason>)` in Evidence.

## Step 5. Repetition

Before filing, compare each confirmed finding with the `Finding` lines of earlier `review/phase-*.md` files of this change and of `specs/deferred.md`. Same class of mistake (same cause, not the same line): `Repeated: yes (<id>)`. Fix the instance as usual; the structural fix (architecture, types, lint, test) belongs to `weed`, which the hand-off recommends.

## Step 6. Decide each finding

| Finding | Exit |
| --- | --- |
| Confirmed correctness problem or invariant violation (`Critical`, `Required`) | fix and verify; never deferred |
| Breach of the project's written rules (`Required`) | fix |
| Small in-scope simplification with clear benefit (`Optional`) | do it; a fix that does not succeed is `dismissed` or `deferred (D<n>)` with the reason |
| Speculative improvement, new abstraction without a present use (`Optional`) | `dismissed`, or `deferred (D<n>)` with a concrete `Revisit when` |
| Fix would change expected behaviour (any severity) | ask |
| Blocking finding with `Fix: no recommendation` | ask |
| Rests on behaviour the spec does not settle, no regression (any severity) | ask; no code changes until answered |

The user is asked in only those three cases; a "risk" with neither a spec line nor a regression is never handed to a fix agent, since such fixes break what works. Each question becomes a `decision | pending` entry, noted now and written to `record.md` in Step 8, per its contract: Class `product behavior`, Found in example form (the spec said X, the code does Y), options, your recommendation, `Acted: no, blocked landing of phase <N>`. The finding's status is `asked (R<n>)`. A violated invariant is never asked about; only relaxing one is.

## Step 7. Fix in small batches

1. Group the findings to fix by cause and by verification boundary: findings with one cause go together, unrelated ones go separately, and a batch stays small enough that one agent finishes it without a large context. A single fix agent working through every finding is the most expensive pattern this flow has measured.
2. Dispatch one fresh `too-te` per batch with the fix brief; a batch it does not fix goes once to a fresh `sai-hu`. Batches run one at a time, each starting after the previous one is committed. A `too-te` that does not converge reports what it tried; save its diff to `verification/scratch/` and discard it before the `sai-hu` attempt. When `sai-hu` does not converge either, its Critical and Required findings become `open`, its Optional ones `dismissed` or `deferred (D<n>)` with the reason.
3. Inspect each returned diff against its findings, then commit it as a Conventional Commit (`fix(<scope>): <subject>`, `refactor` for a simplification) that describes the fix only, never a finding id. When the branch is unpushed (`git branch -r --contains <task commit>` is empty), commit with `--fixup <task commit it corrects>`; otherwise make plain new commits. Note in the finding's Action what was changed and how it was verified (files, command).
4. **Fold.** After all batches, save `git diff <round-1 head> HEAD` to `specs/changes/<name>/verification/scratch/review-<N>-fix.diff` for the fix round, then fold any fixups: `GIT_SEQUENCE_EDITOR=: git rebase -i --autosquash <fixed point>`, then `progress.py --root <project root> --rerecord <name> --from <head before the fold>` so `tasks.md` names the folded commits.
5. **Fix round.** When anything was committed, dispatch one fresh `kiam-tsa` with the fix-round brief on the saved fix diff and the fixed findings. It checks only that each problem is solved and that the fix introduced no new Critical or Required. Confirm its results as in Step 4. A finding confirmed solved stays `fixed`; one that is not is handled as in step 2; a new blocking finding is appended as `open`, with no further fix attempt. Whatever is open goes to the user; there is no third round.

## Step 8. Write the record

Write `review/phase-<N>.md` per `review-phase.md`: the fixed point and how it was chosen, `Reviewed head` (HEAD after the last round), stage, rounds run, `Outcome` (the contract's rule decides which statuses allow `clean` or `fixed`), then every finding, dismissed ones included. Then the buffered bookkeeping: Step 2.3's stage entries and a `specs/deferred.md` entry for each deferred finding (Source `<name>, review round <n>`, the next free D id), Step 6's decision entries, Step 1.4's answers.

## Step 9. Commit

Always run `python3 <skill-base>/../adopt/scripts/progress.py --root <project root>` first: `handoff.md` depends on the review outcome. Stage only the review record, `handoff.md`, `specs/deferred.md`, `record.md`, `tasks.md` when Step 7.4 re-recorded it, `spec.md` when answers were written into it, and `specs/README.md` when the script changed it, and make one commit whose subject says what was reviewed in plain words, for example `docs(specs): record review of parameter dropping` (local mode: no commit). It touches only `specs/`, so `Reviewed head` still covers the code. Never push.

## Step 10. Report

Short, in the severity-graded form; only escalated findings need reading:

```markdown
## Review: <name> phase <N>, <Outcome>
Checked: <fixed point short sha> (<how chosen>)..<reviewed head short sha>, stage <stage>: <aspects>; rounds <n>
### Critical
- F1 src/adapters/gemini.rs:88: `n` dropped with no record (INV-1). Fixed in 2c4e6a8.
### Required
### Optional
### Deferred
- D4 (F3): adapters each keep a copy of the parameter list; revisit when a third adapter adds one.
### Needs your answer
- R14 (F4): <question>. Options: <a>, <b>. Recommendation: <a>, <reason>.
```

Empty severity sections are left out; dismissed findings are counted in one line, not listed.

## Hand off

End by naming exactly one next step, the first that applies (a stop in Step 1 or 2 names its own):

- This run committed a code change or wrote an answer into `spec.md`: `verify <N>`, which re-runs the whole phase; its hand-off then leads to `land`.
- Outcome `open` with `asked (R<n>)` findings: the user answers them, then `inspect <N>`, which writes each answer back, fixes the code and runs the fix round.
- Outcome `open` without a decision: the user answers each open finding, then `inspect <N>`, which runs the fix round on the answers.
- Outcome `clean` or `fixed`: `land`. Offer `tour <N>` first in one line, a picture-first walkthrough of the phase; it is optional.
