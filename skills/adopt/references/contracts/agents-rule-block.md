# `AGENTS.md` rule block
Conventions shared by all contract files are in README.md in this folder.

Purpose: the project-level rules every agent loads; `adopt` maintains it in `AGENTS.md`, or in `CLAUDE.md` when the project has no `AGENTS.md`. Writer: `adopt`. Readers: every agent.
```markdown
<!-- dev-flow:begin -->
## Development flow
- Start from specs/README.md: the living spec index and active changes.
- Use the terms in specs/glossary.md; define a new term there before using it.
- Ship stage: <local-development | internal-integration | production-readiness>
- Verify against the real interface as described in specs/verification.md.
<!-- dev-flow:end -->
```
Example: in a filled block the stage line reads `- Ship stage: local-development`; every other line is fixed text.
Rules: on re-run `adopt` replaces everything between the markers whole; text outside them is never touched. `Ship stage` is the project default; a stage passed to a command overrides it for that run without asking.
