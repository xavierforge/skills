# `tour/phase-<N>.md`
Conventions shared by all contract files are in README.md in this folder.

Purpose: a picture-first tour of how one reviewed phase works in the code, so the user can stand behind its pull request without reading the diff line by line. Writer: `tour`, after `inspect` reaches `clean` or `fixed` and before `land`. Reader: the user, through `spec-viewer`, where it is the first thing shown after the flow map.
````markdown
# Tour: <name> phase <N>
Head: <full sha the pointers refer to: the Reviewed head of review/phase-<N>.md, or the current head when run with `current`>
[Replaces: <the Reviewed head, gone from the repo>, confirmed by the user <YYYY-MM-DD>]
## What changed
<one sentence>
- <behaviour, at most three bullets>
## Path of one request
<E id>: <the example's input in a few words>
```mermaid
<sequenceDiagram or flowchart of the modules that example passes through, changed parts highlighted>
```
1. <path:line> <one line>
## What decides
<path:line> <the one place that owns the important decision, one line>
<a small diagram only when the decision branches>
## What guards it
<INV id and rule>; enforced at <path:line>; test that would fail: <test name>, <path:line or command>
## Surprises
- <R id>: <one line> | none
## Start here tomorrow
- <when changing X>: <path:line>
## Check yourself
1. <question>
   - Answer: <answer>
````
Example:
````markdown
# Tour: drop-unsupported-params phase 1
Head: 7c21e0a4d9b2f1e3c5a7b9d0e2f4a6b8c0d2e4f6
## What changed
A parameter Anthropic does not support is removed before the upstream call and reported to the caller and the trace.
- `temperature` sent to an Anthropic-backed model no longer reaches Anthropic.
- The response names each dropped parameter in `x-router-dropped-params`.
- The trace span carries the same list as `dropped_params`.
## Path of one request
E1: `temperature: 0.2` to an Anthropic-backed model.
```mermaid
sequenceDiagram
  participant C as Caller
  participant R as Router
  participant A as Anthropic adapter
  participant U as Anthropic
  C->>R: E1 request with temperature
  R->>A: model resolved
  rect rgb(255, 236, 200)
  A->>A: drop unsupported parameters
  A->>U: E1 request without temperature
  A-->>R: dropped list
  end
  R-->>C: E1 200 with x-router-dropped-params
```
1. src/routes/chat.rs:31 resolves the model and picks the adapter.
2. src/adapters/anthropic.rs:40 walks the request parameters.
3. src/adapters/anthropic.rs:47 checks support; an unsupported one joins the dropped list.
4. src/trace.rs:88 writes the dropped list to the span.
5. src/routes/chat.rs:58 turns the same list into the response header.
## What decides
src/adapters/anthropic.rs:47 keeps or drops each parameter, from the list at src/adapters/anthropic.rs:42.
```mermaid
flowchart LR
  P[Parameter in the request] --> S{Anthropic supports it?}
  S -->|yes| K[Sent upstream]
  S -->|E1 no| D[Dropped and listed]:::hot
```
## What guards it
INV-1 No parameter is dropped silently; enforced at src/adapters/anthropic.rs:52, which returns one list for both the header and the trace; test that would fail: `dropped_is_reported`, tests/anthropic_params.rs:12.
## Surprises
- R11: the header name was not in the spec; `x-router-dropped-params` was chosen and waits for your answer.
## Start here tomorrow
- Another unsupported parameter: the list at src/adapters/anthropic.rs:42.
- Another provider: copy the walk at src/adapters/anthropic.rs:40; header and trace need no change.
## Check yourself
1. Can a parameter be dropped without being reported?
   - Answer: No: dropping and reporting read the one list from src/adapters/anthropic.rs:52; a drop outside it breaks INV-1 and fails `dropped_is_reported`.
2. Which test fails if the support check at src/adapters/anthropic.rs:47 is inverted?
   - Answer: `dropped_is_reported` (tests/anthropic_params.rs:12), because `temperature` would reach Anthropic.
3. Why does a 200 alone not prove E1?
   - Answer: Anthropic may ignore the field itself; only the captured upstream request shows it was removed.
````
Rules:
- The sections are fixed and come in the order above; the whole file stays within about 60 lines. One file per phase, rewritten whole when the code changes after review; it is not a log.
- Pictures first, prose only to label them. Do not restate the spec: name the example id (`E1`) instead of repeating its rule.
- Every code pointer is `path:line` as of `Head:`, which equals the `Reviewed head` of `review/phase-<N>.md`; the viewer warns when they differ, since line numbers may have moved. When that head no longer exists (an archived change after a squash merge), `Head:` may be a replacement the user confirmed (usually the squash commit), and the optional `Replaces:` line records the original; the viewer's warning then stays.
- `Path of one request` names one example id and follows that example only: one `sequenceDiagram` or `flowchart` of the modules it passes through, at most 8 boxes, changed parts highlighted, then numbered steps of `path:line` plus one line each, in the order the request meets them.
- `What decides` is the one place that owns the phase's important decision; a diagram appears only when that decision branches.
- `What guards it` names the invariant (`INV-<n>`, or the rule in one line when it has no id), where it is enforced (`path:line`) and the test that would fail if the guard were removed (name plus `path:line` or the command).
- `Surprises` lists at most three, each pointing at a `record.md` entry by its R id; with none, the section reads `none`.
- `Start here tomorrow` gives two or three pointers: where to begin when changing this area.
- `Check yourself` holds exactly three numbered questions, each followed by an indented `- Answer:` line; the viewer collapses the answers. Ask what the user must know to defend the pull request (where it would break, which test catches what), not wording to recall.
- Diagrams follow the subset and the label rules of the Diagrams section in `spec.md` (glossary words, no code identifiers, at most 8 boxes and 20 arrows); highlight changed boxes with `:::hot`, the hot path with `==>`, and changed messages of a `sequenceDiagram` by wrapping them in `rect rgb(...)` ... `end`.
