---
name: tour
description: Writes a short picture-first tour of one reviewed phase of a change, tracing one example through the real code at the reviewed head, so the owner can understand and stand behind the pull request without reading the diff line by line; the spec viewer renders it. Run manually on demand after inspect, before or after land; nothing gates on it.
disable-model-invocation: true
---

# /tour: see how a reviewed phase works

An optional side step after `inspect` (`adopt`, `design`, `specify`, `sequence`, `build`, `verify`, `inspect`, `land`, `weed`). The owner should be able to defend the phase's pull request from pictures and a few pointers, not from more text. A tour that guesses a path teaches the wrong code, so every step is one the agent actually opened.

The format is not restated here. Read `<skill-base>/../adopt/references/contracts/README.md`, then `tour-phase.md` (the file this skill writes), the Diagrams rules in `spec.md`, `review-phase.md` and `record.md`. When this skill and a contract disagree, the contract wins.

## Step 1. Preconditions

1. Find the change from the branch `<type>/<name>` (`specs/changes/<name>/`), or from the argument, which may name an archived change under `specs/archive/<date>-<name>/`. No `specs/`: stop and point to `adopt`.
2. Usage: `tour [<N>] [current]`. Pick the phase: the argument, else the newest phase with a `review/phase-<N>.md`. No review file, or `Outcome: open`: stop and point to `inspect`.
3. `Head` is the review's `Reviewed head`. If `git diff --quiet <Reviewed head> HEAD -- . ':(exclude)specs'` fails, tour `Head` by default, reading and running it in a throwaway `git worktree` when HEAD differs, and add one line to the output saying the code has moved since review; with the argument `current`, tour the current head instead, and `Head:` is then that commit. A `Head` missing from the repo (a squash merge dropped it): ask the user to confirm a replacement head (usually the squash commit on the default branch); `Head:` is then that commit and `Replaces:` records the original, as the contract shows.
4. For an active change, an unmerged landing of phase N (`land`'s Invocation defines it) means the phase is prepared and its pull request not merged: stop, since a commit after it makes `land` undo the landing. Run `tour` before `land`, or after the merge.

## Step 2. Gather facts cheaply

1. The phase's tasks in `tasks.md` and the examples they cover in `spec.md` (`E`, `V`, `INV` ids), the glossary terms they use.
2. The diff from the review's `Fixed point` to `Head`, excluding `specs/`: `git diff --stat` first, hunks only for the files the example will cross.
3. The `record.md` entries whose `Task:` belongs to the phase.
4. Lookups (where a symbol is defined, who calls it) go to `Explore` (the read-only lookup role), asked for `path:line` answers only. The writing stays in this session.

## Step 3. Trace one example for real

Pick one example that exercises the changed path, preferring the one with the most changed parts on its way. When `specs/verification.md` names a trace or log switch, run the example or its test with it on and follow what it prints; otherwise trace by reading. Walk the path one step per action: open the file at `Head`, note the `path:line`, move to the next call. A step that cannot be confirmed this way is written with `(not confirmed)` at its end, never guessed.

## Step 4. Draw

- Labels in the owner's words and glossary terms; no code identifiers inside boxes or on arrows.
- At most 8 boxes; changed parts highlighted as the contract says (`:::hot`, `==>`, `rect rgb(...)` ... `end`).
- Before and after side by side only when the shape of the path changed.
- Three or more new parts: a series, each picture adding one part to the previous one.
- Prose only labels a picture; it names an example id instead of restating the spec. A table is not a picture. Never invent a number (timing, count, size) the code or a run did not show.

## Step 5. The other sections

- **What decides**: the one `path:line` that owns the phase's important decision; a small diagram only when it branches.
- **What guards it**: the invariant, where it is enforced, and the test that fails without the guard. Name a test only after reading it.
- **Surprises**: at most three, each pointing at its `R<n>` entry in `record.md`; with none, `none`.
- **Start here tomorrow**: two or three pointers for changing this area.
- **Check yourself**: exactly three questions that test prediction and location, of the kinds "what happens when <failure path>", "where would you change <behaviour>", "which test fails if <guard> is removed". Each answer in the contract's `- Answer:` form, carrying a `path:line` or an example id.

## Step 6. Self-check, then commit

Write `tour/phase-<N>.md` in the change folder (for an archived change, in its `specs/archive/<date>-<name>/` folder), then check it:

1. Every `path:line` resolves at `Head`: `git show <Head>:<path>` has that line, and the line is the one the step describes.
2. Run the viewer generator, `uv run <skill-base>/../spec-viewer/scripts/generate.py <project root>`, and search the page it writes for `Diagram not drawn` and `Larger than the diagram rule`; fix and rerun until neither appears and the tour shows no contract note (missing section, order, head mismatch; a confirmed replacement head keeps its mismatch warning). An archived change's tours are checked the same way: the page shows them in that change's Archive section, collapsed.
3. The file stays within the contract's length limit.

For an active change in tracked mode, commit the tour file alone, its subject saying what the tour shows in plain words (`docs(specs): add tour of parameter dropping`). It touches only `specs/`, so the review still covers the code. For an archived change leave it uncommitted for the user. Never push.

## Hand off

One line: the page path to open (`specs/review.html`, the Archive tab for an archived change), then the single next step: `land <N>` when the phase's `### Phase <N>` heading in `spec.md` is not marked landed, otherwise nothing.
