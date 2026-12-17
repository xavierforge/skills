---
name: design
description: Takes a change from an open question to the owner's decision, at any point of the discussion, by naming what must be decided, walking one real example through the current code, comparing approaches on checked facts, running one blind spot pass and settling the choice through one key example, then recording it as the change's design. Use when the user wants to explore how to build something, compare approaches, or pin down a direction before a spec exists; not for ordinary questions, and not for changes already clear enough to go straight to spec.
---

# /design: from an open question to a decision, through one example

One stage of the flow (`design`, `specify`, `sequence`, `build`, `verify`, `inspect`, `land`, `weed`). The owner goes deep here so the rest can be handed off. The decision rests on one key example that shows what the owner values; it becomes the spec's first example, a test, and `build`'s before and after explanation. Later sessions start from `specs/changes/<name>/design.md`, not from this chat.

Formats are not restated here. Read `<skill-base>/../adopt/references/contracts/README.md` for the layout, `design.md` before writing the record, and `glossary.md` before writing a term. When this skill and a contract disagree, the contract wins.

## Any time, any number of times

At the start, mid-research, after a free discussion, or after a decision when new evidence arrives: each call first works out where the discussion stands, from this conversation and from the change's `design.md` if one exists (on a branch the owner names, resumed by start-change), and continues there; what is settled is never asked again. No mode question, no arguments. New evidence outranks a recorded Decision, in either shape, and reopens only what it touches.

## Principles

- **Never ask what the repo can answer.** Code, history and environment are looked up.
- **Label what carries weight.** Each consequential claim, not every sentence, is `(recalled)` or `(checked)`; look it up at once whenever it could change the recommendation or the choice. Experiment results the owner brings count as checked, with their source and version. A recalled claim found wrong is corrected aloud.
- **Compare by consequence**: what would actually happen in a concrete case.
- **Ask little, ask well.** Only what changes direction or behaviour, one question at a time. Explain any term the question uses, say what each option would do in practice, give your recommendation, and never word it so that a plain yes is the easy answer.
- **Delegation is an answer.** Where the owner has no view or delegates, decide and record `decided on the owner's behalf`, unless the choice is hard to reverse: then explain its consequence through the example and ask.

## When it does not run, or stops short

- **No live user** (an unattended or scheduled run): decide nothing; report the ask as blocked with the decisions it leaves open, and stop.
- **No `specs/` folder**, here or on the up-to-date default branch: discuss freely, but when recording is due (a decision or a pause), stop and point to `adopt`, or to merging its branch.
- **No design needed**: one obvious approach, no external fact at stake and no term in doubt (a bug fix with a known cause, a small addition in an existing pattern): say in one line that it goes straight to `specify`, and stop, unless the owner wants the design anyway.

## Nothing in the repository before the decision

No branch, no change folder, no glossary edit: hold terms in the conversation and run experiments outside the repository, so exploration that ends without a change leaves nothing behind. Two exceptions:
- **Pause**: the owner stops, or continues in another session. Record now (below) a draft `design.md` with `Choice: undecided`, plus the terms held so far; a new session resumes from it.
- **Change already open**: keep `design.md` and the glossary current as each step settles.

## Step 1. Name the destination

One sentence for what must be decided, then what is settled and what is still unclear (the record's Destination), so a wrong frame is corrected in one line now rather than found later.

## Step 2. Understand the present

Walk one real example through the current code, with `file:line`, looked up by `Explore` (the read-only lookup role), plus the reason from commits or pull requests where the choice depends on it. Code is evidence of present behaviour for its version and configuration only; a binding external contract (a provider's API, a protocol, a published format) still binds where the code violates it.

Read specs narrowly: from the Coverage table of `specs/README.md`, only the touched domains' `current/<domain>.md` (or the sections a row points to), the matching `current/decisions.md` sections and the glossary terms in play. `landed` is confirmed; `imported, not verified` may be stale, so check what the decision leans on; `none (read the code)` leaves only the code.

## Step 3. Discuss approaches

Set out the approaches worth weighing, each by what it would do to the Step 2 example. Lookups that need the web, a pinned library or a run go to `too-te` (the role for fully specified mechanical work, which can run commands), in parallel when independent: one exact question per brief, a short cited answer (URL with version, or `path:line`), the smallest experiment when only a run can settle it. Then ask, by the Principles. If answers keep reopening settled points after three questions, say the design is not converging and name what is missing (who it serves, what success looks like, which constraint binds).

## Step 4. One blind spot pass

When the discussion has converged (the owner says so, or you can predict their answers to your next three questions), check code and documentation once for what the owner has probably not considered and could change the design: at most five findings, each with a concrete example, recalled or checked. None is a valid result: say so and go on. Sort each:
- Overturns the direction: discuss now, one at a time.
- Changes behaviour: goes under `For the spec`, an example to decide in `specify`.
- Implementation only: decide it and mark it `decided on the owner's behalf`.
- Not now: one line with the reason, under `Not now`.

A later finding that changes part of the design repeats the pass for that part only.

## Step 5. Decide through one key example

Choose a concrete case whose outcome shows what the owner values, usually the Step 2 example under the proposed approach: input, expected result, and where it is observed. The decision stands when the owner showed a preference between different consequences, corrected the example, explained a priority, or explicitly delegated. A bare yes is weak evidence: show the consequence more concretely once, never quiz. Every fact whose reversal would change the decision is checked by now. Record the choice, the consequence accepted, the reason, who decided and the date.

Lasting decisions: only one that is hard to reverse, surprising without context, and a real trade-off (all three), each stated in its line. Archiving appends them to `current/decisions.md`, so a weak entry is permanent noise; most designs have none.

## Glossary

Use existing terms in their recorded meaning; when the owner departs from one, point at the entry and ask which meaning holds. For a vague or overloaded word ("account", "request"), propose one precise term with the rejected synonyms under `_Avoid_`. Domain concepts only. Pin a term in the contract's shape the moment it is settled (ten turns unpinned and it has drifted); it reaches `specs/glossary.md` with the record.

## Record

1. If the change is not open, follow `<skill-base>/../adopt/references/start-change.md`. If bringing the default branch up to date changed code the decision rests on, recheck only that.
2. Write `design.md` per its contract and the held glossary terms; show the owner the Decision, the Lasting decisions and the terms added.
3. Commit them on the change branch, the subject naming the subject matter in plain words (`docs(specs): add design for dropping unsupported parameters`; the commit rule of the contracts README), since later skills require a clean tree; in local mode nothing is committed. Never push.

Resuming from a file: `Choice: undecided` is a draft; continue at the first step it does not settle. An earlier-shape record (Opening, Common approaches, Verified facts, Gap analysis, Options and trade-offs) stays valid and gains only what is missing; its Decision counts only with real content, not empty or the placeholder.

A reopened Decision whose change has `spec.md` goes to `specify` to revise the affected examples; the phase hash changes, so `build` must not continue (and refuses) until `sequence` re-approves.

## Hand off

End by naming the next skill: `design` again while the Choice is undecided, otherwise `specify`, whose first example is the key example. Do not start it, and do not write code: the next step is the owner's call.
