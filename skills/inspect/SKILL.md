---
name: inspect
description: Has the change's code reviewed by a reviewer that never saw the implementer's reasoning, confirms each serious finding against the code before acting on it, and sends confirmed defects back to build; run after verify, before land.
disable-model-invocation: true
---

# /inspect: an independent code review

One job: review the code. `verify` looked at behaviour from outside; this reads the code. The value is independence: a reviewer shares no assumptions with the implementation only if it was not given them. The owner need not be present.

## Step 1. Dispatch the reviewer

Dispatch one fresh `kiam-tsa` (the independent reviewer role) with paths and commands only, as written in `<skill-base>/references/reviewer-brief.md`: the command for the diff from the merge base and the commit it ends at, `specs/<change>/spec.md`, `specs/project.md` and the agent instruction files it lists.

Never give it the implementer's reports, the `Notes` in the task list, or your own opinion of the change.

Where the project or the owner has configured a different reviewer (another tool or vendor), use that one in the same way, but only when the owner or the project's rules allow sending it the source and the spec; with `run: local` and no such permission use the local role. A second pair of eyes from a different family is welcome but never replaces this review.

## Step 2. What it reviews

In this order:

- Does the code do what each row of `What happens` says, by reading, not by trusting tests.
- Is each `What stays true` item still protected.
- Can each new test fail. A test that would pass with the implementation removed is a finding.
- The project's own rules and conventions.
- Error paths, concurrency and data loss, where the change touches them.
- Credentials, injection and unsafe input, where the change touches a boundary.
- Leftovers: debug output, dead code, commented code, files that should not ship.
- Whether a document that describes the changed behaviour was updated.

## Step 3. The report

```markdown
### Required
- src/pay.rs:88: retry on a timeout charges twice (input: first call times out after the charge). Fix: send the idempotency key.
### Recommended
### Note
Reviewed commit: <sha>
```

`Required` is wrong behaviour, a broken rule, or a security or data loss problem. `Recommended` should change but does not block. `Note` is an observation. Every finding has `file:line`, a concrete scenario (input or state, then the wrong result) and the smallest fix. No praise section, no summary of what the change does.

## Step 4. Confirm before acting

Reviewers report false `Required` findings often enough that none is acted on unread. For each `Required`, reproduce the scenario or read the cited lines at the reviewed commit, then mark it confirmed or dropped with a one line reason.

A finding about code that changed after the reviewed commit is checked against the current code, not dismissed.

## Step 5. Act on the findings

A confirmed `Required` becomes a new task in `tasks.md`, written in the task format of `sequence` with its own `Done when` and `Check` (`State: pending`, the scenario under `Notes`), and goes back to `build`. A worry with no spec row behind it and no reproduced wrong result is not sent for repair: such repairs break what works.

Fix the `Recommended` findings that are cheap and clearly right, as tasks too. List the rest in the final report.

After repairs, a fresh reviewer reads the repair diff only, against the same spec, and `verify` reruns the rows the repair could affect. One repair round is reviewed; if a confirmed `Required` remains after it, stop and report instead of starting another.

If a finding shows the spec is wrong or silent on something only the owner can decide, stop and return one question with the evidence and a recommendation.

## Hand off

When no confirmed `Required` remains, the next step is `land`. The final report is one short paragraph: what was confirmed and fixed, what was dropped and why, and what remains as `Recommended`.
