---
name: quiz
description: Checks that the owner and a spec mean the same thing by asking the owner to predict the outcome of two or three concrete cases, one at a time, and surfacing each case where the prediction differs from what the spec says. Use when the owner wants to confirm they understand a spec before approving it, or returns to one after a break.
disable-model-invocation: true
---

# /quiz: find where the owner and the spec disagree

A spec the owner approved without picturing its consequences is not an agreement. This asks the owner to predict what will happen in a few concrete cases and compares each prediction with the spec. The owner is not being tested: a difference means the spec and the owner disagree, and finding it now is cheap. Nothing is written to disk and the spec is not edited here.

## Choose the cases

Read the whole of `specs/<change>/spec.md`: cases come from above `## Detail`, and Detail may hold the answer for a different input. Choose two or three cases, each one where a plausible misreading of the spec gives a different answer. Places to look, not one from each:

- a row of `What happens` with an input near its boundary;
- the most consequential counterexample under `## Independent challenge`, or failing that the consequence of a decision under `Proposed by the agent`;
- one neighbouring behaviour from `What stays true` that a reader could expect to change.

A case whose answer anyone would guess is not worth asking. If the spec offers fewer than two cases worth asking, say so and stop.

## Ask

One case at a time, never the next before the answer. Give the situation in everyday words with concrete values (who sends what, in which state) and ask what the owner expects to happen. Do not offer choices, do not hint, and do not point at the row it comes from. A fact about the outside world the owner cannot be expected to know (a measured number, how another system behaves) is part of the situation; what this system decides is never given. A term that is not in the glossary gets a clause of explanation; an identifier from the code never stands in for a description.

After each answer:

- Same as the spec: say so in one line and go on.
- Different: say what the spec says and what the owner expected, both as something a user would observe, and ask which one they want. Never say the answer was wrong. If the owner now sees why the spec is right, go on. If the owner wants their own version, note it as a change the spec needs.
- "I don't know": show the spec's answer with the reason in one clause, and ask whether that is what they want.

## End

In a few lines: how many cases matched, which differed and what the owner chose for each, and the changes the spec needs, if any. A needed change goes back to `specify`; do not edit the spec and do not set its status. With no changes needed, say the owner can approve in the session that asked.
