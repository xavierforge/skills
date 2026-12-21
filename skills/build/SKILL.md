---
name: build
description: Implements an approved change task by task in one checkout, by briefing an implementer role, reading the diff against the spec, running the project's checks and committing each accepted task, with one retry on a stronger role; continues until every task is done or a real blocker remains; run after `sequence`.
disable-model-invocation: true
---

# /build: implement the tasks one at a time

This skill does one job: turn an approved change into committed code. Inputs are `specs/<change>/spec.md` (approved), `specs/<change>/tasks.md` and `specs/project.md`.

The lead (the session running this skill) decides and reviews; code and tests are always written by an implementer role. The lead may make a prose correction of a few lines itself (a sentence in a document, a comment, a commit message) when the brief would be longer than the edit, and never while an implementer is working in the checkout. Tasks are accepted and committed one at a time, in order, in this checkout. Small neighbouring tasks may go to the implementer in one brief; each is still accepted against its own `Done when` and committed on its own. One writer per checkout.

## Before the first task

The tree is clean and the project's gate from `specs/project.md` passes on the branch as it is, and the current branch is the one on the spec's `Branch:` line (otherwise stop). If it does not pass before any change, stop and say so: nothing built on a failing baseline can be judged, unless fixing that failure is the approved change, in which case it is the baseline.

## Per task

- Set `State: started by <role>` before dispatching, so an interruption cannot silently buy another attempt.
- Brief `too-te` (the default implementer role) with the form in `<skill-base>/references/brief.md`: the outcome, `Done when`, the `Check` command, the area, the spec rows it covers quoted in full, the project's conventions that apply, and known hazards. A task marked `Tier: second` starts with `sai-hu` (the stronger implementer role) and its failure is final, with no second attempt. Never pass a model to a role.
- For new behaviour the test is written first and must fail for the right reason before the implementation. A test that passed before the change proves nothing about it.
- The implementer edits directly in the checkout, makes local implementation choices freely and reports them. It does not commit.
- Suspected problems the implementer listed go into `specs/backlog.md`, one line each with the file, and are not fixed in this change.
- Accept from the diff, not from the report: read the diff against the spec rows, run `Check`, then the project's gate. A change that passes the checks but does not do what the row says is not accepted, and neither is one that removed or weakened an assertion without a stated reason.
- Commit the accepted task as one coherent commit in the project's own convention from `specs/project.md`: a short subject in plain words saying what changed, a body only when the reason is not obvious, no task numbers and no vocabulary of this flow. If the task changed a behaviour that a listed document describes, the document update is in the same commit.
- Set `State: done`.

## When an attempt fails

- Write under `Notes` the reproduction, the approach that failed and what remains unacceptable.
- Missing context is not a failure of judgement: supply the context and let the same role finish.
- Otherwise give `sai-hu` the existing diff and that failure evidence. At most two attempts per task, one per role.
- After a rejected attempt whose edits will not be continued, always save them (new files included) as a patch file in `specs/<change>/` and remove only those edits from the tree before any other task runs; never leave rejected edits in the checkout.
- After the last allowed attempt fails set `State: failed`. Continue with tasks that do not depend on it, and report.

## Resuming an interrupted build

- `State: started by <role>` means that role's attempt is spent: inspect its work and finish or reject it, never dispatch the same role again.
- Read `tasks.md`, `git status`, the branch log and the diff from the merge base.
- For each task match its outcome to the code actually present and rerun its `Check`. Trust that, not the `State` line.
- Uncommitted edits are inspected first and never discarded unread: finish and accept them, or record why not. Never reset the tree to throw work away.
- A task whose commit exists and whose check passes is done, whatever happened after it.

## When to call the owner

Only when one of these holds:

- New facts require changing the agreement, or a consequential decision the spec does not cover has come up. An implementation choice that can be changed later without anyone outside noticing is not one; a choice that fixes a public contract is, even if the code is one line. So is behaviour the spec does not list that someone outside would observe: the lead never adds or changes an expected output in the spec itself, it sets `Status: draft` as `specify` says and asks.
- The next step needs authority the owner did not grant.
- A necessary check cannot establish the result, or the last allowed attempt on a task failed.

Stop the affected task, finish what is independent and safe, and return one concrete question with the evidence and a recommendation. Everything else (replanning task order, review findings, recoverable failures, keeping the files under `specs/` current) stays with the lead: do it and name it in the report, never ask.

## Boundary cases

A boundary case found while building, where present behaviour does not change and no rule in the spec is violated, does not block the task and does not reopen the spec. Mention it in the report; `Notes` keeps only failure evidence and unresolved questions.

## Hand off

When every task is `done`, the next step is `verify`.
