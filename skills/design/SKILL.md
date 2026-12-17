---
name: design
description: Opens a change in the spec-first development flow by turning the material the user brings (an article, a library, a goal with constraints) into a confirmed design record, recalling the common approaches first, verifying only once the direction is right, then running a gap analysis to a decision and capturing settled terms in the glossary. Use when the user wants to explore how to build something, compare approaches, or pin down a direction before a spec exists; not for ordinary questions, and not for changes already clear enough to go straight to spec.
---

# /design: from material to a decision on record

One stage of the flow (`design`, `specify`, `sequence`, `build`, `verify`, `inspect`, `land`, `weed`). The user brings material and a goal; you synthesise, verify what the decision rests on, and write `specs/changes/<name>/design.md`. Later discussion, and `specify`, start from that file, not from this chat.

Formats are not restated here. Read `<skill-base>/../adopt/references/contracts/README.md` for the layout, `design.md` before writing the record, and `glossary.md` before writing a term. When this skill and a contract disagree, the contract wins.

## Principles

- **Synthesise, do not interrogate.** The user opened with material, not answers. Where they have no view yet, propose one with its reasoning and let them react; a question they cannot answer only stalls the design.
- **Recall is cheap, lookups are not.** Answer from what you already know first, labelled as recalled, so the user can reject a wrong direction before anyone spends on research. Look things up only once the direction is confirmed.
- **Recalled is not verified.** A remembered capability can be wrong for this version or this mode (streaming, a provider, a platform). Every fact the decision depends on is checked against a source, document, pinned version or experiment before the user approves.
- **Never ask what the repo can answer.** Facts about the code, history or environment are looked up, not put to the user.
- **One question at a time, with a recommendation.** Each question states the trade-off and your recommended answer with a one-clause reason, worded so a plain "yes" accepts it. Questions are few: only the forks the user must own.
- **No implementation, no spec.** This skill ends at a decision. Requirements, examples and code belong to `specify` and later stages.

## When it does not run

- **No live user** (an unattended or scheduled run): do not design and do not guess decisions. Report the ask as blocked, list the decisions it leaves open, and stop.
- **No `specs/` folder**, here or on the up-to-date default branch: stop and tell the user to run `adopt` first, or to merge its branch; this flow's files have nowhere to go yet.
- **No design needed**: a change with one obvious approach, no external fact at stake and no term in doubt (a bug fix with a known cause, a small addition in an existing pattern) goes straight to `specify`. Say so in one line and stop, unless the user wants the design anyway.

## Step 1. Load only the relevant context

1. Read `specs/README.md`. From its Coverage table pick only the domains the topic touches.
2. Read those `current/<domain>.md` files (or the sections a row points to, under `original/` or in a registered `/<path>` document), the matching sections of `current/decisions.md` if it exists, and the glossary entries for terms in play. Skip the rest; a design that loads the whole spec pays for it on every later turn.
3. Trust each file by its Coverage state. `landed`: confirmed behaviour. `imported, not verified`: the original intent, possibly stale; check what the decision leans on. `none (read the code)`: no spec exists; dispatch `Explore` (the read-only lookup role) to summarise how the code behaves in that area, with `file:line` citations.

Done when you know which specs and terms bear on the topic and how far each can be trusted.

## Step 2. Restate the opening

