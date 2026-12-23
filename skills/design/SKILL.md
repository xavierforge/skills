---
name: design
description: Takes a change from an open question to the owner's decision, at any point of the discussion, by naming what must be decided, walking one real example through the current code, comparing approaches on checked facts, running one blind spot pass and settling the choice through one key example, then recording it as the draft of the change's spec. Use when the user wants to explore how to build something, compare approaches, or pin down a direction before a spec exists; not for ordinary questions, and not for changes already clear enough to go straight to spec.
---

# /design: from an open question to a decision, through one example

The owner goes deep here so the rest can be handed off. The decision rests on one key example that shows what the owner values; it becomes the spec's first row. Later sessions start from `specs/<change>/spec.md`, not from this chat.

## Any time, any number of times

At the start, mid-research, after a free discussion, or after a decision when new evidence arrives: each call first works out where the discussion stands, from this conversation and the draft spec if one exists, and continues there. What is settled is never asked again; new evidence reopens only what it touches. When the direction itself changes, walk the example through the new direction (Step 2) and compare again (Step 3) before the draft is written or rewritten.

## When it does not run, or stops short

- Ordinary questions are just answered.
- No live user: decide nothing, report the decisions left open, and stop.
- A change already clear enough (one obvious approach, no outside fact at stake, no term in doubt, such as a bug with a known cause): say in one line it goes straight to `specify`, unless the owner wants the design anyway.

## Principles

- **Never ask what can be looked up.** Open a file you can already name and run a single quick command yourself. A search across files goes to `Explore` (the read-only lookup role). The web, a pinned library, or a run that needs its own setup goes to `too-te` (the role for fully specified mechanical work).
- **Label what carries weight.** A consequential claim says where you opened or ran it in this session. One you have not confirmed that way is marked `(recalled)`, `(relayed)` for another agent's report whose evidence you have not opened, or `(predicted)` for behaviour after the change, which no reading can check. When a claim could change the choice, look it up, open the evidence or run it before relying on it. A claim found wrong is corrected aloud.
- **Ask the owner only about choices**, one at a time. Say what each option does in practice, give your recommendation, and never word it so that a plain yes is the easy answer. Before a recommendation, give in one line the strongest reason against it and your answer to it; with no answer, do not recommend yet.
- **Code shows what is, not what must be.** Where a binding outside contract (a protocol, a published format, a vendor interface) says otherwise, the contract still binds.
- **Delegation is an answer.** Where the owner has no view, decide and write it under `### Agreed in discussion` marked `decided on the owner's behalf`, unless the choice is hard to reverse: then show its consequence through the example and ask.

## Before Step 1

If `specs/project.md` is missing, say to run `adopt` first. Read the research notes on the topic and the backlog items that touch it. `specs/archive/` is not read by default: open the spec of an earlier change only when this change alters something that change settled, for why it was settled so, never for what the code does today. A research note is a lead, not a fact: it counts as `(recalled)`, and the one a decision rests on is checked again before the decision, the older the more so.

## Step 1. Name what must be decided

One sentence for what must be decided, then what is settled and what is unclear.

## Step 2. Walk one real example through today's code

Take a concrete input and trace it through the current code with `file:line`, plus the reason from history where the choice depends on it.

If other changes are in progress (other worktrees or unmerged branches with a spec), read the `Purpose` and `What happens` of each. Where this change relies on or alters the same behaviour, tell the owner now and settle the order or the split before going on: the code read here does not show their work yet.

## Step 3. Compare approaches on checked facts

Set out the approaches, each by what it would do to the Step 2 example. What an approach would do is `(predicted)` until something ran.

When a recommendation rests on what a user sees today, run the Step 2 example once through the real interface before recommending (a `too-te` run, given the rules under `## The instance` in `<skill-base>/../verify/SKILL.md`; it owns the instance from start to teardown). If you do not run it, say so in one line: why, and what stays unconfirmed. A recommendation that rests on behaviour that does not exist yet, or a fork only running can settle, gets a throwaway prototype: answer the fork, delete it.

## Step 4. One blind spot pass

When the discussion has converged, dispatch one fresh `kiam-tsa` (the independent verifier role) that took no part in it. Give it paths only, plus the proposed direction in two or three neutral sentences when no draft exists yet, and ask what the owner has probably not considered and could change the design: at most five findings, each with a concrete example, recalled or checked. None is a valid result. Its findings are `(relayed)` until you open their evidence; open it for any that changes the direction or a behaviour. Sort each: overturns the direction (discuss now), changes behaviour (a row or a decision in the draft), implementation only (decide it, `decided on the owner's behalf`), not now (one line in `specs/backlog.md`: what, why not now, when to look again).

## Step 5. Settle through one key example

Choose a concrete case whose outcome shows what the owner values, usually the Step 2 example under the proposed approach: input, expected result, and where it is observed. The decision stands when the owner showed a preference between different consequences, corrected the example, explained a priority, or delegated. A bare yes is weak evidence: show the consequence more concretely once.

Then list the core behaviours, keeping the owner's wording where they described one. More than about five: first group the ones that are variations of one decision, then ask whether it is one change or should be split.

## Write the draft

Once the owner has decided, and every fact whose reversal would change the decision is checked, write `specs/<change>/spec.md` in the format of `## The file` in `<skill-base>/../specify/SKILL.md`:

- `Status: draft`, and `## Purpose`.
- The key example as the first row of `## What happens`, the other core behaviours as further rows. Cells the discussion did not settle stay `?` for `specify`.
- Under `### Agreed in discussion`: the choice in one line, why in one line, with each rejected approach going under `## Detail`, one line each with the reason. A decision that is hard to reverse, surprising without context and a real trade-off (all three) gets `(record)`.
- Everything else stays empty for `specify`.

Before the decision no spec is written; backlog lines and research notes are. If the owner asks to pause, write the same file with the undecided points listed under `### Proposed by the agent` as open.

Research notes: what was learned by investigation and cannot be read from this project's code (how an outside system actually behaves, an approach tried and dropped with the reason, what a prototype showed, measurements) goes to `<topic>.md` in the folder named under `## Research notes` in `specs/project.md`, when it is learned. Each finding has its date and its source: the first-party document with the date it was read, or for an experiment the model or version and the exact request or command, written so it can be run again without any file that is not in the note. Only the distilled finding goes there, a few lines, never raw output or logs, and never a credential or an internal address.

Open the change (branch and folder) as `<skill-base>/../adopt/references/start-change.md` says.

Glossary: the file named under `## Glossary` in `specs/project.md` holds the project's own domain words, one term each with a one sentence meaning and the words to avoid for it, and no implementation detail (it is not a spec and not a place for decisions). Write a term into it when the owner has decided, together with the draft, not while its meaning is still moving; until then use one working word for it and say it is not settled. Create the file with the first term. A note or a term written to a path git tracks is committed on the change's branch when it is written, so the tree is clean before anything is built.

When the owner uses a word against its glossary meaning, or two words for one thing, say so at once and ask which holds. Use glossary terms in everything written.

## Hand off

The next step is `specify`. Do not start it and do not write code.
