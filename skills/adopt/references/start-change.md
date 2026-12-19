# Starting a change

How any skill opens a change. One writer per checkout.

1. Choose the checkout. If this one is clean and no other change is in progress here, use it: update the default branch named in `specs/project.md` and create the branch from it.
2. If it is occupied (another change's branch is checked out, or the tree has uncommitted work), do not touch it. Fetch, then create a separate worktree with a new branch directly from the fetched default branch, and copy `specs/project.md` into that worktree's `specs/` and link (not copy) `specs/backlog.md`, `specs/archive/`, and `specs/research/` when the notes are kept there, from the main checkout, so each has one copy (the folder is untracked, so a new worktree starts without it).
3. Name the branch by the convention in `specs/project.md` (a `<type>/<kebab-case-description>` name when the project shows none).
4. If `specs/<change>/` already exists and its spec names another branch, stop and ask. Create `specs/<change>/` in that checkout, where `<change>` is the full branch name with each `/` replaced by `-` (so `fix/upload` and `feat/upload` get different folders).
