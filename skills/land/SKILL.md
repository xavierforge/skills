---
name: land
description: Lands one reviewed phase of a change, moving its spec blocks into the living spec with the merge script, archiving the change after its last phase, and opening the phase's pull request without merging it; after the merge it updates the default branch and readies the change branch for the next phase. Run manually once per phase after inspect, and again once the pull request is merged.
disable-model-invocation: true
---

# /land: land a phase and open its pull request

One stage of the flow, plus the phase's pull request (`adopt`, `design`, `specify`, `sequence`, `build`, `verify`, `inspect`, `land`, `weed`). The owner reviews and merges one pull request per phase, and the spec lands with it: `specs/current/` describes what the default branch does, so it changes in the same pull request as the code, never ahead of it and never by hand.

Formats are not restated here. Read `<skill-base>/../adopt/references/contracts/README.md`, then `spec.md` (the landing rules), `specs-readme.md` (the Coverage states), `tasks.md`, `record.md`, `design.md` (Lasting decisions) and `<skill-base>/../adopt/references/contracts/review-phase.md`. When this skill and a contract disagree, the contract wins.

## Invocation

- **Unmerged landing** (`build`, `inspect` and `tour` use this definition): a phase whose `### Phase <M>` heading in `spec.md` is marked `(landed <date>)` while its line under `## Pull requests` in `record.md` is missing or has no `merged`.
- `land [<N>]`: phase N's pull request (one per phase), which lands its spec blocks and archives the change when N is the last phase. Without N: the phase of a pull request line without `merged`, else of an unmerged landing, otherwise the lowest phase whose heading is not yet marked landed.
- **A phase's pull request** is the number on its `## Pull requests` line, never found by branch or title alone: `gh pr view <number> --json state,url,headRefName,headRefOid,mergeCommit`, whose `headRefName` must be this branch. It is current when `headRefOid` is the local tip and the tip differs from the line's `prepared at` only in `record.md`. Exactly one case applies. No line: continue; Step 6 creates one. `OPEN` and current: tell the user "Pull request <url> is open; phase <N+1> cannot start until it is merged. Merge it, then run `land` again." and stop. `OPEN` otherwise (an obsolete preparation, for example after a revert): continue; Step 6 reuses it. `MERGED` and current: Step 7. `MERGED` with another head: stop and show both shas. `CLOSED`: report it and stop.
- **Resume.** An unmerged landing with no pull request line whose land commit (the newest commit that touched `spec.md`) is HEAD: a declined push or a failed create; skip to Step 5, reading from `specs/archive/<date>-<name>/` when that commit archived the change.
- **Later commits** after an unmerged landing's land commit, other than its pull request line: the prepared tip is gone. Undo the landing (unpushed: `git rebase --onto <land commit>^ <land commit>`; pushed: `git revert --no-edit <land commit>`, which removes the landed mark), stop, and point to `verify <N>`.

## Principles

- **Files, not memory.** Every precondition is read from the repo. A session's recollection that "verify passed" or "review was clean" counts for nothing; the record on disk is what reviewers and later sessions see.
- **Scripts move the spec.** `merge.py` copies block text verbatim and refuses on any conflict. Editing `current/` by hand to get past a refusal would land text nobody reviewed and hide a clash with another change.
- **Never merge, never force over others.** The owner merges. History is rewritten only on a branch nobody else has pulled.

## Step 1. Preconditions

Check all of them before changing anything, and report every failure at once, each naming the skill that fixes it.

