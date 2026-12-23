---
name: sequence
description: Cuts an approved spec into ordered tasks that can each be checked alone, with a completion condition and a focused check, written to the change's local task list; needs no owner approval because it decides nothing the spec did not; run after specify, before build.
disable-model-invocation: true
---

# /sequence: cut the spec into tasks

One job: turn `specs/<change>/spec.md` into `specs/<change>/tasks.md`. The spec must say `Status: approved`; otherwise stop and point to `specify`.

Read `specs/project.md` for the check commands and the documents that describe behaviour. Find where the change lands in the code before writing, never guessing a file name: a few reads yourself, or `Explore` (the read-only lookup role) when the search is wide.

## The file

````markdown
# Tasks: <change>
## T1 <the outcome, one line>
- Covers: <row numbers of What happens, or the What stays true item>
- Done when: <observable completion condition>
- Check: <the focused command that shows it>
- Area: <module or files likely touched>
- After: <T-number it depends on, or none>
- Tier: default | second
- State: pending
- Notes:
````

- Vertical slices: each task delivers something observable end to end, not a layer. Order them so the hardest uncertainty comes first and each one leaves the project's checks passing.
- Every row of What happens is covered by some task, with a test that fails without the implementation. Refer to rows by number; do not restate behaviours.
- Every What stays true item is covered by an existing test named in `Check`, or by a task that adds one.
- `Done when` is something a reader can observe (a named test passes, a request returns a stated result), never "implemented".
- `Tier: second` only for a migration or a genuinely concurrent state transition; everything else is `default`.
- If `specs/project.md` lists a document that describes a behaviour this change alters, the task that alters it also updates that document. Never add a task that creates a new document, unless the spec asks for it or the project's rules require it (a changelog entry, for example).
- `State` and `Notes` belong to `build`; a task cut from the spec starts with `Notes` empty.
- Edge cases and error paths under Detail belong to the task that owns the behaviour and are named in its `Done when`.
- Split where the parts can fail or ship separately; a task may still become several commits.
- Small is fine: a change may be one task.
- When `tasks.md` already exists, keep the numbers and the `State` and `Notes` of tasks that do not change, and never drop a task that has progress without saying so.

## When to stop

Stop only when cutting tasks reveals a decision the spec does not settle and only the owner can make, which is a product or behaviour choice and not an implementation choice. Name the row and the question with a recommendation, and point back to `specify`.

Anything a careful reading of the code can settle is decided here.

## Hand off

The next step is `build`.
