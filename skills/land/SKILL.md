---
name: land
description: Brings a verified and reviewed change up to date with the default branch, checks exactly what would ship, writes the pull request in the project's own form, and publishes only as far as the owner authorised at approval; never merges; run after inspect.
disable-model-invocation: true
---

# /land: get the change ready to ship in the project's own way

One job: turn a verified and reviewed change into something the owner can inspect and merge. The owner need not be present until the result.

Read `specs/<change>/spec.md`, `specs/<change>/tasks.md` and `specs/project.md`. The spec must say `Status: approved` and its `Branch:` line must name the current branch; otherwise stop. Every task must be `done` and no confirmed review finding may be open; otherwise stop and say what is open. When run on its own, `verify` must have passed every row and `inspect` must have ended with no confirmed `Required`, both on the current head in this session; if that cannot be told, run them first, and a new session reruns them. The working tree must be clean: never stash or discard for the owner.

## 1. Bring it up to date

Fetch and integrate the default branch the way the project does it (from `specs/project.md` and recent history). History that is already pushed is never rewritten. Commits of this branch that are not yet pushed may have their messages reworded to meet the project's written rules, and nothing else: no change to content, order or authorship, and the tree at the head is compared before and after and must be identical.

If the update touched code, dependencies or configuration this change depends on, or conflicted with it, the earlier results no longer stand: go back to `verify` for the rows it could affect.

## 2. Lasting decisions and documents

Write each decision marked `(record)` in the spec to the project's decision record location, in its existing format and numbering, and commit it. If `specs/project.md` says `none`, create no folder: put the decision and its reason in the pull request description and say so in the final report.

Commit any glossary change made during this change that is not yet committed, and research notes too when `specs/project.md` keeps them at a tracked path.

Check that each document listed in `specs/project.md` that describes a behaviour this change altered was updated; if one was not, update it and commit. These commits are prose only; if one has to touch code or tests, it goes back through `build` and `inspect`. Have `inspect` review any edits made in this step before publishing.

## 3. The gate

Run the project's gate on the final candidate.

## 4. Write the pull request

One rule: follow the repository's contribution instructions and pull request template. When the project has any, read two comparable merged pull requests for tone and level of detail.

Explain the purpose, the observable changes and the verification actually performed, reworded from the spec's `Purpose` and `What happens` as plain description. Leave out this flow's vocabulary, and any section that would be empty unless the template requires it. Title in the project's convention.

## 5. Check what would ship

Examine every commit that would be pushed (each commit's diff and message), not only the final diff, and the pull request title and text. They must contain:

- no file from `specs/`, and nothing else from the flow except the glossary and research notes kept at a tracked path
- no run output or experiment files
- no debug leftovers
- no commit message that breaks a written rule of the project (form, line wrapping, language)
- no credential: scan for common key, token and password patterns as a fixed floor, plus anything the project's own rules name; a match is shown redacted and stops the run, even if a later commit removed it

Commit subjects and file contents carry no task numbers and no vocabulary of this flow; they read like the project's own history.

## 6. Publish only as authorised

Read `Status:` in the spec for the `run:` value.

- `run: local`: stop with the branch ready and show the pull request title and text.
- `run: draft pull request`: before pushing, look for a pull request already open from this branch. If there is one, continue only if it is a draft to the intended base in the intended repository; anything else, stop and report without pushing. Then push the branch and open the draft, or update that one.

With no `run:` value treat it as local. Never merge, never force push, never mark the draft ready.

## 7. Final report

Short, for the owner's own inspection before merging:

- the draft pull request link, or the local branch name
- the core behaviours as the table from `verify`, expected against observed
- what the review found and what was done about it
- unresolved risks, and anything that needs the owner's judgement
- housekeeping done without asking, one line each (for example lines in `specs/backlog.md` this change made stale, brought up to date)

## 8. After the owner has merged

On the owner's word, and after confirming from the forge that the pull request merged at this branch's last commit (a squash merge will not contain the commit itself), move `specs/<change>/` to `specs/archive/<merge date>-<change>/` in the main checkout, then delete the local branch, and its worktree if one was used. Before removing a worktree, list its untracked and ignored files other than `specs/<change>/` and an unchanged copy of `specs/project.md`; if there are any, say so and leave the worktree. If the merge is not of this branch's last commit, say so and delete nothing. `specs/research/` and `specs/backlog.md` stay as they are. An archived spec is never edited again: it says why the change was made as it was, not what the code does today.
