# Starting a change

How any skill opens a change. One writer per checkout.

1. The working tree must be clean. If not, stop and say what is uncommitted.
2. Update the default branch named in `specs/project.md`.
3. Create a branch from it, named by the convention in `specs/project.md` (a `<type>/<kebab-case-description>` name when the project shows none).
4. When the current checkout is occupied by another change in progress, use a separate worktree instead, and copy `specs/project.md` into the new worktree's `specs/` (the folder is untracked, so a new worktree starts without it).
5. Create `specs/<change>/`, where `<change>` is the branch's description part.
