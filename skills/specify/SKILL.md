---
name: specify
description: Writes the agreement for one change as a short local spec the owner can review in minutes, has an uninvolved agent challenge it, and gates on the owner's approval. Run after design, or directly on a request already clear enough. With the argument short, for a small change asked for on the spot, it writes a brief spec without the challenge and goes straight on to deliver.
disable-model-invocation: true
---

# /specify: write down the agreement before building

A spec is where misunderstandings are cheap. This skill writes `specs/<change>/spec.md` in the project's local working folder (created by `adopt`, never committed). It does one job: write down the agreement and get it approved. It does not interview (that is `design`) and does not plan tasks (that is `sequence`).

## The short form

`/specify short <what to change>` is for a small change the owner asks for on the spot. Only the owner typing it selects it, never the agent; if the approach or how far to go is still open, say so and stop, as under `## Inputs`.

- Write only `Purpose`, `What happens` and `What stays true`, leave the other sections empty, and run each row once yourself as `## Independent challenge` says. Dispatch no challenge and do not offer `quiz`.
- Ask only about a real trade-off, one question per message, in the way `## Approval gate` describes.
- Typing the command is the owner's approval, with the run going as far as a draft pull request. Once the rows have run and any question is answered, set `Status: approved <date>, run: draft pull request`, show the owner what stands above `## Detail`, and in place of the stop under `## After approval` go straight on with `<skill-base>/../deliver/SKILL.md` in this session.

## Inputs

- If `specs/<change>/spec.md` already exists as a draft, build on it (one from `design` holds the purpose, the decided choice and the key example) and do not ask again what was settled there.
- Otherwise the input is the owner's request. If the approach, how far to take it, or whether it is worth doing is still open, suggest `design` and stop, even when what to build is already decided. If the request is clear, open the change first as `<skill-base>/../adopt/references/start-change.md` says.
- Read `specs/project.md` (conventions noted by `adopt`), and the glossary and the research notes on the topic that it points to. Use the glossary's terms; a term whose meaning this spec settles is written there when the owner approves; if that path is tracked, commit it on the change's branch then. What a run of existing behaviour shows about an outside system goes into the research notes.
- Open a file you can already name and run a single quick command yourself. A search across files goes to `Explore` (the read-only lookup role). The web or a run that needs its own setup goes to `too-te` (the role for fully specified mechanical work). The owner is asked only about choices.

## The file

````markdown
# <change name>
Status: draft
Branch: <the change's branch, exactly>
## Purpose
<one sentence: whose situation improves and how. One sentence: where the change stops.>
## What happens
| # | Input | Decision | Expected output | How to see it |
| --- | --- | --- | --- | --- |
## What stays true
- <nearby behaviour or rule that must not change, with a concrete example where confusion is plausible>
## Decisions
### Agreed in discussion
### Established from existing behaviour
### Proposed by the agent
## Independent challenge
## Detail
````

- What happens: the core behaviours, usually two to four rows. Each row is executable: concrete input, the decision and why, concrete expected output, and how to see it through the project's real interface (the method only, no results). "Works correctly" is not an expected output: name an observation that would differ if the behaviour were wrong (a success status alone often proves nothing).
- More than five rows: are they variations of one decision (move them to Detail as a table) or separate changes (suggest splitting)? Never hide a consequential decision to shorten the table.
- What stays true: rules that must not break and the neighbouring behaviours most likely to be disturbed, with an unchanged example where confusion is plausible.
- Decisions come in three kinds, kept apart because they deserve different attention. Agreed in discussion: one line each. Established from existing behaviour: one line each with a `file:line` or the command that showed it (behaviour no test shows: run it once through the real interface and cite that). Proposed by the agent: each with its consequence and the alternative, for example "Keys expire after 24 hours. A later retry could create a second order. Alternative: never expire." The owner's attention goes here.
- A decision that is hard to reverse, surprising without context and a real trade-off (all three) is also marked `(record)`: `land` writes it to the project's decision record. Anything less is not marked.
- Detail is for agents: variation tables, edge cases with expected results, error paths, out of scope items with a line of why (something set aside for later goes to `specs/backlog.md` in one line). No implementation plan or code pointers.

## Independent challenge

