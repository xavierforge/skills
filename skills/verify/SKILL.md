---
name: verify
description: Shows that each core behaviour of an approved change holds on the project's real interface, through an independent verifier that also tries to break it, and reports expected against observed in one table. Defects go back to build. Run after build, and again after anything that could change the result.
disable-model-invocation: true
---

# /verify: show the approved behaviour on the real interface

One job: establish observable outcomes. `build` checked that the tasks are complete; this checks that the behaviour the owner approved is what the running project does. The owner need not be present.

Inputs: `specs/<change>/spec.md`, `specs/<change>/tasks.md` and `specs/project.md`. If any task is not `done`, name those tasks and stop.

## The instance

The independent verifier below owns the instance from launch to teardown; the lead does not start it. The verifier follows these rules, starting the project as `## Real interface` in `specs/project.md` says:

- Run it with the test configuration and safe downstream targets.
- Wait for readiness a bounded number of times: a fixed number of checks at a fixed interval. If it is not ready, stop and report. Never send a request to something not confirmed ready.
- Before sending anything, confirm the endpoint belongs to the process it started, not another instance of the same build.
- Confirm the instance is this branch's build: compare a version, commit or build marker it reports with the branch. If the project exposes none, say how it was confirmed, for example the process was started from this checkout in this run.
- Use only the safe test data named in `specs/project.md`.
- Never print a secret value, and redact it in anything shown.
- An unavailable or wrong instance cannot establish success, and neither can a mock: never fall back to one.
- Use a port and a data directory that cannot collide with anything the owner is running. Everything the run creates goes in one new folder of its own outside the repository, never one shared with another agent running at the same time, and build output goes there too. Stop the instance afterwards by the process handle recorded at start, never by name, then remove what the run created (worktrees, copies, build output, data directories); the report names anything left behind.
- The instance is the only process left running between commands. Everything else runs in the foreground with an explicit timeout, and the only waiting is the bounded readiness check above.

## The independent verifier

Dispatch one fresh `kiam-tsa` (the independent verifier role) with paths only: this file (`<skill-base>/SKILL.md`; its sections `The instance` and `The independent verifier` are the instructions), the spec, `specs/project.md`, and the command for the diff from the merge base. Do not pass the implementer's reports or the `Notes` in the task list.

The verifier does all of this itself:

- For each row of `What happens`: send the Input as `How to see it` says, record the observed output next to the expected one, and record what establishes the Decision (a field, a log line, a captured downstream request) whenever the same output could come from different logic.
- For each `What stays true` item: run its check or its example.
- Where a row says behaviour changed, compare with the default branch when that is cheap.
- Open the tests each row relies on and say whether each decisive assertion could fail if the behaviour were wrong.
- Trace one important rule across every caller.
- Try at least one counterexample of its own that the spec does not list.

A precondition that did not happen (the path under test was never taken) makes the row inconclusive, not passed. So does a missing key or account: say what is missing and still run the other rows. A row that contradicts its expected output is never rerun until it passes.

A probe or test the verifier writes for itself lives in a temporary copy, never in this checkout. The lead runs the project's gate: the verifier runs the tests a row or item relies on, not the whole suite.

## The result

Show it in the conversation and store it nowhere:

- One table: `# | Input | Decision | Expected | Observed | Verdict`, with verdict `pass`, `fail` or `inconclusive`, and one line per `What stays true` item with the same verdicts; a failed or inconclusive item is treated as a row is.
- The counterexamples tried.
- The boundaries not tested, stated plainly.

Keep a result under `specs/<change>/` only when it was expensive to produce or will not be reproducible later, with one line saying why.

## Try it

End with one or two self-contained commands (or interface paths) the owner can run against the local instance, each taken from a row. For each, give the expected result and name in plain words the one or two fields to look at. Each command targets the local endpoint, includes its own readiness check, sends nothing unless that check answered from the instance the owner just started, and says which configuration to start the instance with.

Trying them is optional. Nothing is pasted back, and completion never waits for it.

## Findings

- A failed row, or a counterexample that breaks a rule, becomes a new task in `tasks.md`, written in the task format of `sequence` with its own `Done when` and `Check`, `State: pending` and the reproduction under `Notes`. It goes back to `build`. Nothing is fixed here. A row or rule that still fails after two repairs gets no third task: stop and return it to the owner with the evidence.
- If the observation shows the spec is wrong, or silent on something only the owner can decide, stop that row and return one question with the evidence and a recommendation.
- A boundary case where present behaviour does not change and no rule is violated is reported as an observation only.

## Rerun by consequence

- A wording edit to the spec: nothing.
- A changed expected output or decision: those rows.
- A change to code, dependencies or configuration, or an update from upstream: the rows it could affect; the project's gate on the final candidate is run by the lead, not the verifier.
- Unknown impact, or a new session that cannot tell what was verified: everything.

## Hand off

When every row passes, the next step is `inspect`.
