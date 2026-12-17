# `design.md`
Conventions shared by all contract files are in README.md in this folder.

Purpose: what was brought in, what was checked, which option was chosen and why. Later discussion starts from this file. Writer: `design`. Readers: `specify`; the merge script appends its Lasting decisions to `current/decisions.md` verbatim when the change is archived.
```markdown
# Design: <name>
## Opening
- Goal: <what the user wants to be true>
- Constraints: <limits the user stated>
- Material: <articles, libraries, prior work the user brought in>
## Common approaches
- <approach> (recalled | verified)
## Verified facts
| Fact | Source | Version or experiment |
| --- | --- | --- |
## Gap analysis
<how others do it, how this situation differs, what is missing>
## Options and trade-offs
1. <option>: <gain> / <cost>
## Decision
<the option chosen, by whom, on what date, and why>
## Lasting decisions
- <decision>: <why it is hard to reverse, what would surprise a reader, the trade-off>
```
Example (excerpt):
```markdown
## Common approaches
- Drop the parameter and report it in a response header (verified)
## Verified facts
| Fact | Source | Version or experiment |
| --- | --- | --- |
| The upstream API returns 400 for an unknown top-level field | provider API reference, errors page | API version 2023-06-01, curl run in scratch/unknown-field.txt |
## Lasting decisions
- Unsupported parameters are dropped, never rejected: clients written for one provider keep working on another; reversing it breaks every such client; the cost is that callers must read `x-router-dropped-params` to notice.
```
Rules:
- Every statement in Common approaches carries `(recalled)` or `(verified)`. A fact the Decision depends on must appear in Verified facts before the user approves.
- At archiving the merge script appends the Lasting decisions list, unchanged, to `specs/current/decisions.md` under `## <change name>` (the file starts with `# Decisions`); a design with no lasting decision adds nothing.
- Lasting decisions holds only decisions that are hard to reverse, surprising without context, and a real trade-off (all three). Everything else stays in the archive.
- The file is complete when the Decision is written; afterwards only Verified facts may gain rows.
