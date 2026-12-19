---
name: land
description: Brings a verified and reviewed change up to date with the default branch, checks exactly what would ship, writes the pull request in the project's own form, and publishes only as far as the owner authorised at approval; never merges; run after inspect.
disable-model-invocation: true
---

# /land: get the change ready to ship in the project's own way

One job: turn a verified and reviewed change into something the owner can inspect and merge. The owner need not be present until the result.

Read `specs/<change>/spec.md`, `specs/<change>/tasks.md` and `specs/project.md`. Every task must be `done` and no confirmed review finding may be open; otherwise stop and say what is open. The working tree must be clean: never stash or discard for the owner.

## 1. Bring it up to date

Fetch and integrate the default branch the way the project does it (from `specs/project.md` and recent history). History that is already pushed is never rewritten.

If the update touched code this change depends on, or conflicted with it, the earlier results no longer stand: run the project's gate and go back to `verify` for the rows it could affect. If it touched nothing related, the gate alone is enough.

## 2. Check what would ship

Read the full diff from the default branch. It must contain:

- no file from `specs/`
- no run output or experiment files
- no debug leftovers
- no credential: scan the diff for common key, token and password patterns as a fixed floor, plus anything the project's own rules name; a match is shown redacted and stops the run

Commit subjects and file contents carry no task numbers and no vocabulary of this flow; they read like the project's own history.

If a document listed in `specs/project.md` describes a behaviour this change altered, update it in this branch.

## 3. Lasting decisions

Write each decision marked `(record)` in the spec to the project's decision record location, in its existing format and numbering.

If `specs/project.md` says `none`, do not create a folder unasked: put the decision and its reason in the pull request description and tell the owner in the final report.

## 4. Write the pull request

One rule: follow the repository's contribution instructions and pull request template. Read two recently merged pull requests of similar scope for tone and level of detail.

Explain the purpose, the observable changes and the verification actually performed, in that style. The content comes from the spec's `Purpose` and `What happens`, reworded as plain description. Leave out this flow's vocabulary, and any section that would be empty unless the template requires it. Title in the project's convention.

## 5. Publish only as authorised

Read `Status:` in the spec for the `run:` value.

- `run: local`: stop with the branch ready and show the pull request title and text.
- `run: draft pull request`: push the branch and open a draft pull request. If one is already open for this branch, update it instead of opening a second.

Agreement about behaviour was never permission to publish, so with no `run:` value treat it as local. Never merge, never force push, never mark the draft ready.

## 6. Final report

Short, and the owner's own inspection of the result before merging:

- the draft pull request link, or the local branch name
- the core behaviours as the table from `verify`, expected against observed
- what the review found and what was done about it
- unresolved risks, and anything that needs the owner's judgement

## 7. After the owner has merged

On the owner's word, and after confirming from the forge or the default branch that the merge contains the branch's last commit, delete `specs/<change>/`, the local branch, and its worktree if one was used. If the branch has commits the merge does not contain, say so and delete nothing. The spec is not kept or maintained.
