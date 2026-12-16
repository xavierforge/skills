---
name: land
description: Lands one reviewed phase of a change, moving its spec blocks into the living spec with the merge script, archiving the change after its last phase, and opening the phase's pull request without merging it; after the merge it updates the default branch and readies the change branch for the next phase. Run manually once per phase after review, and again once the pull request is merged.
disable-model-invocation: true
---

# /land: land a phase and open its pull request

Stage 8 of the flow, plus the pull request half of stage 7 (`adopt`, `design`, `spec`, `plan`, `build`, `verify`, `review`, `land`, `retro`). The owner reviews and merges one pull request per phase, and the spec lands with it: `specs/current/` describes what the default branch does, so it changes in the same pull request as the code, never ahead of it and never by hand.

Formats are not restated here. Read `<skill-base>/../adopt/references/contracts/README.md`, then `spec.md` (the landing rules), `specs-readme.md` (the Coverage states), `tasks.md`, `record.md`, `design.md` (Lasting decisions) and `<skill-base>/../adopt/references/contracts/review-phase.md`. When this skill and a contract disagree, the contract wins.

## Invocation

- `land [<N>]`: the pull request that completes phase N, lands its spec blocks, and archives the change when N is the last phase. Without N, the lowest phase whose `### Phase <N>` heading in `spec.md` is not yet marked `(landed <date>)`.
- `land <N> --part`: an earlier pull request of a phase that `plan` split into several. It carries code only and skips Steps 3 and 4; the last pull request of the phase runs without `--part`.
- When this branch already has a pull request, check its state first (`gh pr view --json state,url,headRefOid`): `MERGED` goes straight to Step 7; `OPEN` reports the URL and stops, since new commits on it go through `review` first.

## Principles

- **Files, not memory.** Every precondition is read from the repo. A session's recollection that "verify passed" or "review was clean" counts for nothing; the record on disk is what reviewers and later sessions see.
- **Scripts move the spec.** `merge.py` copies block text verbatim and refuses on any conflict. Editing `current/` by hand to get past a refusal would land text nobody reviewed and hide a clash with another change.
- **Never merge, never force over others.** The owner merges. History is rewritten only on a branch nobody else has pulled.

## Step 1. Preconditions

Check all of them before changing anything, and report every failure at once, each naming the skill that fixes it.

1. **Branch and tree.** The current branch is `<type>/<name>` and matches `Branch:` in `specs/changes/<name>/tasks.md`; otherwise point to `spec`. `git status --porcelain` prints nothing; otherwise ask the user to commit or stash (never stash for them).
2. **Tasks.** `python3 <skill-base>/../adopt/scripts/progress.py --root <project root> --check` exits 0 (otherwise `plan` for an invalid record, or rerun `progress.py` for a stale block), and every task of phase N is `verified` in `tasks.md`; otherwise point to `verify`, or to `build` for tasks not yet implemented. With `--part`: every task whose `Task: T<n>` trailer appears in the commits this pull request carries is `implemented` or `verified`.
3. **Review.** `specs/changes/<name>/review/phase-<N>.md` exists, its `Outcome:` is `clean` or `fixed`, and its `Reviewed head:` is the current code: `git diff --quiet <Reviewed head> HEAD -- . ':(exclude)specs'` exits 0, so only spec or review-record changes came after it. A tree comparison survives a history tidy; a sha comparison would not. Missing, `open`, or stale: point to `review`.
4. **Decisions.** No `record.md` entry `### R<n> | decision | pending` blocks phase N, in either form: `Acted: no, blocked <T ids>` naming a task of phase N, or `Acted: no, blocked landing of phase <N>`. Otherwise the user answers it and `build` writes it back, or `review <N>` for a decision review asked.
5. **Last phase.** Phase N is the last when every other `### Phase` heading is already landed and every task in `tasks.md` is `verified`.

## Step 2. Bring the branch up to date

Before anything is landed, so `merge.py` compares against the default branch's current `current/` and a phase is never marked landed while it still needs review.

1. Derive the canonical remote (`upstream` when it exists, the project is then a fork and nothing is pushed there; otherwise `origin`) and the default branch from `git symbolic-ref refs/remotes/<remote>/HEAD`, never assuming `main`. Fetch, and fast-forward the local default branch only (`git fetch <remote> <default>:<default>`, or `git merge --ff-only` where it is checked out). A refusal means it diverged: stop and report, force nothing.
2. Find whether the branch was pushed: `git rev-parse --verify --quiet @{upstream}`, and whether its remote copy holds commits that are not local.
3. **Unpushed branch.** Tidy history first: each commit that only corrects an earlier commit of this branch (a typo, a missed file, a review fix) is folded into it with `git commit --fixup <sha>` and `GIT_SEQUENCE_EDITOR=: git rebase -i --autosquash <default>`; a commit with its own reviewable purpose stays and only gets its subject fixed. Then `git rebase <default>`.
4. **Pushed branch.** Merge the default branch in (`git merge <default>`); never rewrite or force-push commits another person may have pulled.
5. When a step brought new code from the default branch into files this phase touched, or a conflict needed a judgment call, the reviewed code changed: run the project's gate, report its result, and stop, pointing to `review` for a follow-up round. Nothing is landed yet.

