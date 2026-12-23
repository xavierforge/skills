# Axis: Smells

Read the diff for design smells. A documented project rule always wins over this baseline. Name the hunk the smell is in and the smallest reshaping.

- `Required`: never on this axis.
- `Recommended`: a smell this diff introduced or made worse, where the reshaping is small and clearly right.
- `Note`: a smell that was already there, or one whose reshaping reaches beyond this change.

Do not trace invariants or build counterexamples on this axis.

The baseline:

- Mysterious name: a name that hides its purpose. Rename it.
- Duplicated code: the same logic in two places. Extract it once.
- Feature envy: a function that mostly uses another object's data. Move it there.
- Data clumps: the same values always travel together. Make them one type.
- Primitive obsession: raw strings or numbers standing for a concept. Give the concept a type.
- Repeated switches: the same branching on a kind in several places. Replace it with polymorphism or one lookup.
- Shotgun surgery: one change forces small edits in many files. Gather the logic in one place.
- Divergent change: one module changes for unrelated reasons. Split it by reason.
- Speculative generality: hooks or options nothing uses. Remove them.
- Message chains: a caller walks `a.b().c().d()`. Hide the path behind one method.
- Middle man: a class that only forwards calls. Remove it and call the target.
- Refused bequest: a subclass ignores what it inherits. Use composition instead.
