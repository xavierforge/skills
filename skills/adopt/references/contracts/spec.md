# `spec.md`
Conventions shared by all contract files are in README.md in this folder.

Purpose: the user reads the first layer before building; the second layer holds the exact blocks that will land in `current/`, grouped by the phase that delivers them. Writer: `specify`; `sequence` assigns Detail blocks to phases; `build` writes decided answers into it, or `inspect`, `land` and `specify` for the decisions they close; the merge script marks phases landed. Readers: `sequence`, `build`, `verify`, `inspect`, `land`, the scripts.
```markdown
# Spec: <name>
## Examples
### E<n> <short title>
- Rule: <the rule in one sentence>
- Example: <concrete input> -> <expected result>
- Observe: <where to look for proof>
- Precondition: <check that the behaviour under test happened, or "none">
## Variations
### V<n> <behaviour>
| <axis> | <axis> | Result |
| --- | --- | --- |
## Diagrams
### G<n> <title>
<one fenced mermaid block, then at most two caption lines>
## Invariants
- INV-<n> (existing, see current/invariants.md)
- INV-<n> (new) <rule>. Counterexample: <what must never happen>
## Open questions
- [ ] Q<n> <question>. Options: <a>, <b>. Recommendation: <a>
## Detail
### Unassigned
#### current/<domain>.md | Add | <block heading>
<the complete final text, exactly as it will appear in current/>
### Phase <N>
#### current/<domain>.md | Replace | <existing block heading>
<the complete new text of that block>
#### current/<domain>.md | Remove | <existing block heading>
```
Example:
```markdown
## Examples
### E1 Dropped parameter is reported
- Rule: A parameter the upstream does not support is dropped and listed in `x-router-dropped-params`.
- Example: POST /v1/chat/completions with `temperature: 0.2` to an Anthropic-backed model -> 200, header `x-router-dropped-params: temperature`, log line field `dropped_params: ["temperature"]`.
- Observe: the upstream request captured in the controlled integration test has no `temperature`; a 200 alone proves nothing, the provider may ignore the field itself.
- Precondition: none
### E2 Dropped parameter is reported on a tool call
- Rule: Dropping `parallel_tool_calls` is reported even when the response is a tool call.
- Example: request with one tool, `tool_choice: auto`, `parallel_tool_calls: false` -> header `x-router-dropped-params: parallel_tool_calls`.
- Observe: response header and the matching trace span.
- Precondition: the response contains a tool call; if not, the result is inconclusive.
## Variations
### V1 Parameter handling per provider
| Parameter | OpenAI | Anthropic | Gemini |
| --- | --- | --- | --- |
| temperature | supported | dropped | supported |
| n | supported | dropped | emulated |
## Invariants
- INV-1 (existing, see current/invariants.md)
- INV-3 (new) The dropped list in the header equals the dropped list in the trace. Counterexample: header says `temperature`, trace says `[]`.
## Detail
### Phase 1 (landed 2026-12-16)
#### current/routing.md | Replace | Parameter translation
The adapter translates parameters after model resolution. A parameter the upstream does not support is dropped, listed in the `x-router-dropped-params` response header and in the trace field `dropped_params`; the request still succeeds.
### Phase 2
#### current/routing.md | Add | Parameter support per provider
Parameter support per provider:

| Parameter | OpenAI | Anthropic | Gemini |
| --- | --- | --- | --- |
| temperature | supported | dropped | supported |
| n | supported | dropped | emulated |

`supported` is passed through, `dropped` is removed and reported as above, `emulated` is served by the router with several upstream calls.
#### current/invariants.md | Add | INV-3 Dropped lists agree
- Rule: The dropped list in the header equals the dropped list in the trace.
- Counterexample: header says `temperature`, trace says `[]`.
```
Diagrams example (the optional section, placed after Variations):
````markdown
## Diagrams
### G1 Where a dropped parameter goes
```mermaid
flowchart LR
  C[Caller] -->|request with temperature| R[Router]
  R --> A[Provider adapter]
  A -->|E1 sent without temperature| U[Upstream]
  A -->|E1 E2 dropped list| H[Response header]
  A -->|E1 same dropped list| T[Trace]
```
V1 says which parameters each provider drops.
````
Rules:
- Core behaviour gets one full example; variations of one behaviour get a table (the cells that differ are the ones to question); system-wide rules are invariants. Tests still cover every table cell.
- The spec settles what only the owner can decide and leaves to the implementer what careful reading of the code can determine; pointers to code seams are not required. Before approval, `specify` asks the owner check, and every question that applies is settled by an example or a table row, or listed as an open `Q<n>`: How are money, quota or counts charged, retries and recovery included? What happens to existing data or state when a rule or option changes, mid-session included? Which rule wins when two apply, and in what order do they run? What does the caller observe on each failure path? Which default changes existing behaviour? What must stay unchanged?
- An example of current behaviour written before a change to an unverified area carries one of two marks at the end of its title. `(existing)`: the behaviour stays true after the change; it is an ordinary example, covered by tasks and re-checked. `(baseline)`: the behaviour is replaced by this change; it is run once before the change as evidence of what was, is never named in a task's `Covers` (the scripts refuse that), is not re-run afterwards, and gets no Detail block, since the new behaviour's block replaces it. One that could not be run ends its `Observe` line with `(not run: <reason>)`.
- `Observe` names the point that proves the claim (external response, captured upstream request, response header, correlated trace), not merely "check the output".
- A change with no external behaviour (refactor, weeding) writes examples as behaviour toward the next developer, for example: "Adding a provider -> the developer writes only format translation; timeouts and transport errors are already handled." All existing examples are re-run unchanged.
- `## Diagrams` is optional. A diagram is for behaviour with states or several steps (a lifecycle, a retry or fallback path, a request crossing modules); a single rule or a table stays text. Each `### G<n> <title>` holds one fenced `mermaid` block and at most two caption lines.
- Diagram labels use glossary terms and the user's words, never code identifiers. At most 8 boxes and 20 arrows; a larger picture becomes a series (G1, G2, ...) where each diagram adds one part to the one before.
- Every arrow or state that asserts behaviour starts its label with the id of the example or table that proves it (`-->|E3 budget exhausted|`), so a diagram never shows behaviour the examples and tables do not have; an arrow without an id only connects.
- The viewer draws `flowchart LR` or `TD`, `stateDiagram-v2` and `sequenceDiagram`; mark changed boxes `:::hot`, the main path `==>`, changed messages inside `rect rgb(...)` ... `end`. Anything else is shown as source. Diagrams never land in `current/`: Detail blocks stay self-contained text.
- Each `####` under Detail is one block, keyed by its target file and heading. `specify` writes every block once, in final form, under `### Unassigned`: what the user and review read is what lands. Block text has no Markdown headings: the script writes it under `## <block heading>`. It is self-contained: it never refers to an example or table by id (`follows the V1 table`), since the reading layer does not land; it states the actual values, as a table when the behaviour is tabular. A new invariant is an Add block to `current/invariants.md`, headed `INV-<n> <title>`, its text a Rule and a Counterexample line.
- Once the phases are approved, `sequence` moves each block under the `### Phase <N>` that delivers it, text unchanged; no block remains under Unassigned when the plan is approved. A behaviour that takes two phases is split into two blocks or placed in the later phase.
- `land` runs the merge script once per phase, `merge <change> --phase <N>`, in the phase's pull request (in local mode, right after that pull request merged). The script refuses unless the change passes the same validation `progress.py` runs and every task of that phase in `tasks.md` is `verified`. It moves the phase's blocks verbatim into `current/` (block heading becomes `##`, `Since: <change name>` appended), then rewrites the heading to `### Phase <N> (landed <YYYY-MM-DD>)`. No skill edits `current/` by hand, except `specify` extracting a section from `original/` (the extraction rule below).
- Add fails if the heading already exists in the target file. Replace and Remove fail if the heading is missing, or if the target block differs from both its text at `Baseline` and the text this change last landed there (another change touched it); a block extracted from `original/` (or copied from a registered document) after `Baseline` counts as unchanged while its body still appears, line for line, in a `Source:` document as that stood at `Baseline`. In local mode, where git has no `current/`, the text at `Baseline` is the copy `sequence` saved in `specs/changes/<name>/baseline/current/`. A failure stops the landing for a person to resolve.
- `land` moves the change folder to `archive/` in the PR where the last phase lands; the design's Lasting decisions are appended to `current/decisions.md` then.
- Allowed edits after approval: answering a Q (tick it and add `Answer: <text>`, followed by `(R<n>)` when the answer came through a `record.md` decision); `sequence` moving blocks out of Unassigned, and splitting a variation table into one table per owning task (each with its own V id, shown to the user at the plan approval); `build`, `inspect` for the decisions it asked, `land` for the `Acted: yes` decisions it closes, or `specify` for a verification decision answered "the spec is wrong", writing decided answers from `record.md` into a section or into a block of a phase not yet landed (a landed block changes only through a new Replace block in a later phase), each named in that entry's `Written to`; the script marking a phase landed.

