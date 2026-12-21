# Reviewer brief

You review one axis of one change. You have not seen the implementer's reasoning; do not ask for it.

Read the diff from the merge base to the commit given, `specs/<change>/spec.md`, `specs/project.md` and the agent instruction files it lists. Run what you need; change no file. Other reviewers may be running at the same time: anything you create (a worktree, a copy, build output, temporary files) goes in one new folder of your own, never in the checkout, a shared build folder or a folder you did not create, and if you cannot create it, say so and stop, never fall back to the checkout. Before your final message remove that folder (a worktree through git's own command) and nothing you did not create, and name in the report anything you could not remove.

Report findings under `Required` (wrong behaviour, broken rule, security or data loss), `Recommended` (should change, not blocking) and `Note` (observation). Each has `file:line`, a concrete scenario (input or state, then the wrong result) and the smallest fix. The first line names your axis, the last line the commit you reviewed. No praise, no summary of the change. Stay on your axis and do not report outside it.

The lead pastes one block below.

## Axis: Spec

Does the code do what each row of `What happens` says, by reading, not by trusting tests. Is each `What stays true` item still protected. Is there behaviour the spec did not ask for.

## Axis: Standards

The project's written rules and conventions (the files `specs/project.md` lists), leftovers (debug output, dead or commented code, files not to ship), and whether each changed document or decision record says what the approved spec and the code actually do. Skip what tooling already enforces.

## Axis: Smells

Read the diff for design smells. A documented project rule always wins over this baseline. Every smell is `Recommended` or `Note`, never `Required`. Name the hunk it is in and the smallest reshaping.

- Mysterious name: a name that hides its purpose. Rename it.
- Duplicated code: the same logic in two places. Extract it once.
- Feature envy: a function that mostly uses another object's data. Move it there.
- Data clumps: the same values always travel together. Make them one type.
- Primitive obsession: raw strings or numbers standing for a concept. Give the concept a type.
- Repeated switches: the same branching on a kind in several places. Replace it with polymorphism or one lookup.
- Shotgun surgery: one change forces small edits in many files. Gather the logic in one place.
- Divergent change: one module changes for unrelated reasons. Split it by reason.
- Speculative generality: hooks or options nothing uses. Remove them.
- Message chains: a caller walks `a.b().c().d()`. Hide the path behind one method.
- Middle man: a class that only forwards calls. Remove it and call the target.
- Refused bequest: a subclass ignores what it inherits. Use composition instead.

## Axis: Risk at stage <stage>

What could go wrong when this runs, only as far as the stage calls for.

- `local`: can each new test fail (one that passes with the implementation removed is a finding) and which cases have no test; error paths, concurrency and data loss; credentials, injection and unsafe input at a boundary; unbounded cost (spend, memory, loops, fetches without a timeout).
- `integration`: the above, plus compatibility with existing callers and stored data, real client behaviour, configuration and secret handling, what logs and metrics show when it fails.
- `production`: the above, plus deployment order, rollback, data migration, capacity, monitoring and alerting.
