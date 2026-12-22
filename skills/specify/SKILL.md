---
name: specify
description: Writes the agreement for one change as a short local spec the owner can review in minutes, has an uninvolved agent challenge it, and gates on the owner's approval. Run after design, or directly on a request already clear enough.
disable-model-invocation: true
---

# /specify: write down the agreement before building

A spec is where misunderstandings are cheap. This skill writes `specs/<change>/spec.md` in the project's local working folder (created by `adopt`, never committed). It does one job: write down the agreement and get it approved. It does not interview (that is `design`) and does not plan tasks (that is `sequence`).

## Inputs

- If `specs/<change>/spec.md` already exists as a draft, build on it (one from `design` holds the purpose, the decided choice and the key example) and do not ask again what was settled there.
- Otherwise the input is the owner's request. If options still need weighing, suggest `design` and stop; a recorded decision on what to build does not settle how far to take it or whether it is worth it, and when that is open it is weighing. If the request is clear, open the change first as `<skill-base>/../adopt/references/start-change.md` says.
- Read the glossary named in `specs/project.md` and use its terms; a term whose meaning this spec settles is written there when the owner approves, on the change's branch.
- Read the research notes on the topic (the folder named under `## Research notes` in `specs/project.md`); what a run of existing behaviour shows about an outside system is also noted there.
- Read `specs/project.md` (conventions noted by `adopt`: how to run the project and its checks, where decision records go, which documents describe behaviour).
- Facts the repository can answer go to `Explore` (the read-only lookup role). Facts that need a command or the web go to `too-te` (the role for fully specified mechanical work). The owner is asked only about choices.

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

For any probe or prototype that runs the project, here or above, follow the instance rules of `verify`.

Before asking the owner, dispatch one fresh `kiam-tsa` (the independent verifier role) that took no part in the discussion.

- Give it paths only: the discussion record if any, the code areas touched, and the spec. Tell it to read the Detail and the code first, and to reconstruct the important decisions before reading the top sections.
- It reports what the top sections omit or soften compared with that reconstruction, boundary inputs a core behaviour does not settle, conflicts with existing behaviour or project rules, every example number recomputed independently, and whether each "How to see it" would distinguish success from failure.
- Fix plain errors. A needed choice becomes a Proposed decision or a question.
- Under `## Independent challenge` write the objections still open and the most consequential counterexample it tried, each linking to the Detail line it concerns.
- A boundary case where present behaviour does not change and no rule is violated goes in Detail as an observation, not a requirement.

## Approval gate

Tell the owner to read everything above `## Detail` and nothing else, and that `quiz` is there if they want to check their reading first.

- Ask once, in one numbered batch: each Proposed decision and open question. Ask again only if an answer opens a new decision. End the batch with one line saying that the answers plus the owner's word of approval, in the same reply, settle it. If only some items are answered, ask again only those.
- When the items turn on how far the change should go or whether it is worth doing, not on what the expected outputs are, ask that one question alone first. If a recommendation reverses under the owner's follow-up question, do not issue the batch again: say the choice is not settled and that the weighing belongs in `design`.
- Each item must be answerable without opening the spec or the code. Write it as: the situation in everyday words (who does what, with one concrete example), what happens under the recommended answer, what happens under the alternative, and which one is recommended and why in one clause. Describe both outcomes as something the owner or a user would observe, not as a code change. When the change alters nothing anyone outside would observe (a refactor), describe instead what goes wrong for the next person who changes that code under each answer, and how large the change is.
- Use the owner's words. A term that is not in the glossary, or that was coined during this change, gets a clause of explanation the first time it appears in the batch; an identifier from the code never stands in for a description. Do not point at a row or section by number without restating it.
- A number the owner will see (commits, files, requests, cost) comes with one clause on why it is that size.
- Write the answers back. A Proposed decision the owner confirms moves to Agreed.
- The same sitting settles how far the run may go, an explicit owner choice: finish locally, or push the branch and open a draft pull request. Agreement about behaviour never implies permission to publish. If the change needs outside access at all, any limit on spending or that access is asked in the same batch.
- Anything a `How to see it` needs that the agent cannot obtain itself (a credential, paid access, an account, a device, a step only a person can take) is listed in the same batch: which row needs it, and how the owner supplies it before the run starts, in the way `specs/project.md` notes for the project. A row whose check cannot run without it says so now, not after the build.
- Approval is the owner's explicit word, never inferred from the answers alone. When every item is answered without it, write the answers back and ask for it in one line, without listing the items again. Then set `Status: approved <date>, run: local` or `run: draft pull request`.
- If feasibility or a way to observe success is still unknown, do not ask for approval. Investigate first, or settle a fork only running can settle with a throwaway prototype, deleted afterwards.

## After approval

- A wording-only edit needs nothing. An edit that changes an expected output, a decision, a `What stays true` item or a binding Detail case sets `Status: draft` at once, before asking; work on the affected rows stops until the owner approves again, and whoever is building is told which rows changed.
- After approval the owner is asked again only when the agreement must change. Something noticed afterwards is checked first against the spec and the code: if no expected output, decision or `What stays true` item changes, it goes to Detail as an observation and the owner is not asked.
- Stop after asking, and stop again after approval: never plan or touch code in the same turn. The `run:` value records how far a run may go, not that one has started. The owner starts it by invoking `deliver` (the whole run) or `sequence` (step by step). Say in one line that the spec is approved, that nothing more is needed from the owner in this session, and which of the two to invoke in a new session.