`current/<domain>.md` is a title, optional `Source:` lines (only in a file holding text extracted from `original/` or copied from a registered document, or imported by an earlier version of `adopt`), then `## <block heading>` blocks. A landed block ends with `Since: <change name>`; a block without `Since:` in an imported file is unverified text.

Extraction rule (`specify`, the first time a change touches a domain whose Coverage row points into `original/` or at a registered document): the section moves into `current/<domain>.md` under `Source: imported from specs/original/<file> on <YYYY-MM-DD>, not verified` (one line per source document). Headings change only so each block sits under exactly one `##` heading: the section heading becomes `##`, a nested heading becomes its own `##` block, prefixed with its parent's heading when the name alone would repeat in the file (block headings must be unique). Body text is copied byte for byte, with no `Since:`. Before moving a section out of `original/`, `specify` runs the adopt survey script on the document (`survey_docs.py <document>`); every `include` reference, code that reads the document's content, is updated in the same commit as the extraction, or, when it cannot be, the conflict is listed as an open question and the section stays where it is until it is answered. In the original, the moved section is replaced by one line, `Moved to specs/current/<domain>.md.`, and the Coverage row now names the `current/` file. When the row names a registered document (`/<path>`: every document in local mode, one left in place in tracked mode), the document is never edited: the section is copied (`Source: imported from <path> ...`, the path from the repository root), no pointer is left, the Coverage row names the `current/` file, and the document's path joins its `Code` cell, so `--drift` reports later edits to the document. When a project rule requires that document to be updated along with a behaviour change, `specify` lists the rule under Assumptions and `sequence` puts the document in the Files of the task that changes the behaviour; the copy in `current/` still changes only by landing.
```markdown
# <Domain>
Source: imported from <path> on <YYYY-MM-DD>, not verified
## <block heading>
<text>
Since: <change name>
```
Example (after phase 1 landed):
```markdown
# Routing
Source: imported from specs/original/SPEC.md on 2026-11-02, not verified
## Model resolution
A request's `model` is matched against the alias table first, then against each provider's model list.
## Parameter translation
The adapter translates parameters after model resolution. A parameter the upstream does not support is dropped, listed in the `x-router-dropped-params` response header and in the trace field `dropped_params`; the request still succeeds.
Since: drop-unsupported-params
```
`current/invariants.md` has the same shape, one block per invariant:
```markdown
## INV-1 No parameter is dropped silently
- Rule: Every dropped parameter appears in the response header and the trace.
- Counterexample: `n: 2` sent to a model without `n` support returns 200 with no header and no log record.
Since: request-tracing
```
