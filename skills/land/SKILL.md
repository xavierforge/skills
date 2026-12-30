---
name: land
description: Brings a verified and reviewed change up to date with the default branch, checks exactly what would ship, writes the pull request in the project's own form, and publishes only as far as the owner authorised at approval; merges only on the owner's explicit word in the session; run after inspect.
disable-model-invocation: true
---

# /land: get the change ready to ship in the project's own way

One job: turn a verified and reviewed change into something the owner can inspect and merge. The owner need not be present until the result.

Read `specs/<change>/spec.md`, `specs/<change>/tasks.md` and `specs/project.md`. The spec must say `Status: approved` and its `Branch:` line must name the current branch; otherwise stop. Every task must be `done` and no confirmed review finding may be open; otherwise stop and say what is open. When run on its own, `verify` must have passed every row and `inspect` must have ended with no confirmed `Required`, both on the current head, or one with an identical tree, in this session; if that cannot be told, run them first, and a new session reruns them. The working tree must be clean: never stash or discard for the owner.

## 1. Bring it up to date

Fetch and integrate the default branch the way the project does it (from `specs/project.md` and recent history). History that is already pushed is never rewritten. Commits of this branch that are not yet pushed may be reworded or split to meet the written rules of the project or the owner, and nothing else: order and authorship stay, and the tree at the head is compared before and after and must be identical.

If the update touched code, dependencies or configuration this change depends on, or conflicted with it, the earlier results no longer stand: go back to `verify` for the rows it could affect.

## 2. Lasting decisions and documents

Write each decision marked `(record)` in the spec to the project's decision record location, in its existing format and numbering, and commit it. If `specs/project.md` says `none`, create no folder: put the decision and its reason in the pull request description and say so in the final report.

Commit any glossary change made during this change that is not yet committed, and research notes too when `specs/project.md` keeps them at a tracked path.

Check that each document listed in `specs/project.md` that describes a behaviour this change altered was updated; if one was not, update it and commit. These commits are prose only; if one has to touch code or tests, it goes back through `build` and `inspect`. Before publishing, the Standards axis of `inspect` reviews every commit on the branch that no review has covered, the edits made in this step included. A commit that changes only documents gets that review once: what it finds is fixed, and the fix is not sent for review again.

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

Commit messages and file contents carry no task numbers and no vocabulary of this flow.

## 6. Publish only as authorised

Read `Status:` in the spec for the `run:` value.

- `run: local`: stop with the branch ready and show the pull request title and text.
- `run: draft pull request`: before pushing, look for a pull request already open from this branch. If there is one, continue only if it is a draft to the intended base in the intended repository; anything else, stop and report without pushing. Then push the branch and open the draft, or update that one.

With no `run:` value treat it as local. Never force push.

Merging: only when the owner says in this session, in so many words, to merge this pull request. An approved spec, a `run:` value, approval of the draft or praise of the result is not that word; without it the run stops at the draft and never marks it ready. On that word, confirm the head is the commit that was verified and reviewed and that the forge's required checks passed on it (if not, say so and do not merge), mark the draft ready, merge the way the project merges (from `specs/project.md` and recent history), then continue with section 8.

## 7. Final report

For the owner's own inspection before merging:

- the draft pull request link, or the local branch name
- the core behaviours as the table from `verify`, expected against observed, the boundaries not tested, and its `Try it` commands
- what the review found and at which stage, what was done about it, and each item it wrote to `specs/backlog.md`
- unresolved risks, and anything that needs the owner's judgement, including any point where the run departed from a rule of these skills, and why
- housekeeping done without asking, one line each (for example lines in `specs/backlog.md` this change made stale, brought up to date)

## 8. After the merge

Once it is merged, by the owner (on their word that it is) or by this session as section 6 allows, follow `<skill-base>/references/after-merge.md`: it archives the spec and removes the branch and worktree. Do none of that from memory.
