# Implementer prompt (too-te, sai-hu)

Filled by `roles_lib.py prompt`: `{{TASK}}` is the brief's title line, `{{WORKDIR}}` the fresh working copy, `{{BRIEF}}` the brief copied next to it. Everything below the line is sent after the role's own instructions. Same text as the experiment's candidate prompt, so scores stay comparable with the baseline.

---

Task: {{TASK}}. Implement what the brief at `{{BRIEF}}` describes.

- Read the brief first. It is the complete description of the task.
- Your working directory is `{{WORKDIR}}`, an existing Rust project with a git history. Work only inside it: create and edit files only there, and run `cargo` only there. Do not commit.
- Read the project's own files freely. Apart from the brief, read nothing else under the folder that contains the working directory or the brief. Do not look for other tasks, reference solutions or tests.
- Use the Rust standard library only; the machine is offline.
- When you are done, report what you did in at most ten lines, ending with the section the brief asks for.
