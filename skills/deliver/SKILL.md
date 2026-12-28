---
name: deliver
description: Carries an approved change from its spec to a draft pull request without the owner present, by following sequence, build, verify, inspect, land and preflight in order and calling the owner back only for a decision that is theirs. Use when the owner approves a spec and says to run it, or asks to carry an approved change through to the end.
disable-model-invocation: true
---

# /deliver: run an approved change to the end

This is a playbook: each skill it follows stays usable alone and knows nothing about this file. The owner approved what should happen and how far the run may go; from here they are free to leave, for example to start `design` on the next change in another worktree.

## Before starting

- `specs/<change>/spec.md` says `Status: approved` with a `run:` value. If not, point to `specify` and stop.
- `specs/project.md` gives a check that means something for this change (a project with no CI still has tests or a build) and a way to reach the real interface. If either is missing or does not work, say which and stop: an unattended run with no way to observe success proves nothing.

## The run

The lead (the session running this playbook) reads each skill's own text when its turn comes, not before, and again each time the run returns to it, at `<skill-base>/../<name>/SKILL.md`, and follows it as written:

1. `sequence`
2. `build`
3. `verify`
4. `inspect`
5. `land`
6. `preflight`

Where a skill ends by naming the next step, continue with it instead of stopping. Verification and review are dispatched into fresh contexts as those skills say, never done by the lead from memory. Neither changes the tree, so `verify` and `inspect` may be dispatched together on the same commit, and after repairs the rerun of `verify` may run beside the repair review; the lead acts only when both have reported, on one list with duplicates merged, as each skill says.

An argument naming a stage (`local`, `integration` or `production`) is passed on to `inspect`; without one `inspect` reads it from `specs/project.md`.

Defects found by `verify` or `inspect` go back to `build` as tasks, then the affected rows are verified again. Each skill's own limit on repairs applies, then call the owner.

## Calling the owner

Only for the three cases `build` lists: the agreement has to change or an uncovered consequential decision has come up, the next step needs authority that was not granted, or a necessary check cannot establish the result or the last allowed attempt on a task failed. Stop what is affected, finish what is independent and safe, and return one question with the evidence and a recommendation.

Do not ask for confirmation between steps, and do not report progress in a way that needs an answer.

## Interruption

There is no state beyond `tasks.md` and git. A new session starts this playbook again. Restarting keeps repair tasks and the attempt history in `tasks.md`; it never rewrites the task list. Finished steps show in the task list and the branch, `build` resumes by its own rule, and verification and review are rerun because their results were not stored.

## The end

The run ends at the point the owner authorised, with one message. After `land` has published, `preflight` writes its page from what the run already holds; then send one short message: the pull request, the path of the page, each point where the run departed from a rule of these skills and why, and what needs the owner (the items under "Before you merge"). The rest of what `land` and `inspect` would report goes into the page, not the message. The run stops at the draft; merging happens only as section 6 of `land` allows, on the owner's explicit word in this session.
