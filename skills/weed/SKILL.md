---
name: weed
description: Finds the mistake classes that keep recurring in this repo and proposes making each one impossible by structure, changing nothing before the owner rules. Run by hand when the owner has corrected the same thing twice or a review found the same kind of defect again.
disable-model-invocation: true
---

# /weed: stop repeated mistakes by structure

A bad form left in the repo gets copied by the next agent that reads it. Assume each contributor sees only the files it opened and copies the nearest example. Run this by hand when the owner has corrected the same thing twice, or a review found the same kind of defect again. It is not part of every change.

## Find the classes

Evidence sources:

- recent commits, especially fixes and reverts
- review comments on pull requests, if the forge is reachable
- the project's agent instruction files
- comments that explain a workaround
- `specs/backlog.md`
- what the owner just corrected in this session

A class counts once it has happened twice. Every class cites its evidence: a commit, a file and line, or a backlog line. A class with no evidence that can be opened is dropped. Searches across files go to `Explore` (the read-only lookup role); commits and review comments you read yourself, since that role may have no shell.

## Pick the level

Take the highest level that can hold, in this order:

1. Architecture that makes the wrong form impossible to write: one owner per piece of state, one supported way per task, internals hidden, hand-synced lists replaced by one source, old ways deleted once their callers moved.
2. Types, so the bad state cannot be constructed.
3. A lint or CI check whose error names what to use instead. When the pattern is already common, fail only on new occurrences.
4. A behavioural test.
5. Documentation or an agent rule, last, only for judgment that cannot be checked.

Deleting an old interface applies to internal interfaces only. An external contract (public API, wire format, stored data, config key) stays until the owner decides.

## Propose, then stop

One short ranked list. Each item: the class, its evidence, the level chosen with one clause on why a higher level cannot hold, the change and how it would have stopped each cited case, what it costs to keep (an exception list, a wider refactor, one more guard), whether behaviour changes. A change that would not have stopped its own evidence is not proposed.

Wait for the owner to accept, reject or set aside each item. A set-aside item gets one line in `specs/backlog.md`.

## Carry out

- A small, fully specified fix goes to `too-te` (the default implementer role): one commit per class, the fix together with its check, on its own branch, not pushed. Before anything from it is published, a fresh `kiam-tsa` (the independent verifier and reviewer role) reviews the diff.
- Anything larger becomes a change through `design` or `specify`.
- Every new check must be seen failing on the original mistake (the commit before the fix, or a minimal fixture) and passing on the current tree. A check that cannot be made to fail is not added.

## Rule table

For each rule that gained an enforcer, keep a row in a `## Rule enforcement` table (columns Rule, Enforced by) in the project's agent instruction file. Drop a row once its mistake can no longer be written. A rule already in the table with nothing enforcing it is a repeat.

## Optional

A reviewer from a different model family than the main session may do the search, when one is reachable. It is not required.

## End

Report each class with its evidence, the level chosen, and what was done or is waiting.
