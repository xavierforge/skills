# AGENTS.md

Discipline for any agent or contributor working inside this repo. Keep it short and follow it exactly.

## Setup runbook

When the user asks to set up this machine or a project, execute this section top to bottom and report what was installed and what was skipped. Everything else in this file is discipline; this part is work. Run from this repo's root.

Machine setup (once per machine):

1. **Skills**: `npx skills add xavierforge/skills` if npx is available; otherwise the symlink loop (it covers every skill folder, the new flow and the previous pipeline alike; re-run it after a skill is added):
   `for s in skills/*/; do ln -sfn "$PWD/$s" ~/.claude/skills/"$(basename "$s")"; done`
2. **Role roster, Claude Code**, four roles: `Explore`, `too-te`, `sai-hu`, `kiam-tsa` (symlink, so it follows this repo):
   `for f in agents/claude/*.md; do ln -sfn "$PWD/$f" ~/.claude/agents/"$(basename "$f")"; done`
3. **Role roster, Codex** (copy, not symlink: Codex rejects linked agent files, reads only the user-wide folder; re-copy after any roster edit):
   `mkdir -p ~/.codex/agents && cp agents/codex/*.toml ~/.codex/agents/`
4. **Verify**: `ls -l ~/.claude/skills ~/.claude/agents` shows links resolving into this repo; `ls ~/.codex/agents` lists the four role toml files.

Project setup (per project):

5. **Adopt**: run the `adopt` skill in the target project. Tracked mode (`adopt`) creates `specs/` and the `AGENTS.md` rule block in one commit; merge that commit before starting a change. Local mode (`adopt local`) writes `specs/` and `CLAUDE.local.md`, kept out of git, and commits nothing. No OpenSpec is needed.

Previous pipeline only (a project that stays on the OpenSpec-based skills listed in the README):

6. **OpenSpec**: initialize it in the target project per OpenSpec's own docs if `openspec/` does not exist there.
7. **Rule template**: `cp openspec-rules/config.template.yaml <project>/openspec/config.yaml`. This turns on the tasks/design rules those skills expect (plan lint, verification evidence, the `decisions.md` ledger); see [`openspec-rules/README.md`](openspec-rules/README.md).

Never edit installed copies; this repo is the source of truth.

## Changing a role's model

When the owner asks to move a role (`too-te`, `sai-hu`, `kiam-tsa`) to another model, on Claude Code or Codex, execute this top to bottom from the repo root. `<role>`, `<harness>` (`claude` or `codex`), `<candidate>` (model id) and, for Codex, `<effort>` come from the request. Who decides: apply a switch only when the owner asked for it; a missed threshold is reported, never overridden, and never answered by relaxing `thresholds.json`. `Explore` has no capability test: switch it with step 5 alone.

1. **Dry run**: `evals/roles/run_role_eval.sh <role> --executor <harness> --model <candidate> [--effort <effort>] --dry-run`. Check the resolved role file, the cells and the commands. No model is called.
2. **Smoke**: the same command with `--smoke` instead of `--dry-run` (one cell). On exit 4 (auth failure, rate limit or usage limit) stop and report; do not retry.
3. **Default cells**: the same command with neither flag. Same stop rule. This runs serially in the main session, never inside a subagent.
4. **Judge**: `python3 evals/roles/compare.py evals/roles/results/<role>/<harness>-<candidate>-<date>.jsonl <previous result file of the role's current model, if any>`. Exit 0 means the thresholds hold; 1 a threshold is missed; 2 the run is incomplete (rerun the missing cells only after the limit window has passed, in a new invocation).
5. **Apply, only on exit 0**: `agents/set-role-model.sh <role> <harness> <candidate> [<effort>]`, then for Codex `agents/set-role-model.sh <role> codex <candidate> [<effort>] --install` (Codex reads copies, so the roster must be re-copied; Claude role files are symlinked into `~/.claude/agents/` and take effect at once). Commit the role file and the result file together in one commit: `refactor(agents): move <role> to <tier or family>`. Model ids live only in the role files and result files: the subject, body and any doc name the tier or family, never the model id. Update the tier column in `agents/README.md` and its zh-TW mirror if the tier changed.
6. **On exit 1 or 2**: change nothing. Report the failing cells (from the compare table: cell, score, failed test names or verdict reason) and the difference from `evals/roles/baseline.md` or the previous result file. The result file may be committed on its own as evidence (`chore(evals): record <role> candidate run`), only if the owner wants it kept.

## Commit and branch style

- Conventional Commits: `type(scope): imperative subject`. Lowercase scope named after the subsystem (`skills`, `agents`, `evals`, `docs`). The subject must not contain "and"; if it needs one, split the commit.
- One commit per coherent, reviewable decision.
- Branch names: `<type>/<kebab-case-description>`.
- No em-dash or en-dash anywhere in the repo: commit messages, PR and issue text, and prose. Restructure with commas, parentheses, or colons instead.

## Portability

- No model names in skill bodies or in any `agents/openai.yaml`. Model names live only in `agents/claude/*.md` frontmatter and in spec-viewer's existing `model:` pin. Everywhere else, route by role.
- No personal absolute paths and no private repo names in skill bodies, descriptors, or docs. Reference a skill's own files through its base directory, not a hardcoded install path.
- Dispatch by role name. On a role's first mention in a given file, note the role in parentheses so a reader who does not know the roster can still follow.

## Sync rules

- `agents/claude/*.md` are the role source of truth for all four roles (`kiam-tsa` included). Any installed copy must be byte-for-byte identical to the file here, and `agents/codex/*.toml` must be re-copied after any roster edit.
- Each skill's `agents/openai.yaml` Codex descriptor tracks that skill's SKILL.md `description`; update the descriptor whenever the description changes.
- Every `<doc>.md` with a `<doc>.zh-TW.md` sibling is a mirror pair (today: the root README, `agents/README.md`, `evals/EVALUATION.md`): change both together, keep structure aligned. The zh-TW rendering is a natural translation that keeps English jargon, never a literal one.

## Evals

- `evals/` is a Claude Code-only measurement layer that calls the `claude` CLI directly. It does not move with the dual-harness wording, and its `--dangerously-skip-permissions` usage is a deliberate, sandboxed choice; leave it as is.
- `evals/roles/` (the role capability eval) is the exception that runs either executor, `claude` or `codex`, through one adapter function each; its rules are in `evals/roles/README.md`.
