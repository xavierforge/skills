# `specs/README.md`
Conventions shared by all contract files are in README.md in this folder.

Purpose: the single entry point; shows what the living spec covers and the progress of every active change. Writers: `adopt` creates it, `land` and `specify` (when it extracts or copies a section) edit the hand part, the progress script owns the block between the markers. Readers: everyone.
```markdown
# Specs
<hand-written: what this project is, one line>
[Mode: local]
## Coverage
| Domain | File | State | Code | Confirmed |
| --- | --- | --- | --- | --- |
| <domain> | current/<domain>.md, original/<file>[: <section heading>], /<path from the repository root>[: <section heading>], several of these joined by `; `, or none | <state> | <code paths> | <commit or not confirmed> |
## Original documents
- original/<file>
## Project documents
- /<path from the repository root>
<!-- progress:begin -->
## Active changes
### <name>
Branch: <branch> | Tasks: <total> | Implemented: <n> | Verified: <n> | Blocked: <n> | Pending decisions: <n> | Spec phases landed: <n>/<total>

| Phase | Total | Implemented | Verified | Blocked | Re-check at phase end |
| --- | --- | --- | --- | --- | --- |
| <N>: <title> | <n> | <n> | <n> | <n> | <E ids> |
<!-- progress:end -->
```
Example:
```markdown
## Coverage
| Domain | File | State | Code | Confirmed |
| --- | --- | --- | --- | --- |
| invariants | current/invariants.md | landed | | |
| routing | current/routing.md | imported, not verified | src/routing/, src/adapters/ | 4b8e2d1 |
| auth | original/SPEC.md: Authentication | imported, not verified | src/auth/ | not confirmed |
| billing | none | none (read the code) | src/billing/ | not confirmed |
<!-- progress:begin -->
## Active changes
### drop-unsupported-params
Branch: feat/drop-unsupported-params | Tasks: 6 | Implemented: 1 | Verified: 2 | Blocked: 1 | Pending decisions: 1 | Spec phases landed: 1/2

| Phase | Total | Implemented | Verified | Blocked | Re-check at phase end |
| --- | --- | --- | --- | --- | --- |
| 1: Thinnest path | 2 | 0 | 2 | 0 | E1 |
| 2: Every provider | 4 | 1 | 0 | 1 | E2 |
<!-- progress:end -->
```
Rules:
- `Mode: local`, on its own line above `## Coverage`, marks local mode (`adopt local`); without it the mode is tracked. Only `adopt` writes it, and a re-run never changes it.
- A File cell may name a whole document when an area spans several of its sections. Rows follow the code's top-level domains (modules, crates, packages, services; a folder that only groups domains, such as one holding one folder per feature, is not a domain, its children are): domains that the documents describe together in one section share a row, and no row splits below a top-level domain because a document has more sections. `## Original documents`, in tracked mode only and only when needed, lists every document under `original/` that no Coverage row names, one `- original/<file>` line each, so none is forgotten.
- A File cell starting with `/` names a document outside `specs/` by its path from the repository root: a document registered where it is (every document in local mode; in tracked mode one the project still updates, one with a location dependency, one that could not be told, or a coexisting spec). Only a document that states how the system behaves now (a spec, or a hand-written guide, reference page, API description or executable feature file, always registered in place) gives a domain its File cell; decision records do not. A domain several documents describe names them all, joined by `; ` (no script parses the File cell, and `; ` keeps it apart from the `, ` that separates Code paths and from section headings, which rarely hold it), or the folder (`/docs/contracts/`) when they are all its same-kind files. Once `specify` copies a section from a registered document, the document's path (no leading `/`) joins the row's `Code`, so `--drift` lists later edits to it.
- `## Project documents`, in tracked mode only and only when needed, lists every spec document left in place that no Coverage row names, one `- /<path>` line each (a folder of same-kind files as one line ending `/`), so a re-run does not offer it again. A re-run never moves a listed document.
- Coverage is a fixed heading with one row per `current/` file except `decisions.md`, plus each domain whose text is still in `original/` (the file, then `: ` and the section heading when the domain is one section) and each domain known to have no spec. State is exactly one of `landed` (every block in the file ends with `Since:`), `imported, not verified` (some block does not, or the text is still in `original/`), `none (read the code)`. A domain or area missing from it means "not specified", never "no rules". `Code` lists the paths from the repository root the area covers (a directory ends with `/`), separated by `, `; empty for a project-wide file such as `invariants.md`. `Confirmed` is a commit on the default branch at which the area's spec was last confirmed against the code: `adopt` writes `not confirmed`, and `land` sets the merge base with the default branch each time it lands a block into the area's `current/` file. A row with only the first three cells stays valid and reads as no code paths, not confirmed. The progress script's `--drift [<domain>]` reads both: it lists the commits after `Confirmed` that touched `Code` and that the flow did not make (the `Commits:` entries of every change, the pull requests `record.md` names), with author, date and subject, and marks areas never confirmed; no commit message is parsed.
- Counts come from `Status` in `tasks.md` (`Implemented` counts tasks whose status is `implemented`, not yet verified); `Pending decisions` counts `record.md` headings ending in `| decision | pending`; `Spec phases landed` counts `### Phase` headings under Detail in `spec.md` marked `(landed <date>)`, over all of them; the last column copies the phase's `Review at phase end:` line.
- One `###` section per folder under `specs/changes/`, in folder-name order. With no active change the block holds the single line `No active changes.`
- Nothing outside the markers is generated; nothing inside them is hand-edited. The script rewrites the whole block on every run.
- Before writing, the script validates every change with the validator the merge script also uses (the `tasks.md` and `spec.md` rules, and the two against each other); on any error it prints `file:line` messages and writes nothing. The same run regenerates each change's `handoff.md` (see `handoff.md`). `--check` writes nothing and fails when the block or a `handoff.md` is stale.