## Step 3. Land the spec

1. Run `python3 <skill-base>/../adopt/scripts/merge.py <name> --phase <N> --root <project root>`. On a non-zero exit, stop and show its `merge:` lines unchanged. A refusal such as "block differs from its text at Baseline" means another change touched that block: the user resolves it, usually through `spec` and `plan` with a new Replace block. Never edit `current/` to get past it.
2. Update the Coverage table in `specs/README.md` for each `current/` file the phase touched, except `decisions.md`: a new file gets a row; a `none (read the code)` row for that domain becomes the file's row; the state is `landed` when every block in the file ends with `Since:`, otherwise `imported, not verified`. Leave rows whose state did not change.
3. Last phase only: run `merge.py <name> --archive --root <project root>`. It moves the change folder to `specs/archive/<date>-<name>/` and appends the design's Lasting decisions to `current/decisions.md`. Read `Worktree:` from `tasks.md` before this, since Step 7 needs it.
4. Run `progress.py --root <project root>`, then `--check`.

## Step 4. Commit

Stage exactly the files Step 3 wrote (`spec.md`, the touched `current/` files, `specs/README.md`, and on the last phase the archive move and `decisions.md`) and commit them as `docs(specs): land <name> phase <N>`. Keep this subject exactly: `review` finds it to fix the next phase's diff base while this pull request is open.

## Step 5. Pull request body

Write the body to a temporary file outside the repo (`mktemp`), since shell quoting mangles multi-line text and a file inside the repo would dirty the tree. One line per paragraph or list item; no em-dash or en-dash. Sections:

- **Summary**: one or two sentences on what the phase delivers.
- **Behaviour**: each task of the phase (or, with `--part`, of this pull request), its title and its `Behavior:` line.
- **Verification**: the Results table rows from `verification/phase-<N>.md` (example, result) and that file's path; with `--part`, say verification runs at the phase's last pull request.
- **Review**: the record's `Outcome`, the count of fixed findings, and each `deferred (D<n>)` or `dismissed` finding in one line with its reason.
- **Spec**: the `current/` files this phase changed, or "code only, the spec lands with the phase's last pull request"; on the last phase, that the change is archived.
- **Remaining**: the later phases by title, or "this completes the change".

Title: Conventional Commits shape, under 70 characters, describing the behaviour rather than the bookkeeping.

## Step 6. Confirm, push, open

Show the user once: the title, the body file path, `git log --oneline <default>..HEAD`, and the exact push and create commands. After the user confirms, push (`git push -u origin <branch>`) and open the pull request with the forge CLI: `gh pr create --base <default> --title <title> --body-file <file>`, adding `-R <upstream repo> --head <fork owner>:<branch>` for a fork. Report the URL. Never merge it, never post review comments on the user's behalf.

## Step 7. After the merge

Run when the user says the pull request merged, or on re-invocation when `gh pr view` reports `MERGED`.

1. **Confirm the merge** from the forge, not from the user's words: `gh pr view <number> --json state,headRefOid,mergeCommit`. Note `headRefOid` (the last commit the pull request carried) and the local branch tip.
2. **Update the default branch** fast-forward only, as in Step 2.1.
3. **Check nothing unmerged is lost.** `headRefOid` must be an ancestor of the local branch tip (`git merge-base --is-ancestor`). Commits after it (`git log <headRefOid>..<branch>`) are not in the merge and must survive. If `headRefOid` is not an ancestor, the local branch and the pull request disagree: stop and show both.
4. **Later phases remain.** Move the branch onto the updated default branch so the next phase's diff starts clean: `git rebase --onto <default> <headRefOid> <branch>`. It replays only the commits after the pull request head, so it is correct for every merge style: after a merge commit those commits are already ancestors of the default branch, and after a squash or rebase merge the old shas are gone from it and must not be replayed. Before moving, note the old tip; afterwards, `git range-diff <headRefOid>..<old tip> <default>..<branch>` must show the same commits. If the forge did not delete the merged remote branch, delete it (`git push origin --delete <branch>`) after confirming its head equals `headRefOid`, so the next phase pushes a fresh branch instead of forcing over the old one.
5. **Change finished.** Remove the worktree first if `tasks.md` named one or `git worktree list` shows the branch checked out elsewhere (`git worktree remove <path>`, run from the main checkout; it refuses on uncommitted work, which is worth stopping over). Delete the local branch only when step 3 found no commits after `headRefOid`: `git branch -d <branch>`; when `-d` refuses only because a squash or rebase merge rewrote the shas, steps 1 and 3 already proved the branch merged, so `git branch -D` is safe. Delete the remote branch as in step 4.

## Hand off

End by naming the next skill. When Step 2 stopped: `review <N>` for a follow-up round, then `land` again. After opening a pull request: wait for the owner's merge, then run `land` again. After the merge, with phases remaining: `build` in a fresh session, for the rest of phase N after a `--part` pull request, otherwise for phase N+1. When the change is finished: `retro` if any review record of this change marked a finding as repeated, otherwise `design` or `spec` for the next change.
