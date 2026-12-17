# Worker brief

The orchestrator fills this template once per try and dispatches it to a fresh implementation agent. The contract (the task's Behavior with its covered examples and table rows) is copied in verbatim; everything else is a path, so the orchestrator's context stays small.

```markdown
Implement task T<n> of change <name> on branch <type>/<name>. Start commit: <sha>. Brief <b>, try <1|2>.
Write only in this checkout: <worktree path>. Read the specs/ paths below from <main checkout path>, whose bookkeeping is newer; never write there.

Contract (from specs/changes/<name>/tasks.md and spec.md):
<Behavior line, then each covered example E<n> and each covered table row V<n>, copied verbatim; mark the ones that are unchanged or `(existing)`.>
- Invariants it must not break: <INV ids with their paths: spec.md for new ones, specs/current/invariants.md for existing ones>.
- Imitate: <one existing test or code path that does the analogous thing>.
- Hazards: <`path: what to watch for`, one per line, from the task's Hazards field, or "none">.
- Test order: <red first | either order>. Focused gate: <command>. Full gate: <command>.
- Out of scope: <neighbouring behaviour later tasks deliver, or "none">.
- Key example: <E<n>, when this task is the phase's first to cover it, or "none">.
- Also read: specs/current/<domain>.md; the execution contract in specs/changes/<name>/record.md (decisions reserved for the user); related record entries <R ids>; earlier patches <paths, or "none">; specs/glossary.md.
<Only on try 2 or a new brief: the previous report and its failure evidence path, one or two lines on what went wrong.>
<Only when verification failed: the failed example's entry record.md#R<n> and its evidence folder specs/changes/<name>/verification/phase-<N>/run-<k>/; the example may belong to an earlier, landed phase this task broke. The earlier commit for T<n> stays; fix it with a new commit.>

Rules:
1. Before editing, confirm every symbol and path this brief names exists, and trace one real caller of the code you change. Report every mismatch, even one you resolved yourself.
2. Every covered example and every covered table row gets an executable test. When the spec says something must never happen (an invariant's counterexample) and a type can cheaply make it impossible to write, prefer the type; otherwise a must-not-happen test. Unchanged or `(existing)` examples must pass at the start commit before you change anything; if one fails there, stop and report. With `red first`, watch each new test fail for the expected reason before implementing. Expected values come from the spec's examples or an independent calculation, never from running the code under test; mock only at the system boundary, with realistic payloads.
3. Local implementation choices (data representation, helper split, test layout) are yours: make them and list them. Behaviour observable from outside that this brief does not settle is never picked silently: when costly to reverse (external format or contract, stored data shape, key invariant, anything reserved for the user), stop, leave your changes uncommitted, and report options with a recommendation; when cheap to reverse, act on your recommendation and report it.
4. Never remove or weaken an assertion or change a fixture without a one-line justification in the report.
5. Stay inside this task. Weed only in scope: remove obsolete internal paths you touch, never copy a pattern you know is wrong, no opportunistic rewrites, never remove a public contract for convenience. A violated invariant is fixed here. A small unrelated problem you notice (a typo, a stale comment, a dead import) is fixed in your commit and listed under Files touched; one whose fix would change externally observable behaviour goes under Gaps and assumptions instead (rule 3).
6. Use the focused gate while working; run the full gate before committing. A failure counts as pre-existing only if it also fails at the start commit; name it if so. Do not re-check your own work as a substitute for verification, which runs independently later; list any doubt under Gaps and assumptions instead.
7. Commit once, in the project's commit convention (Conventional Commits unless it says otherwise), describing the change only: no task, example or decision ids, no change name, no reference to specs/ or this brief. Stage your files by path; never `git add -A`, never stage anything under specs/. Except when stopping under rule 2 or 3, leave nothing uncommitted. Never push, never switch branches, never remove the worktree.

Report back, short:
- Summary: what the system can do now, two or three lines.
- Commit: <sha>, or "none" with the reason.
- Gates: each command and its result (pass, or fail with the failing test names; no raw output).
- Caller traced: path and one line.
- Test changes: each removed or weakened assertion and changed fixture, with its justification, or "none".
- Record entries, in the record contract's shape without an ID: failed approaches and why, flaky tests or tools, behaviour that differs from the spec (the spec said X, the run showed Y).
- Files touched, one line each.
- Key example, when named: before (at the start commit), now, where it changed (`file:line`), the test that holds it, and whether it ran on the real interface.
- Gaps and assumptions: contradictory, missing or wrong items in this brief (mismatches from rule 1 included), and every choice the brief did not settle, each marked local, cheap to reverse or costly to reverse; each non-local one becomes a decision for the owner before your commit is accepted, so leave none out; or "none".
```
