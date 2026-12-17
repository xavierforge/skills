# Reviewer and fix briefs

The orchestrator fills these templates and dispatches each to a fresh agent. Everything is a command, a path or an anchor: the agent reads what it needs. Never add the author's summary, commit bodies, record entries or this session's conclusions; a reviewer handed the author's reasoning inherits its blind spots.

## Shared finding format

Paste this block into every reviewer brief.

```markdown
Report each finding as:
### <Critical | Required | Optional> | <short title>
- Axis: <Standards | Spec | Ship: <aspect>>
- Where: <path:line>
- Finding: <what is wrong, one or two lines>
- Evidence: <pointed | ran>, <the rule or spec line and the offending hunk, both as path:line; or the exact command and the output you saw>
- Fix: <the change you recommend, or "no recommendation">

Severity: Critical is broken behaviour, data loss, a security hole or a violated invariant. Required is any other defect you can show, or a breach of a rule the project wrote down (cite the file and line). Optional is anything else: a smell, a possible simplification, a judgement call; label it as a possibility.
A claim of wrong behaviour needs a command that shows it, and cites either a spec line (example, table row, invariant, Detail block) or a regression: behaviour at <fixed point> the diff changed with no spec line asking for it. A concern resting on behaviour the spec does not settle is not a defect: report it as Optional with `Fix: no recommendation` and the question the owner must answer. Check each finding against the callers, guards and tests that reach the code before reporting it, and drop it if they rule it out. Say whether a defect predates the diff. Skip what a linter or formatter already enforces. Zero findings is a valid report; do not invent one. Order by severity. Under 500 words.
Before running anything, confirm `git status --short` is empty and `git rev-parse HEAD` is <head>. Do not edit files, and run nothing that changes a file in the working tree; list such a command (a mutation, a formatter, a generator) under `## Commands to run`, with the exact edit, and the orchestrator runs it after you return.
```

## Review reviewer (round 1)

```markdown
Review the diff of phase <N> of change <name>: `git diff <fixed point> <head>`, commits `git log --oneline <fixed point>..<head>`.

Two axes, reported under separate headings `## Standards` and `## Spec`; do not rank one against the other.
- Standards: does the diff follow the project's written rules (<AGENTS.md, CLAUDE.md or CLAUDE.local.md, CONTRIBUTING.md, other paths found>), its existing structure and conventions? Code smells (duplicated logic, feature envy, mysterious names, primitive obsession, a conditional bolted onto an unrelated flow) are Optional unless a written rule forbids them; where a written rule and a smell disagree, the rule wins.
- Spec: does the diff do what the phase's spec items say? Read specs/changes/<name>/spec.md for <E, V, INV ids> (existing invariants in specs/current/invariants.md). Report what is missing or half built, what is built wrongly (with a command), and behaviour nobody asked for. For each path the diff touches, compare behaviour at <fixed point> (in `git worktree add --detach <temp dir> <fixed point>`, removed afterwards) and <head> even where the spec is silent: a regression the tests miss is Required. Then read the `### Phase <N>` blocks under Detail: they land in specs/current/ verbatim, so report any sentence that does not describe what the code does.

<shared finding format>
```

## Ship reviewer (round 1)

```markdown
Ship review of phase <N> of change <name> at stage <stage>: `git diff <fixed point> <head>`.
Check only these aspects: <aspect list for the stage>. Security (input at boundaries, secrets in code, logs and traces, auth) and resource limits (spend, memory, unbounded loops or fetches, timeouts) apply at every stage.
Invariants: specs/current/invariants.md and the INV lines of specs/changes/<name>/spec.md. A diff that can break one is Critical.
Test evidence: run <gate command>. For each condition the diff adds that a covered example depends on, propose a mutation that inverts it (drop a negation, swap a comparison) under `## Commands to run`: the path:line, the exact edit, and <gate command>; the orchestrator applies each, runs it and restores the file. At most five, on the conditions that guard an invariant first.
Safety assumption: name the one assumption the phase's safety rests on (an input bound, an ordering, a caller that always validates) and show the test or evidence that proves it holds; with no proof, that is a Required finding.

<shared finding format>
```

## Fix-round reviewer (round 2 and later)

```markdown
Fix review of change <name>: the fix diff saved at <specs/changes/<name>/verification/scratch/review-<N>-fix.diff, or `git diff <previous reviewed head> <head>` when no fix was committed in this run>. Review nothing outside this diff.
For each finding below, say `fixed` or `not fixed`: rerun its command and quote the result, or for a finding without a command, read the cited lines.
<F id, severity, Where, Finding, Evidence command; one block per finding>
Then report any Critical or Required defect the fix diff itself introduces.

<shared finding format>
```

## Fix agent

```markdown
Fix these findings in change <name> on branch <branch>. HEAD is <sha>.
<F id, Where, Finding, Evidence, Fix; one block per finding of this batch>
Read: the cited lines, the spec items they relate to (specs/changes/<name>/spec.md#<ids>), specs/glossary.md.
<Only on the second attempt: what the first attempt changed and why it did not fix the finding, one or two lines, and its patch path.>
Rules:
1. A behaviour fix starts with a test that fails for the reported reason; watch it fail, then fix.
2. Change only what these findings need. Do not change what the spec says the system does; if the fix would, stop and report it.
3. Run the gate: <gate command>. A failure counts as pre-existing only if it also fails at <sha>.
4. Do not commit and do not touch specs/. Leave the changes in the working tree.
5. If the fix does not converge within <retries per example, from the Limits row of record.md> attempts, stop and report what you tried and why each attempt failed.
Report back, short: per finding, fixed or not with one line why; gate command and result; files touched; any test you added.
```
