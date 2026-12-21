---
name: inspect
description: Has the change's code reviewed along four separate axes by reviewers that never saw the implementer's reasoning, with the risk axis scaled to the project's stage, confirms each serious finding against the code before acting on it, and sends confirmed defects back to build; run after verify, before land; takes the stage as an optional argument.
disable-model-invocation: true
---

# /inspect: an independent code review

One job: review the code. `verify` looked at behaviour from outside; this reads the code. The value is independence: a reviewer shares no assumptions with the implementation only if it was not given them. The owner need not be present.

## Step 1. Dispatch four reviewers

Dispatch four fresh `kiam-tsa` (the independent reviewer role), each with a clean context and one axis, none knowing the others exist: in one message so they run in parallel, or as many at once as the harness allows with the rest queued. Wait for all four reports, each naming the same commit, before acting; a missing report is not a clean one. One hunting style problems reads past wrong behaviour.

Each gets paths and commands only, as written in `<skill-base>/references/reviewer-brief.md`: the command for the diff from the merge base and the commit it ends at, `specs/<change>/spec.md`, `specs/project.md`, the agent instruction files it lists, and its own axis.

Never give them the implementer's reports, the task list `Notes`, or your opinion.

Where the project or the owner has configured a different reviewer (another tool or vendor), use that one in the same way, but only when the owner or the project's rules allow sending it the source and the spec; with `run: local` and no such permission use the local role. A second pair of eyes from a different family is welcome but never replaces this review.

## Step 2. The four axes

- **Spec**: does the code do what each row of `What happens` says, by reading and not by trusting tests; is each `What stays true` item still protected; is there behaviour in the diff that the spec did not ask for.
- **Standards**: the project's written rules and conventions (the files `specs/project.md` lists), leftovers (debug output, dead or commented code, files that should not ship), and whether each changed document or decision record says what the approved spec and the code actually do. Skip what tooling already enforces.
- **Smells**: design smells in the diff, against the baseline in the brief. A documented project rule always wins over the baseline, and a smell is always `Recommended` or `Note`, never `Required`. A smell names the hunk it is in and the smallest reshaping.
- **Risk**: what could go wrong when this runs, checked only as far as the stage calls for:

| Stage | The Risk axis checks |
| --- | --- |
| `local` | can each new test fail (one that passes with the implementation removed is a finding) and which cases have no test; error paths, concurrency and data loss; credentials, injection and unsafe input at a boundary; unbounded cost (spend, memory, loops, fetches without a timeout) |
| `integration` | the above, plus compatibility with existing callers and stored data, real client behaviour, configuration and secret handling, what logs and metrics show when it fails |
| `production` | the above, plus deployment order, rollback, data migration, capacity, monitoring and alerting |

The stage is the argument if one is given (`local`, `integration` or `production`), else the `## Stage` line in `specs/project.md`, else `local`. Never ask. Checking a later stage early is waste: a project that deploys nowhere has no rollback to review. The final report names the stage used.

## Step 3. The report

Each reviewer names its axis in the first line.

```markdown
### Required
- src/pay.rs:88: retry on a timeout charges twice (input: first call times out after the charge). Fix: send the idempotency key.
### Recommended
### Note
Reviewed commit: <sha>
```

`Required` is wrong behaviour, a broken rule, or a security or data loss problem. `Recommended` should change but does not block. `Note` is an observation. Every finding has `file:line`, a concrete scenario (input or state, then the wrong result) and the smallest fix. No praise section, no summary of the change.

## Step 4. Confirm before acting

Reviewers report false `Required` findings often enough that none is acted on unread. For each `Required`, reproduce the scenario or read the cited lines at the reviewed commit, then mark it confirmed or dropped with a one line reason.

A finding about code that changed after the reviewed commit is checked against the current code, not dismissed.

## Step 5. Act on the findings

A confirmed `Required` becomes a new task in `tasks.md`, written in the task format of `sequence` with its own `Done when` and `Check` (`State: pending`, the scenario under `Notes`), and goes back to `build`. A worry with no spec row behind it and no reproduced wrong result is not sent for repair: such repairs break what works.

Fix the `Recommended` findings, smells included, that are cheap and clearly right, as tasks too, in the same round as the `Required` repairs so the one review covers both. A task that came from a `Recommended` finding and fails is undone and listed, never retried on the stronger role and never a reason to stop. Write the rest into `specs/backlog.md` yourself, one line each (what, where, why not now), and list them in the final report so the owner sees the shape of the code they are accepting; the owner removes what they do not want, and is not asked.

After repairs, fresh reviewers read the repair diff only, against the same spec, and only the axes the repair could affect review it, and `verify` reruns the rows the repair could affect. One repair round is reviewed; if a confirmed `Required` remains after it, stop and report instead of starting another. A `Recommended` finding from the repair review is fixed only when it is a few lines and clearly right; it gets no review of its own, and the final report names it as not independently reviewed. The rest are listed.

If a finding shows the spec is wrong or silent on something only the owner can decide, stop and return one question with the evidence and a recommendation.

## Hand off

When no confirmed `Required` remains, the next step is `land`. The final report is one short paragraph: what was confirmed and fixed, what was dropped and why, and what remains as `Recommended`.
