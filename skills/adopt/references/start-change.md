# Starting a change

Shared by `design` and `specify`: whichever runs first for a change runs these steps once; the other finds the change already open and resumes. Plain git, any harness.

1. **Clean tree.** `git status --porcelain --untracked-files=no` must print nothing. If it does not, stop and ask the user to commit or stash; never stash for them. A silent stash strands their work on the wrong branch.
2. **Default branch.** Read it from the remote: `git symbolic-ref --short refs/remotes/origin/HEAD` (use `upstream` instead of `origin` when that remote exists), falling back to `git remote show <remote>`; never assume `main`.
3. **Fresh base, fast-forward only.** `git fetch <remote>`, then bring `<default>` level with `<remote>/<default>`: `git merge --ff-only <remote>/<default>` when it is checked out here, otherwise `git fetch <remote> <default>:<default>` (skip when both already point at the same commit). If the fast-forward fails, the branches diverged: stop and report. Never reset or force past it.
4. **Project adopted.** In local mode (`progress.py --mode` prints `local`), `specs/README.md` in this working copy is enough. Otherwise `specs/` must exist on the up-to-date default branch (`git cat-file -e <default>:specs`), not only in this checkout: a new branch starts from there. If it is missing there but present here or on another branch, adoption is not merged yet: stop and say so, naming that branch. If it is missing everywhere, stop and point the user to `adopt`. Never create the folder here.
5. **Name.** Agree on `<type>/<name>` with the user. `<type>` is a Conventional Commits type (feat, fix, docs, test, refactor, chore, perf, build, ci); `<name>` is kebab-case, names the subject, and is also the change folder name. Propose one from the conversation and let the user correct it; never a placeholder such as `feat/wip`.
6. **Resume or open.**
   - Branch `<type>/<name>` already exists: this change was started before. Switch to it, or to the worktree that has it checked out (`git worktree list`), and resume from `specs/changes/<name>/`. Do not recreate anything.
   - It does not exist: create the branch from `<default>` with an explicit start point, `git switch -c <type>/<name> <default>`. Without the start point the change silently builds on whatever branch is checked out.
   - Use a worktree beside the checkout instead (tracked mode only: local `specs/` exists in this working copy alone) when the user runs changes side by side, or when the current checkout is occupied (on another branch with uncommitted or unpushed work): `git worktree add ../<checkout-dir>-<name> -b <type>/<name> <default>`. Then run every later step inside that directory and tell the user its path.
7. **Change folder.** Create `specs/changes/<name>/` if it is missing. Nothing else is created here, and nothing is pushed. In local mode `specs/` survives branch switches untouched, since git ignores it.

The baseline commit is not recorded here: `sequence` writes it into `tasks.md` as the merge base with the default branch.
