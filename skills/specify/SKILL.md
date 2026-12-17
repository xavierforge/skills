---
name: specify
description: Writes a change's spec in two layers, examples, variation tables, invariants and open questions for the user to read before building, plus the final-form blocks that land in the living spec, and gates on the user's approval. Run manually after design, or directly on a request clear enough to specify, before sequence.
disable-model-invocation: true
---

# /specify: write down a change before it is sequenced

A spec is where misunderstandings are cheap. This skill turns a design (or a clear request) into `specs/changes/<name>/spec.md` with two layers: a short reading layer the user reads before anything is built, and a complete layer that lands in `specs/current/` verbatim. It is one stage of the set (`adopt`, `design`, `specify`, `sequence`, `build`, `verify`, `inspect`, `tour`, `land`, `weed`).

The file formats are not restated here. Read `<skill-base>/../adopt/references/contracts/spec.md` before writing, and `glossary.md` and `README.md` in the same folder for terms and shared conventions. When this skill and a contract disagree, the contract wins.

## Principles

- **Examples, not prose.** People skim rule lists and notice problems in examples. Each rule the user must agree to gets an example, a table row, or a counterexample; the reading layer stays short so it is actually read.
- **One example, three uses.** The same example is read before building, turned into a test in `build`, and re-checked on the real interface in `verify`. So every example is executable: concrete input, concrete expected output, sent through the interface `specs/verification.md` describes. "Works correctly" is not an expected output.
- **Name the proof.** A claim is only as good as where it is observed. A 200 response does not prove a parameter was dropped; the captured upstream request does.
- **Settle what only the owner can decide.** The spec settles what only the owner can decide and leaves to the implementer what careful reading of the code can determine; it needs no pointers to code seams. A silently assumed requirement is the most expensive misunderstanding, so assumptions and open questions go to the user before the spec is final.
- **Look up before asking.** Questions this repo can answer go to `Explore` (the read-only lookup role, local reads only), and ones that need the web or a command go to `too-te` (the role for fully specified mechanical work, which can run commands), not to the user. The user answers only what is a choice.
- **Read narrowly.** Load only the `current/` files the change touches, plus `glossary.md` and `current/invariants.md`. Never the whole `current/` tree, never `archive/`.
- **What is written is what lands.** Detail blocks move into `current/` without rewording, so write them in final form now.

## Step 1. Open the change and gather inputs

1. If `specs/changes/<name>/design.md` exists, the change is open. An undecided Decision (`Choice: undecided`, or an earlier-shape one empty or a placeholder): stop and point to `design`. The Decision and Lasting decisions bound the spec; the key example becomes E1 with its consequence and observation point (earlier shape: the case the Decision rests on, under Assumptions, else ask the owner for that one case); a spec that loses what the decision valued is wrong. Each `For the spec` item becomes an example or an open question. What design settled is not asked again unless a new example shows a consequence not known then.
2. Otherwise the input is the user's request. If it needs options and trade-offs weighed, suggest `design` and stop before opening anything; if not, run `<skill-base>/../adopt/references/start-change.md` (clean tree, fresh default branch, branch or worktree, change folder).
3. From `specs/README.md` Coverage, find the domains the change touches and note each one's state. Run `python3 <skill-base>/../adopt/scripts/progress.py --root <project root> --drift <domain>` for each: code changed outside the flow since its spec was last confirmed (or an area never confirmed) means read what changed and check the spec text against the code first; a contradiction becomes an open question, as in Step 3. Read those `current/<domain>.md` files, `specs/glossary.md`, `specs/current/invariants.md` (if present), and the Real interface, Drive and Observe sections of `specs/verification.md`.
4. **Extract on first touch.** A touched domain whose Coverage row points into `specs/original/` or at a registered document (`/<path>`) is first brought into `current/<domain>.md` by the extraction rule of `spec.md`, through `too-te`; then read it there. From `original/` the section moves (verbatim, a one-line pointer left, the Coverage row updated); before that, run `python3 <skill-base>/../adopt/scripts/survey_docs.py --root <project root> <document>` and handle each `include` line by the extraction rule (updated in the same commit, or an open question). From a registered document, in either mode, the section is copied, the document never edited, and its path joins the row's `Code`; a project rule that requires the document to be updated with a behaviour change goes under Assumptions, for `sequence` to give that update to the task that changes the behaviour. The extraction is committed with the spec.

## Step 2. Surface assumptions and open questions

Before writing `spec.md`, list for the user:

- **Assumptions**: what you are taking as given (scope, interface, data, which existing behaviour stays). End with "correct me now or I proceed with these."
- **Out of scope**: what this change deliberately does not do, one line each with why. It stops scope from growing silently during `build`.
- **Open questions**: only real choices, each with options and a recommendation.

Dispatch `Explore` for every factual question first (how the code behaves today, what a config allows, which callers exist), and fold the answers in as facts. Keep the list short; a question without a recommendation is not ready to ask.

## Step 3. Confirm existing behaviour first (brownfield)

When an area the change touches is `imported, not verified` or `none (read the code)` in Coverage, the current behaviour is unknown, and a change built on a guess inherits it. Before specifying the change:

