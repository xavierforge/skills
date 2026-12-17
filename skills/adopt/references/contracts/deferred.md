# `specs/deferred.md`
Conventions shared by all contract files are in README.md in this folder.

Purpose: review findings deliberately not fixed now; milestone weeding starts from this list. Writer: `inspect` adds entries; `weed` changes status and may add backlog items of its own, with `Source: weed <YYYY-MM-DD>`; `adopt`, at adoption only, adds leftover work an earlier process left (an unchecked task-list item, a planned item the code does not implement), with `Source: adopt, <path>:<line>` naming its place under `specs/original/` (in local mode, its own path), the item quoted in `Finding`. Readers: `weed`, `inspect`.
```markdown
### D<n> | open
- Date: <date> | Source: <change name>, review round <n>
- Finding:
- Why deferred:
- Evidence:
- Revisit when:
- Resolved:
```
Example:
```markdown
### D4 | open
- Date: 2026-12-16 | Source: drop-unsupported-params, review round 1
- Finding: each adapter keeps its own copy of the unsupported-parameter list
- Why deferred: speculative abstraction; only two adapters use it today
- Evidence: src/adapters/anthropic.rs:42, src/adapters/gemini.rs:57
- Revisit when: a third adapter adds a list
- Resolved:
```
Rules: status is `open`, `done` or `dropped`, in the heading. Only the status word and `Resolved` (commit or reason) are edited in place. Invariant violations never appear here: they are fixed.
