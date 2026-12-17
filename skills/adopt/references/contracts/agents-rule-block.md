# `AGENTS.md` rule block
Conventions shared by all contract files are in README.md in this folder.

Purpose: the project-level rules every agent loads; `adopt` maintains it in `AGENTS.md`, or in `CLAUDE.md` when the project has no `AGENTS.md`, and in local mode in `CLAUDE.local.md`, which git never sees. Writer: `adopt`. Readers: every agent.
```markdown
<!-- dev-flow:begin -->
## Development flow
- Start from specs/README.md: the living spec index and active changes.
- Use the terms in specs/glossary.md; define a new term there before using it.
- Ship stage: <local-development | internal-integration | production-readiness>
- Verify against the real interface as described in specs/verification.md.
- Commit and pull request text describe the change only: no task, example, decision or phase ids.
- specs/ is local: never stage or commit it, and never mention it in a commit or pull request.
- Where a project rule says to edit a document under specs/original/, change the spec through `specify` instead: those documents are moved and never edited.
- Coexisting process: <path>: a change started with that process follows it; a change started with this flow's skills starts from specs/README.md; the project's own rules about when its process is required still hold.
- Project rules: <path>[: <section heading> | :<first line>-<last line>]
<!-- dev-flow:end -->
```
Pointer, only when the block is in `AGENTS.md` and a separate `CLAUDE.md` exists that is not a link to `AGENTS.md` and neither imports nor points to it (agents that load only `CLAUDE.md` would never see the block): appended to `CLAUDE.md`, with nothing else in that file changed:
```markdown
<!-- dev-flow-pointer:begin -->
Development flow rules: see the Development flow section of AGENTS.md.
<!-- dev-flow-pointer:end -->
```
Example: in a filled block the stage line reads `- Ship stage: local-development`, and a rules line reads `- Project rules: specs/original/SPEC.md: Development rules`, `- Project rules: AGENTS.md: Commit rules` or, for an untitled passage, `- Project rules: CONTRIBUTING.md:12-30`; the path is from the repository root and may be any file, the project's own agent instruction file included; every other line is fixed text, the `specs/ is local` line appears only in local mode, and the `specify` line (before the `Project rules:` lines) only in tracked mode, where finished documents move to `original/`; it concerns only those, so a project rule about a document left in place, a coexisting spec included, still holds. One `Coexisting process:` line per spec process the owner kept with coexist, naming its folder, only then. One `Project rules:` line per passage that holds project rules (what must run before a commit, what needs asking first); none when there is no such passage.
Rules: on re-run `adopt` replaces everything between the markers whole, keeping the `Ship stage`, `Coexisting process:` and `Project rules:` values; text outside them is never touched. The pointer markers are distinct from the block markers, so a file holding only the pointer never counts as holding the block; a re-run replaces the pointer whole, adds it when it is now needed and removes it when it no longer is. `Ship stage` is the project default; a stage passed to a command overrides it for that run without asking.
