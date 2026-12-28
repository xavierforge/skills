---
name: inspect
description: Has the change's code reviewed along separate axes, as many as the size of the change calls for, by reviewers that never saw the implementer's reasoning, with the risk axis scaled to the project's stage, confirms each serious finding against the code before acting on it, and sends confirmed defects back to build; run after verify, before land; takes the stage as an optional argument.
disable-model-invocation: true
---

# /inspect: an independent code review

One job: review the code. `verify` looked at behaviour from outside; this reads the code. The value is independence: a reviewer shares no assumptions with the implementation only if it was not given them. The owner need not be present.

## Step 1. Size the review, then dispatch

Count the lines the diff under review adds and removes, leaving out documents, generated or lock files, and test code; a dependency manifest counts. Take the per file numbers from `git diff --numstat`; for a source file that also holds its own tests, find where the test part begins and ends at the reviewed commit and count from `git diff -U0` only the added and removed lines outside it. Up to 50 counted lines is a small diff (a provisional number, drawn from one project): two reviewers, Risk and Standards, or Standards alone when nothing but documents changed. Anything larger gets all four axes. Say in the report the count per file, where each in-file test boundary was drawn, and the axes chosen. The size never removes `verify` or, where code that runs changed, Risk.

Dispatch one fresh `kiam-tsa` (the independent reviewer role) per chosen axis, each with a clean context and that one axis: in one message so they run in parallel, or as many at once as the harness allows with the rest queued. Wait for every report, each naming the same commit, before acting; a missing report is not a clean one. One hunting style problems reads past wrong behaviour.

Each gets paths and commands only: `<skill-base>/references/reviewer-common.md`, the file of its axis beside it (`axis-spec.md`, `axis-standards.md`, `axis-smells.md` or `axis-risk.md`, which also sets how severe each kind of finding is), the command for the diff from the merge base and the commit it ends at, `specs/<change>/spec.md`, `specs/project.md`, and for Risk the stage.

Never give them the implementer's reports, the task list `Notes`, or your opinion.

If `## Reviewer` in `specs/project.md` holds a command, the owner has allowed that outside reviewer to read the source and the spec: run each axis through it in place of the local role, one process per axis, with the same paths. If it does not start or returns no report for an axis, use the local role for that axis and say so in the report, with the reason the command gave.

## Step 2. The axes and the stage

The four axes are Spec, Standards, Smells and Risk, each written out in its own file. The stage is the argument if one is given (`local`, `integration` or `production`), else the `## Stage` line in `specs/project.md`, else `local`. Never ask.

## Step 3. Confirm before acting

Reviewers report false `Required` findings often enough that none is acted on unread. For each `Required`, reproduce the scenario or read the cited lines at the reviewed commit, then mark it confirmed or dropped with a one line reason.

A finding about code that changed after the reviewed commit is checked against the current code, not dismissed.

## Step 4. Act on the findings

A confirmed `Required` becomes a new task in `tasks.md`, written in the task format of `sequence` with its own `Done when` and `Check` (`State: pending`, the scenario under `Notes`), and goes back to `build`. One that breaks a spec row, a `What stays true` item or a written rule is repaired, or is the owner's question before anything is published; the lead never sets it aside. One with none of those behind it may be written to `specs/backlog.md` instead of repaired, and is named in the end message with its scenario, as a decision before the merge. A worry with no spec row or written rule behind it and no reproduced wrong result is not sent for repair: such repairs break what works.

Fix the `Recommended` findings, smells included, that are cheap and clearly right, as tasks too, in the same round as the `Required` repairs so the one review covers both. A task that came from a `Recommended` finding and fails is undone, taken out of `tasks.md` and written to `specs/backlog.md` with what failed; it is never retried on the stronger role and never a reason to stop. Write the rest into `specs/backlog.md` yourself, one line each (what, where, why not now); the owner is not asked.

After repairs, the repair diff alone is sized by the rule in Step 1 and reviewed by fresh reviewers against the same spec: a small one on Risk and Standards (Standards alone when it changed nothing but documents), a larger one on the axes the repair could affect, never Smells. `verify` reruns the rows the repair could affect. One repair round is reviewed; if a confirmed `Required` remains after it, stop and report instead of starting another. A `Recommended` finding from the repair review is not fixed: it goes to `specs/backlog.md`.

A finding only about commit messages, a commit to split, or a sentence in a document is not a repair round: fix it as sections 1 and 2 of `land` allow.

If a finding shows the spec is wrong or silent on something only the owner can decide, stop and return one question with the evidence and a recommendation.

## Hand off

When no confirmed `Required` remains open, the next step is `land`. The final report (under `deliver`, its part of the report of `land`) gives the stage used, what was confirmed and fixed, what was dropped and why, and each item written to `specs/backlog.md`, one line per item.
