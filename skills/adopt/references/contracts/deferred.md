# `specs/deferred.md`
Conventions shared by all contract files are in README.md in this folder.

Purpose: review findings deliberately not fixed now; milestone weeding starts from this list. Writer: `inspect` adds entries; `weed` changes status and may add backlog items of its own, with `Source: weed <YYYY-MM-DD>`; `adopt`, at adoption only, adds leftover work an earlier process left (an unchecked task-list item, a planned item the code does not implement), with `Source: adopt, <path>:<line>` naming its place after adoption (under `specs/original/` for a moved document, else its own path), the item quoted in `Finding`. Leftover work is collected only from finished documents: a document the project still updates keeps its own list. Readers: `weed`, `inspect`.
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
An entry `adopt` creates fills the fields so: `Date` is the adoption date; `Source: adopt, <path>:<line>`; `Finding` quotes the item verbatim; `Why deferred` says why it stays open (left unchecked by the earlier process, planned but not built); `Evidence` names the check that the code lacks it (a searched symbol or path); `Revisit when` names what makes it due (a change touching a path, a ship stage). An item confirmed stale or superseded at adoption is dropped there and gets no entry; an item whose state could not be told is kept, and its `Evidence` says so and what was searched.
```markdown
### D1 | open
- Date: 2026-12-17 | Source: adopt, specs/original/tasks/todo.md:14
- Finding: "- [ ] retry on 429 with backoff"
- Why deferred: left unchecked by the earlier plan, still planned
- Evidence: no 429 handling in src/client.rs (searched `429`, `retry`)
- Revisit when: a change touches src/client.rs
- Resolved:
```
Rules: status is `open`, `done` or `dropped`, in the heading. Only the status word and `Resolved` (commit or reason) are edited in place. Invariant violations never appear here: they are fixed.
