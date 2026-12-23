---
name: preflight
description: Writes a one page reading guide for a finished change so the owner can decide on the merge in about ten minutes, showing the size of the diff, how the code worked before, which steps of that path changed, the few places that deserve reading with their hunks, what differs from the spec, what protects the behaviour, and the checks only the owner can make before merging. Use when a branch or draft pull request is ready and the owner wants to understand it before merging.
disable-model-invocation: true
---

# /preflight: the owner's last look before the merge

The owner decides whether to merge. They know what the change is for; they may not have a picture of how this part of the code works, and may not read its language fluently. This writes one page for that reader, ending in the short list of things only they can check. It reads the project and writes that page only: no edit to code, no commit, no comment on the pull request.

## Collect

Work from the head of the change and its base, so line numbers match what will be merged. Take what this session already holds (the spec, the task list, verification and review results) before looking anything up again. Read what is missing directly when the file is known; send one `Explore` (the read-only lookup role) for the path on the base only when it is not known where that path runs. Open every line before citing it; what could not be opened or run is marked `(not confirmed)`, never guessed.

## The page

Write `specs/<change>/preflight.html`, one self-contained file written by hand, in the language the owner writes in, with technical terms kept as they are. Explain a language construct in one clause the first time it matters; an identifier never stands in for an explanation. In this order:

1. **Size.** Files, lines added and removed for the whole diff, then the same split in two: worth reading, and safe to skip.
2. **One path, before and after.** Follow one real request through the code on the base, five to eight steps, each with `file:line` and what is decided there. Draw that path once as a diagram and mark on it the steps this change alters, adds or removes. Under the diagram, say for each marked step what it did before and what it does now, in one or two sentences, with a link to its place in part 3. No second diagram.
3. **Where to look.** At most seven places where this change makes a decision, in the order worth reading. For each: the hunk itself, copied from the diff and compared with it afterwards, never retyped from memory; what is decided there; why it matters; what the reader can check with their own eyes. Then the skipped groups as a collapsed list, each with its line count and one clause on why it is safe to skip.
4. **Differences from the spec.** What was built that the spec does not list, what was built differently, and any edit to the spec during the run. "None" only after comparing.
5. **What protects it.** The tests that would fail if this behaviour broke, after reading them, and any gap where nothing would fail. When this session ran them: the table from `verify` (expected against observed) with its `Try it` commands, and what the review found, at which stage, what was done about it, and what went to `specs/backlog.md`.
6. **Not confirmed.** Everything above that could not be opened or run.
7. **Before you merge.** The checks and decisions that are the owner's, each specific to this change: a check no agent could run (it needs a credential, paid access, an account or a device), with the exact command; each difference from the spec, to accept or not; each gap where nothing would fail, to accept or not; each unconfirmed item that bears on the decision. Nothing an agent already established (tests pass, checks are clean) is listed, and nothing generic. "None" is a valid list.

Long lines wrap or scroll, never cut off. A diagram may load a renderer from a public CDN; then the same path is also given as a plain list, so the page still reads without network.

## End

Give the path of the page and how to open it, and in one line each: the size, the number of places to look, and the number of items under "Before you merge". Do not recommend merging or not merging: the page is for the owner's judgement.