1. **Branch and tree.** The current branch is `<type>/<name>` and matches `Branch:` in `specs/changes/<name>/tasks.md`; otherwise point to `specify`. `git status --porcelain` prints nothing; otherwise ask the user to commit or stash (never stash for them).
2. **Tasks.** `python3 <skill-base>/../adopt/scripts/progress.py --root <project root> --check` exits 0 (otherwise `sequence` for an invalid record, or rerun `progress.py` for a stale block), and every task of phase N is `verified` in `tasks.md`; otherwise point to `verify`, or to `build` for tasks not yet implemented.
3. **Verification.** The gate of `verification-phase.md` exits 0: `python3 <skill-base>/../adopt/scripts/progress.py --root <project root> --gate <name> --phase <N>`, never a reading of a summary line. Otherwise show its lines and point to `verify <N>` (or the user's replay first, when only that line fails).
4. **Review.** `specs/changes/<name>/review/phase-<N>.md` exists, its `Outcome:` is `clean` or `fixed`, and its `Reviewed head:` is the current code: `git diff --quiet <Reviewed head> HEAD -- . ':(exclude)specs'` exits 0, so only spec or review-record changes came after it. A tree comparison survives a history tidy; a sha comparison would not. Missing, `open`, or stale: point to `inspect`.
5. **Decisions.** No `record.md` entry `### R<n> | decision | pending` blocks phase N, in either form: `Acted: no, blocked <T ids>` naming a task of phase N, or `Acted: no, blocked landing of phase <N>`. Otherwise the user answers it and `build` writes it back, or `inspect <N>` for a decision review asked.
6. **Last phase.** Phase N is the last when every other `### Phase` heading is already landed and every task in `tasks.md` is `verified`.
7. **Tour, optional.** When `tour/phase-<N>.md` does not exist, say in one line that `tour <N>` must run before this landing or after the merge (a commit after the land commit undoes it), and ask once whether to stop for it; nothing gates on it.
8. **Acted decisions.** List every `### R<n> | decision | pending` whose `Acted:` starts with `yes` in one compact list (R id, what was found, what was done, one line each) and ask once whether the user objects to any. An objected one: rewrite its `Acted:` line to `no, blocked landing of phase <N>`, run `progress.py --root <project root>`, commit `record.md`, `handoff.md` and `specs/README.md` with a plain subject (`docs(specs): record an objection to an accepted choice`; local mode: no commit), and stop; it is now a normal decision that blocks landing, which the user answers and `build` writes back. With no objection, Step 3.0 closes them all.

## Step 2. Bring the branch up to date

Before anything is landed, so `merge.py` compares against the default branch's current `current/` and a phase is never marked landed while it still needs review.

1. Derive the canonical remote (`upstream` when it exists, the project is then a fork and nothing is pushed there; otherwise `origin`) and the default branch from `git symbolic-ref refs/remotes/<remote>/HEAD`, never assuming `main`. Fetch, and fast-forward the local default branch only (`git fetch <remote> <default>:<default>`, or `git merge --ff-only` where it is checked out). A refusal means it diverged: stop and report, force nothing.
2. Find whether the branch was pushed: `git rev-parse --verify --quiet @{upstream}`, and whether its remote copy holds commits that are not local.
3. **Unpushed branch.** Tidy history first: each commit that only corrects an earlier commit of this branch (a typo, a missed file, a review fix) is folded into it with `git commit --fixup <sha>` and `GIT_SEQUENCE_EDITOR=: git rebase -i --autosquash <default>`; a commit with its own reviewable purpose stays and only gets its subject fixed. Then `git rebase <default>`, and `progress.py --root <project root> --rerecord <name> --from <tip before the tidy>` so `tasks.md` names the rewritten commits.
4. **Pushed branch.** Merge the default branch in (`git merge <default>`); never rewrite or force-push commits another person may have pulled.
5. Evaluate the verification and review checks of Step 1 again on the updated HEAD. When a sync brought code in, they no longer cover it: stop, nothing is landed yet. Point to `verify <N>` when the verification freshness check fails (its hand-off then sends to `inspect <N>` for the new code), otherwise to `inspect <N>`.

## Step 3. Land the spec

In local mode only step 0 runs here, without its commit; steps 1 to 4 run in Step 7 once the pull request merged, and Step 4 never runs: the pull request carries code only.

0. Close the decisions listed in Step 1.8: write each recommendation into `spec.md` (a section, or a Detail block of phase N or later), fill `Answer: accepted without objection (<YYYY-MM-DD>)` and `Written to`, set the heading to `decided`, run `progress.py --root <project root>`, and commit `spec.md`, `record.md`, `handoff.md` and `specs/README.md` alone, the subject naming what was settled in plain words. When any went outside Detail or into a `### Phase <N>` block, the verified spec changed: stop and point to `verify <N>`.
1. Run the Step 1.3 gate again, now, immediately before the merge script; it fails: stop, nothing is landed. Then run `python3 <skill-base>/../adopt/scripts/merge.py <name> --phase <N> --root <project root>`. On a non-zero exit, stop and show its `merge:` lines unchanged. A refusal such as "block differs from its text at Baseline" means another change touched that block: the user resolves it, usually through `specify` and `sequence` with a new Replace block. Never edit `current/` to get past it.
2. Update the Coverage table in `specs/README.md` for each `current/` file the phase touched, except `decisions.md`: a new file gets a row; a `none (read the code)` row for that domain becomes the file's row; the state is `landed` when every block in the file ends with `Since:`, otherwise `imported, not verified`; set `Confirmed` to `git merge-base HEAD <default>` and keep or fill `Code`.
3. Last phase only: run `merge.py <name> --archive --root <project root>`. It moves the change folder to `specs/archive/<date>-<name>/` and appends the design's Lasting decisions to `current/decisions.md`. Read `Worktree:` from `tasks.md` before this, since Step 7 needs it.
4. Run `progress.py --root <project root>`, which also regenerates `handoff.md`, then `--check`.

## Step 4. Commit

Stage exactly the files Steps 2.3 to 3.4 wrote (`spec.md`, the touched `current/` files, `specs/README.md`, `handoff.md` as regenerated, `tasks.md` if re-recorded, and on the last phase the archive move and `decisions.md`) and commit them with a subject that names the spec files in plain words (`docs(specs): update routing spec`). This land commit is the prepared tip; the landed mark it writes, not its message, is what `build`, `inspect` and a re-run of `land` read.

## Step 5. Pull request body

Write the body to a temporary file outside the repo (`mktemp`), since shell quoting mangles multi-line text and a file inside the repo would dirty the tree. One line per paragraph or list item; no em-dash or en-dash. It is an ordinary professional description for a reviewer who never saw the flow: no task, example, decision or phase id, no change name, no flow step. The sections:

- **Summary**: what changes and why, one or two sentences.
- **Changes**: the behaviour delivered, one plain line each, reworded from the tasks' `Behavior:` lines.
- **Verification**: how it was checked, in plain terms: the interface it ran against, what was observed, the test suite.
- **Notes**, only when there is something to say: known limitations a deferred finding records, reworded, and what a later pull request will add.

A repo that tracks `specs/` may link the spec files the pull request changes; in local mode the body never mentions specs. Title: Conventional Commits shape, under 70 characters, describing the behaviour.

## Step 6. Confirm, push, open

Show the user once: the title, the body file path, `git log --oneline <default>..HEAD`, and the exact commands. After the user confirms, push (`git push -u origin <branch>`). When Invocation found an obsolete open pull request of this phase, update it: `gh pr edit <number> --title <title> --body-file <file>`. Only when none is open, create one: `gh pr create --base <default> --title <title> --body-file <file>`, adding `-R <upstream repo> --head <fork owner>:<branch>` for a fork. Then write the phase's line under `## Pull requests` in `record.md` per its contract (number, `prepared at` the pushed head, `code patch`), replacing an old one; in tracked mode commit `record.md` alone (`docs(specs): record pull request`) and push it. Report the URL and that phase N+1 cannot start until it is merged. Never merge it, never post review comments on the user's behalf.

## Step 7. After the merge

Run when the user says the pull request merged, or on re-invocation when the phase's pull request is `MERGED`.

1. **Confirm the merge** from the forge, not from the user's words: `gh pr view <number> --json state,headRefOid,mergeCommit`, the number from the pull request line, current as Invocation defines it. Note `headRefOid` (the last commit the pull request carried) and the local branch tip.
2. **Update the default branch** fast-forward only, as in Step 2.1, and confirm `mergeCommit` is on it (`git merge-base --is-ancestor <mergeCommit> <default>`); until it is, the flow does not advance.
3. **Check nothing unmerged is lost.** `headRefOid` must be an ancestor of the local branch tip (`git merge-base --is-ancestor`). Commits after it (`git log <headRefOid>..<branch>`) are not in the merge and must survive. If `headRefOid` is not an ancestor, the local branch and the pull request disagree: stop and show both. Local mode: now run Step 3.1 to 3.4 on this tip, the verified code, before the branch moves.
4. **Later phases remain.** Move the branch onto the updated default branch so the next phase's diff starts clean. When the tip equals `headRefOid`, nothing is replayed: point the branch at the default branch (`git reset --keep <default>` with the branch checked out) and skip the range comparison below, which needs two non-empty ranges. Otherwise `git rebase --onto <default> <headRefOid> <branch>`. It replays only the commits after the pull request head, so it is correct for every merge style: after a merge commit those commits are already ancestors of the default branch, and after a squash or rebase merge the old shas are gone from it and must not be replayed. Before moving, note the old tip; afterwards, `git range-diff <headRefOid>..<old tip> <default>..<branch>` must show the same commits. If the forge did not delete the merged remote branch, delete it (`git push origin --delete <branch>`) after confirming its head equals `headRefOid`, so the next phase pushes a fresh branch instead of forcing over the old one. Then append `, merged <mergeCommit> on <date>` to the phase's pull request line; `build` reads it, and in tracked mode its next bookkeeping commit carries it.
5. **Change finished.** In local mode, append the merge to the pull request line as in step 4 (now in the archived `record.md`). Remove the worktree first if `tasks.md` named one or `git worktree list` shows the branch checked out elsewhere (`git worktree remove <path>`, run from the main checkout; it refuses on uncommitted work, which is worth stopping over). Delete the local branch only when step 3 found no commits after `headRefOid`, after switching to the default branch (`git switch <default>`): `git branch -d <branch>`; when `-d` refuses only because a squash or rebase merge rewrote the shas, steps 1 and 3 already proved the branch merged, so `git branch -D` is safe. Delete the remote branch as in step 4.

## Hand off

End by naming exactly one next step, the first that applies:

- A precondition failed: the first of `sequence`, `build`, `verify <N>`, `inspect <N>`, the user's answers (then `build`, or `inspect <N>` for one review asked), in Step 1's order; a later-commits undo, a stale check after the sync, or a closed decision that changed the verified spec: `verify <N>` (or `inspect <N>` when only the review is stale).
- `merge.py` refused: the user resolves the clash through `specify`.
- The push was declined, or the pull request is open or closed: the owner merges (or reopens) it, then `land` again.
- Merged, phases remaining: `build` in a fresh session for phase N+1.
- Change finished: `weed` if any review record of this change marked a finding as repeated, otherwise `design` for the next change.
