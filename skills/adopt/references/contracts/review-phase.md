# `review/phase-<N>.md`
Conventions shared by all contract files are in README.md in this folder.

Purpose: the record of one phase's review: what diff was reviewed at which stage, every finding with its evidence and its exit, and whether the phase may land. Writer: `inspect`. Readers: `land` (the gate), `weed` (repeated findings), later runs of `inspect` (repetition check, fix rounds).
```markdown
# Review: <name> phase <N>
Fixed point: <full sha> (merge base with <default branch>)
Reviewed head: <full sha>
Stage: <local-development | internal-integration | production-readiness>
Round: <n>
Outcome: <clean | fixed | open>

### F<n> | <Critical | Required | Optional> | <status>
- Axis: <Standards | Spec | Ship: <aspect>>
- Where: <path:line>
- Round: <n>
- Finding:
- Evidence: <pointed | ran | reproduced | not reproduced>, <path:line or command>
- Action:
- Repeated: <yes (<earlier F or D id>) | no>
```
Example:
```markdown
# Review: drop-unsupported-params phase 2
Fixed point: 9d3f6a1b2c4e5f708192a3b4c5d6e7f8091a2b3c (merge base with main)
Reviewed head: 5e2b7c9d1f3a4b6c8d0e2f4a6b8c0d2e4f6a8b0c
Stage: local-development
Round: 2
Outcome: open

### F1 | Critical | fixed
- Axis: Spec
- Where: src/adapters/gemini.rs:88
- Round: 1
- Finding: `n: 2` to a Gemini model without `n` support is dropped with no header and no trace field, the INV-1 counterexample
- Evidence: reproduced, `cargo test --test gemini_params n_is_reported`
- Action: fixed in src/adapters/gemini.rs, regression test `n_is_reported` added, `cargo test --test gemini_params` passes (2c4e6a8 at review); E3 re-run needed
- Repeated: no
### F2 | Required | fixed
- Axis: Ship: test evidence
- Where: src/adapters/anthropic.rs:47
- Round: 1
- Finding: no test covers the V1 cell `n` on Anthropic; inverting the support check at this line leaves the suite green
- Evidence: reproduced, mutation at anthropic.rs:47 then `cargo test`, 0 failures
- Action: fixed in tests/anthropic_params.rs, a test for every V1 cell of the Anthropic column; the mutation at anthropic.rs:47 now fails `cargo test`
- Repeated: yes (phase-1 F3)
### F3 | Optional | deferred (D4)
- Axis: Standards
- Where: src/adapters/anthropic.rs:42
- Round: 1
- Finding: each adapter keeps its own copy of the unsupported-parameter list
- Evidence: pointed, src/adapters/anthropic.rs:42, src/adapters/gemini.rs:57
- Action: deferred, only two adapters use it today
- Repeated: no
### F4 | Required | asked (R14)
- Axis: Spec
- Where: specs/changes/drop-unsupported-params/spec.md:61
- Round: 1
- Finding: the Phase 2 Detail block says `emulated` makes several upstream calls; the verified run makes one call and copies the choice
- Evidence: pointed, verification/phase-2/run-1/v1-gemini-n.txt
- Action: asked; either the block or the behaviour changes, and both change what the user expects
- Repeated: no
### F5 | Optional | dismissed
- Axis: Ship: resource limits
- Where: src/adapters/gemini.rs:102
- Round: 1
- Finding: the emulation loop has no upper bound on `n`
- Evidence: not reproduced, `n` is capped at 8 by src/request.rs:30 before the adapter runs
- Action: none
- Repeated: no
```
Rules:
- `Outcome` is `open` while any finding is `open`, or `asked (R<n>)` (any severity) with that decision still `pending` in `record.md`; `open` overrides the other two. `clean` or `fixed` needs every finding in this set, stated only here: `fixed`, `deferred (D<n>)`, `dismissed`, or `asked (R<n>)` with that decision `decided`; the outcome is `clean` when round 1 confirmed no Critical or Required finding, `fixed` when it did and every one is `fixed`, confirmed by the last round or answered as below.
- Severity: `Critical` is broken behaviour, data loss, a security hole or a violated invariant; `Required` is any other confirmed defect or a breach of the project's written rules; `Optional` is everything else, including a finding that did not reproduce. Critical and Required are blocking: they are fixed or asked, never deferred or dismissed. A finding about behaviour cites a spec line (example, table row, invariant, Detail block) or a regression against the `Fixed point`; one that rests on behaviour the spec does not settle is `asked (R<n>)` and no code changes until it is answered.
- Status is exactly one of `fixed`, `deferred (D<n>)`, `asked (R<n>)`, `dismissed`, `open`. `fixed` names in Action what was changed and how it was verified (files, command), or, for a finding whose `asked (R<n>)` decision was answered with no code change needed, `answered by R<n>, no code change` and the `Written to` place; a sha there is optional and holds as of review time, since history may be tidied before the pull request, and a fix that stays a separate commit carries a `Fixes: F<n>` trailer; `deferred` points to its `specs/deferred.md` entry; `asked` points to a `decision | pending` entry in `record.md`; `dismissed` says why in Evidence or Action; `open` is a Critical or Required finding the last round could not close; an Optional finding whose fix did not succeed is `dismissed` or `deferred (D<n>)` with the reason in Action, never `open`.
- `Fixed point` is always the merge base with the default branch: the next phase starts only after the previous phase's pull request merged and `land` moved the branch onto the default branch.
- `Reviewed head` is the HEAD the last round reviewed. It covers the current code when `git diff --quiet <Reviewed head> HEAD -- . ':(exclude)specs'` exits 0; a spec change after review is caught by the verification freshness check (`verification-phase.md`), which sends the phase back through `verify` first. `land` refuses unless it covers the current code and `Outcome` is not `open`.
- Round 1 is the full review; every later round reviews only the diff since the previous `Reviewed head`. Each round rewrites the header lines, appends its new findings (numbering continues) and may change a finding's status; findings are never deleted or renumbered.
- `Repeated: yes` names the earlier finding (`phase-<M> F<n>` in this change) or deferred entry (`D<n>`) of the same class; any `yes` sends the hand-off to `weed`.