1. Write that area's existing behaviour as examples, limited to what the change touches, each titled with one of two marks so the user reads it as what is, not what changes. `(existing)`: the behaviour stays true after the change; it is an ordinary example, covered by tasks and re-checked. `(baseline)`: the change replaces it; it is evidence of what was, run only here, never covered by a task or re-run.
2. Run them against the real interface per `specs/verification.md`; dispatch `too-te` with the exact commands. Keep raw output in `verification/scratch/`. An example that could not be run keeps the line `Observe: ... (not run: <reason>)`.
3. Where the result contradicts an imported block, do not pick a side: add an open question (the code may be wrong, or the document may be).
4. Give each confirmed `(existing)` behaviour a Detail block: an Add to `current/<domain>.md` for an area with no spec, or a Replace of the imported block it confirms (keeping its heading) for imported text. Landing adds `Since:`, which is what turns the area from unverified to verified. A `(baseline)` example gets no block: the new behaviour's block replaces it.

Do not reverse-engineer the whole area from code: only behaviour the change touches is confirmed, and only by running it.

## Step 4. Write the reading layer

Write the `Examples`, `Variations`, `Diagrams`, `Invariants` and `Open questions` sections of `spec.md`:

- **Core behaviour**: one full example per behaviour. Rule in one sentence, concrete input and expected result, `Observe` naming the observation point (external response, captured upstream request, response header, correlated trace), and `Precondition`.
- **Precondition**: where the behaviour under test may not happen at all (a model that may not call the tool, a cache that may already be warm), name the check that it did happen; otherwise the run is inconclusive, not a pass. Write `none` when no such check is needed.
- **Variations** of one behaviour: one table, the axes as columns. The cells that differ are what the user questions; tests still cover every cell.
- **Diagrams**, optional, for behaviour with states or several steps: a `### G<n>` per the contract's Diagrams rules, each asserting arrow labelled with the example or table id that proves it.
- **Invariants**: list existing ones the change could break as `(existing, see current/invariants.md)`. A new system-wide rule is one sentence plus a counterexample, what must never happen.
- **No external behaviour** (refactor, weeding): examples describe behaviour toward the next developer ("adding a provider -> only format translation is written; timeouts are already handled"). State that every existing example is re-run unchanged.
- **Open questions**: the ones from Step 2 still unanswered, each `Q<n>` with options and a recommendation.

Use glossary terms throughout. When a term's meaning is settled in this discussion, write it to `specs/glossary.md` then, not at the end; never use a new term in the spec before it is defined there.

## Step 5. Write the complete layer

Under `## Detail`, write every block once, in final form, under `### Unassigned`: each `#### current/<domain>.md | Add, Replace or Remove | <heading>` with the full text it will have in `current/`. `sequence` assigns the blocks to phases; the merge script lands them verbatim.

- Every example except a `(baseline)` one, every table and every new invariant is covered by some block; a new invariant is an Add block to `current/invariants.md`.
- Replace and Remove name a heading that exists today in the file read in Step 1; Add names one that does not.
- Block text holds no Markdown headings and no phase or task references: it describes the system after landing, not the change.
- Block text never refers to an example or table by id ("follows the V1 table"): the reading layer does not land. State the actual values, as a table when the behaviour is tabular.

## Step 6. Approval gate

First run the owner check of the `spec.md` contract: for each question that applies (how money, quota or counts are charged, retries and recovery included; what happens to existing data or state when a rule or option changes, mid-session included; which rule wins when two apply, and in what order; what the caller observes on each failure path; which default changes existing behaviour; what must stay unchanged), point to the example or table row that settles it, or add it as an open `Q<n>` with options and a recommendation.

Tell the user exactly what to read: the Diagrams if any, the Examples, the Variations tables, the Invariants and the Open questions. The Detail layer need not be read; it restates the same behaviour in final form for later agents and lands verbatim.

Ask them to answer the open questions and approve or request changes. Write each answer back as the contract allows (tick the `Q<n>` and add `Answer: <text>`) and update the examples and blocks it affects. Repeat until the user approves.

Stop after asking. Do not start planning, write tasks, or touch code in the same turn: planning starts only after an explicit approval in a later turn. On that approval, commit `spec.md`, the glossary changes and any extraction from Step 1 on the change branch, the subject saying what the spec covers in plain words (`docs(specs): specify dropping unsupported parameters`), since later skills require a clean tree; in local mode nothing is committed. Never push.

## Answering a verification decision

When the user answers a decision `verify` recorded with "the spec is wrong", skip Steps 1 to 6: edit the example, table row or not yet landed Detail block as the answer says (the "Allowed edits after approval" rule of `spec.md`), fill `Answer` and `Written to`, set the heading to `decided`, set each task it names to the state the result precedence of `tasks.md` gives, run `python3 <skill-base>/../adopt/scripts/progress.py --root <project root>`, and commit with a subject that names the corrected rule in plain words (local mode: no commit). The next step is the one the regenerated `handoff.md` names.

## Hand off

End by naming the next skill: run `sequence` to cut the work into phases and tasks and assign the Detail blocks. Remind the user that `spec.md` is now the reference `build`, `verify` and `inspect` check against.