Write back, in three lines, the Goal, the Constraints and the Material as you understood them (the shape of the record's `## Opening`). The user corrects a wrong frame in one line; a wrong frame found later costs every answer built on it.

The two usual openings:
- "This article or library does X; I want Y. How could I do it, and what gaps remain?" Material leads: say what X does in your own words before mapping it to Y.
- "I want Y under these constraints. What approaches exist?" Constraints lead: say which constraint you think binds hardest.

Done when the user accepts or corrects the restatement.

## Step 3. Common approaches, from recall

List the approaches this field commonly uses for the goal, three to five, each in one or two lines with its main trade-off and the label `(recalled)`. Say which one you lean towards and why, and which ones the stated constraints already rule out. Do not search, clone or read libraries yet.

Ask one question: which direction to pursue (recommendation attached). If the user says the direction is wrong, revise from recall again rather than researching blind.

Done when the user confirms a direction, or narrows to at most two to compare.

## Step 4. Start the change

If no change folder exists for this work, follow `<skill-base>/../adopt/references/start-change.md` now (clean-tree guard, branch `<type>/<name>` or a worktree, `specs/changes/<name>/`). The name comes from the confirmed direction, which is why this happens here and not earlier.

Right after the folder and branch exist, write to `specs/glossary.md` any terms held from Steps 2 and 3 (Step 7). Create `design.md` with Opening and Common approaches filled in. Keep it current as each later step settles, so a resumed session starts from the file instead of this chat.

## Step 5. Verify what the decision depends on

1. List the facts the confirmed direction rests on: an API's behaviour, a library's guarantee, a limit, a version's support for a feature, how the existing code behaves. Mark each one the decision would change on.
2. Dispatch lookups by what they need. Reading this repo goes to `Explore`, which has local read tools only. Web searches, documentation fetches and cloning a library at a pinned version go to `too-te` (the role for fully specified mechanical work, which can run commands). Each brief names the exact question and asks for a short answer with citations (URL with version, or `path:line`), never pasted pages or files. Independent lookups run in parallel.
3. A fact only a run can settle becomes the smallest experiment that decides it. Dispatch it to `too-te` with the exact commands; it runs outside the working tree or under `specs/changes/<name>/verification/scratch/`, and reports the result plus the file holding the output.
4. Record each confirmed fact as a row in Verified facts, and flip its approach from `(recalled)` to `(verified)` where that now holds. A recalled claim that turns out wrong is corrected in place and said aloud to the user, since they may already have reasoned from it.

Done when every fact the decision would change on has a row with a source and a version or experiment.

## Step 6. Gap analysis and options

Write Gap analysis: how others solve this (from the verified material), how this situation differs (the user's constraints, the existing code, the invariants in `current/invariants.md`), and what is missing in between. Then Options and trade-offs: two to four options, each with its gain and its cost, ending with your recommendation.

Present both, then the questions only the user can answer, one at a time, each carrying its trade-off and your recommendation. Stop asking when you can predict the user's answer to the next three questions you would ask. If answers keep reopening settled points after three questions, say the design is not converging and name what is missing (who it serves, what success looks like, which constraint binds).

## Step 7. Glossary, as you go

The moment a term's meaning is settled in discussion, write it to `specs/glossary.md` in the contract's shape; do not batch terms to the end, because a term used for ten turns before it is pinned has already drifted. The one exception: a term settled before the change is opened (Step 4) is held and written right after the change folder and branch exist, so the clean-tree guard of start-change is not tripped.

- Use existing glossary terms in their recorded meaning. When the user uses a term against its definition, point at the entry and ask which meaning holds.
- When a word is vague or overloaded ("account", "request"), propose one precise term and list the rejected synonyms under `_Avoid_`.
- Domain concepts only: no implementation detail, no general programming terms.
- Define a new term in the glossary before it appears in the Decision or Lasting decisions.

## Step 8. Decision

The user decides. Accept only an explicit choice; "whatever you think" is a delegation, so re-ask as a choice between two concrete options. Before approval, confirm every fact the chosen option depends on is in Verified facts; if one is not, go back to Step 5 for it.

Write Decision: the option chosen, who chose it, the date, and why. Then Lasting decisions: only a decision that is hard to reverse, surprising without context, and a real trade-off (all three), stating each of the three in its line. These are appended to `current/decisions.md` when the change is archived, so a weak entry becomes permanent noise; most designs have none, and then the heading stays with no items. After the Decision is written, the record is complete; later work may only add Verified facts rows.

Show the user the final record's Decision and Lasting decisions, plus any glossary terms added. Then commit `design.md` and the glossary changes on the change branch, the subject naming the subject matter in plain words (`docs(specs): add design for dropping unsupported parameters`; the commit rule of the contracts README), since later skills require a clean tree; in local mode nothing is committed. Never push.

## Hand off

End by naming the next skill: run `specify` to write the change's rules and examples from this design. Do not start it, and do not write code: the next step is the user's call.
