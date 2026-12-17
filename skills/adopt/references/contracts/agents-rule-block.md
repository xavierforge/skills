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
- Project rules: <path>: <section heading>
<!-- dev-flow:end -->
```
Example: in a filled block the stage line reads `- Ship stage: local-development`, and a rules line reads `- Project rules: specs/original/SPEC.md: Development rules`; every other line is fixed text, and the `specs/ is local` line appears only in local mode. One `Project rules:` line per section of an imported document that holds project rules (what must run before a commit, what needs asking first); none when there is no such section.
Rules: on re-run `adopt` replaces everything between the markers whole, keeping the `Ship stage` and `Project rules:` values; text outside them is never touched. `Ship stage` is the project default; a stage passed to a command overrides it for that run without asking.
