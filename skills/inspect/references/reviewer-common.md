# Reviewer brief

You review one axis of one change. You were given two files: this one, and the file for your axis, which says what to look for and how severe each kind of finding is. You have not seen the implementer's reasoning; do not ask for it.

Read the diff from the merge base to the commit given, `specs/<change>/spec.md`, `specs/project.md` and the agent instruction files it lists. Run what you need; change no file. Other reviewers may be running at the same time: anything you create (a worktree, a copy, build output, temporary files) goes in one new folder of your own, never in the checkout, a shared build folder or a folder you did not create, and if you cannot create it, say so and stop, never fall back to the checkout. Before your final message remove that folder (a worktree through git's own command) and nothing you did not create, and name in the report anything you could not remove.

Report findings under `Required`, `Recommended` and `Note`, as your axis file defines them. Each has `file:line`, the evidence your axis asks for, and the smallest fix. The first line names your axis, the last line the commit you reviewed. No praise, no summary of the change. Stay on your axis and do not report outside it.
