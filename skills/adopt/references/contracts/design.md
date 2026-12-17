# `design.md`
Conventions shared by all contract files are in README.md in this folder.

Purpose: what had to be decided, how things work today, and which choice was made through which example, and why; a later session starts here. Writer: `design`. Readers: `specify` (the key example becomes E1), the merge script (Lasting decisions).
```markdown
# Design: <name>
## Destination
- Goal: <what the owner wants to be true>
- Constraints: <limits the owner stated>
- To decide: <one sentence>
- Still unclear: <open points, or "none">
## Present
- Example today: <one real case and what happens now, file:line>
- Background: <why, from commits or pull requests, where the choice depends on it>
- Sources: <claim> (checked): <source with version, or experiment>
## Decision
- Choice: <the approach chosen, or "undecided">
- Key example: <concrete input> -> <expected result>; observed at <observation point>
- Consequence accepted: <in the example's terms>
- Reason: <why>
- Decided by: <owner, or decided on the owner's behalf>, <YYYY-MM-DD>
- Also decided: <implementation-only points, decided on the owner's behalf, or "none">
- For the spec: <behaviour points to settle there as examples, or "none">
- Not now: <item: reason, or "none">
## Lasting decisions
- <decision>: <why it is hard to reverse, what would surprise a reader, the trade-off>
```
Example (excerpt):
```markdown
## Decision
- Choice: drop the parameter and name it in a response header
- Key example: `logit_bias` sent to a provider without it -> 200, no `logit_bias` upstream, `x-router-dropped-params: logit_bias`; observed at the captured upstream request and the response header
- Consequence accepted: a caller relying on `logit_bias` notices only through the header
- Reason: clients written for one provider keep working on another
- Decided by: owner, 2026-12-14
## Lasting decisions
- Unsupported parameters are dropped, never rejected: clients written for one provider keep working on another; reversing it breaks every such client; the cost is that callers must read `x-router-dropped-params` to notice.
```
Rules:
- Consequential claims carry `(recalled)` or `(checked)`; a fact whose reversal would change the Decision is checked before the Decision is written.
- `Choice: undecided` marks a draft saved at a pause: `specify` refuses it, `design` resumes from it.
- Lasting decisions holds only decisions that are hard to reverse, surprising without context, and a real trade-off (all three). At archiving the merge script appends the list, unchanged, to `specs/current/decisions.md` under `## <change name>` (the file starts with `# Decisions`).
- Once the Decision is written, later work only adds Sources lines, unless new evidence reopens it through `design` (a new date).
- A record in the earlier shape (Opening, Common approaches, Verified facts, Gap analysis, Options and trade-offs) stays valid; an edit adds only what is missing.