For any probe or prototype that runs the project, here or above, follow the rules under `## The instance` in `<skill-base>/../verify/SKILL.md`, and give that path to the agent that runs it; whoever runs the probe owns the instance from start to teardown.

Before the challenge, run each row's `How to see it` once yourself on the default branch, with the configuration the row's own recipe names and nothing added; where a row compares old with new, with the spec's other decisions applied. Record today's output under Detail. A check that does not run as written, or that would give the same result whether or not the behaviour is there, is rewritten before anyone else reads it.

Then, before asking the owner, dispatch one fresh `kiam-tsa` (the independent verifier role) that took no part in the discussion.

- Give it paths only: the code areas touched and the spec. Tell it to read the Detail and the code first, and to reconstruct the important decisions before reading the top sections.
- It reports what the top sections omit or soften compared with that reconstruction, boundary inputs a core behaviour does not settle, conflicts with existing behaviour or project rules, every example number recomputed independently, and whether each "How to see it" would distinguish success from failure.
- Fix plain errors. A needed choice becomes a Proposed decision or a question.
- Under `## Independent challenge` write the objections still open and the most consequential counterexample it tried, each linking to the Detail line it concerns.
- A boundary case where present behaviour does not change and no rule is violated goes in Detail as an observation, not a requirement.

## Approval gate

Tell the owner to read everything above `## Detail` and nothing else, and that `quiz` is there if they want to check their reading first.

- First explain the approach in plain words with one concrete example (who does what, and what they then see). Then list as settled, one line each, every item whose answer follows from an existing rule (the spec's own decisions, `specs/project.md`, the owner's standing instructions): those are not asked, the list is there so the owner can object.
- Then ask one question per message, only for a real trade-off, the most consequential first, and wait for the answer before the next. A question on how far the change should go or whether it is worth doing comes before any other. If a recommendation reverses under the owner's follow-up question, say the choice is not settled and that the weighing belongs in `design`.
- Each question must be answerable without opening the spec or the code. Give the situation in everyday words with one concrete example (who does what), what happens under the recommended answer and under the alternative as something the owner or a user would observe, and which one is recommended and why in one clause. For a change nobody outside would observe (a refactor), say instead what goes wrong for the next person who changes that code under each answer, and how large the change is.
- Use the owner's words, and explain in a clause any term that is not in the glossary or was coined during this change. Restate a row instead of pointing at its number, say what the code does instead of naming an identifier, and give one clause on why a number (commits, files, requests, cost) is that size.
- Write the answers back. A Proposed decision the owner confirms moves to Agreed.
- The same sitting settles how far the run may go, an explicit owner choice: finish locally, or push the branch and open a draft pull request. Agreement about behaviour never implies permission to publish. If the change needs outside access at all, any limit on spending or that access is asked in the same sitting and written under `Agreed in discussion`, so the session that runs the change sees it.
- Anything a `How to see it` needs that the agent cannot obtain itself (a credential, paid access, an account, a device, a step only a person can take) is listed with the settled items: which row needs it, and how the owner supplies it before the run starts, in the way `specs/project.md` notes for the project. A row whose check cannot run without it says so now, not after the build.
- Approval is the owner's explicit word, never inferred from the answers alone. When the last question is answered without it, write the answers back and ask for it in one line, without listing the items again. Then set `Status: approved <date>, run: local` or `run: draft pull request`.
- If feasibility or a way to observe success is still unknown, do not ask for approval. Investigate first, or settle a fork only running can settle with a throwaway prototype, deleted afterwards.

## After approval

- A wording-only edit needs nothing. When an expected output, a decision, a `What stays true` item, or a Detail case in a way that changes what was agreed, has to change, set `Status: draft` at once, before asking; work on the affected rows stops until the owner approves again, and whoever is building is told which rows changed. Anything else noticed afterwards, once checked against the spec and the code, goes to Detail as an observation and the owner is not asked.
- Stop after asking, and stop again after approval: never plan or touch code in the same turn. The `run:` value records how far a run may go, not that one has started. The owner starts it by invoking `deliver` (the whole run) or `sequence` (step by step). Say in one line that the spec is approved, that nothing more is needed from the owner in this session, and which of the two to invoke in a new session.
