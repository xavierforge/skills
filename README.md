# xavier skills

[繁體中文](README.zh-TW.md)

A spec-first development flow for coding agents: a change is designed, agreed in a short spec the owner reviews and approves, cut into tasks, then built, verified against the real interface, reviewed and landed as a pull request. The flow needs no external tool and leaves no flow files in the project's repository.

This repo is the single source of truth. The symlink installs below follow it, so make changes here, never in the installed copy.

## The flow

```mermaid
flowchart LR
  adopt["adopt<br/>(once per project)"] --> design --> specify --> sequence --> build --> verify --> inspect --> land
  subgraph deliver["deliver (unattended)"]
    sequence
    build
    verify
    inspect
    land
  end
  tour["tour<br/>(on request)"]
```

`design` is optional for a request already clear enough to specify. After the owner approves the spec, `deliver` runs `sequence` through `land` without the owner present and calls back only for a decision that is theirs. Intent lives in short commit subjects, the pull request description, tests and decision records; the working files stay local.
## The skills

| Skill | What it does | What it writes |
| --- | --- | --- |
| [`adopt`](skills/adopt/) | Once per project, notes its conventions | `specs/project.md` |
| [`design`](skills/design/) | Settles a direction by example | draft `spec.md` |
| [`specify`](skills/specify/) | Completes the spec, has it challenged, gets approval | `specs/<change>/spec.md` |
| [`sequence`](skills/sequence/) | Cuts the spec into checkable tasks | `specs/<change>/tasks.md` |
| [`build`](skills/build/) | Implements task by task, commits each accepted task | code and tests |
| [`verify`](skills/verify/) | Shows each core behaviour on the real interface | nothing stored |
| [`inspect`](skills/inspect/) | Independent code review | nothing stored |
| [`land`](skills/land/) | Updates from the default branch, writes the pull request, never merges | the pull request |
| [`deliver`](skills/deliver/) | Runs `sequence` through `land` after approval | a draft pull request |
| [`tour`](skills/tour/) | On request, walks you through code | nothing stored |
| [`weed`](skills/weed/) | A reviewer from another model family sweeps for repeated mistakes | proposals |
| [`spec-viewer`](skills/spec-viewer/) | Renders an OpenSpec change as one HTML page | `review.html` |

## Where the files live in a project

`adopt` creates the local `specs/` folder and excludes it through the repository's own exclude file, so it is never committed.

```
specs/
  project.md         the project's conventions
  <change>/spec.md, tasks.md
```

Research notes hold what was learned by investigation, each finding with its date and source. They stay local in `specs/research/` by default; a project of your own can keep them at a tracked path, set in `specs/project.md`.

The backlog (`specs/backlog.md`) is local too: one line for each thing set aside, with why not now and when to look again.

After the merge a change's folder moves to `specs/archive/<date>-<change>/`, local and never edited again: it keeps why the change was made as it was, and is not a description of the code.

The glossary (`GLOSSARY.md` at the repository root, or the path the project already uses) is the one flow document kept in git: the project's own domain terms, written by `design` and `specify` the moment a term is settled.

What stays in the repository: code, tests, existing documents that describe a changed behaviour (updated, never created by the flow), and a decision record for the rare lasting decision.

## Roles

Skills dispatch work to named roles, never to model names. Each role pins its tier in its own frontmatter.

| Role | Tier | Job |
| --- | --- | --- |
| `Explore` | smallest | local read-only lookups |
| `too-te` | small, fast | default implementer, mechanical runs |
| `sai-hu` | one above `too-te` | second attempt on a task, integration, diagnosis |
| `kiam-tsa` | review grade | independent verifier and reviewer, never edits source |

Role files: `agents/claude/*.md` (Claude Code, symlinked) and `agents/codex/*.toml` (Codex, copied). See [`agents/README.md`](agents/README.md). Without the roster, dispatch degrades to a plain subagent carrying the role's one-line contract and says so.

## Installation

> **TL;DR**: open this repo in your agent (Claude Code or Codex) and say **"follow the setup runbook in [AGENTS.md](AGENTS.md)"**. It installs the skills and the roster, then you run `adopt` in each project.

1. **Skills**, one of:
   - `npx skills add xavierforge/skills` (vercel-labs `skills` CLI, any Agent-Skills harness, installs by symlink)
   - or by hand: `for s in skills/*/; do ln -sfn "$PWD/$s" ~/.claude/skills/"$(basename "$s")"; done` (idempotent; re-run after a skill is added)
   - or as a Claude Code plugin (a copy of the skills, no roles): `claude plugin marketplace add xavierforge/skills`, then `claude plugin install xavierforge-skills@xavierforge`
2. **Roles**: per [`agents/README.md`](agents/README.md).
3. **Project**: run `adopt` in the target project (it commits nothing), then start a change with `design` or `specify`.

Tools: `git`; `gh` for `land`; `python3` (or `uv`) for `spec-viewer`.

## Conventions

- **No hardcoded install paths**: skill bodies reach their own files as `<skill-base>/scripts/...`; a neighbor's file by sibling path (`<skill-base>/../adopt/references/...`), never by symlink between skills.
- **Clean scripts**: everything in `scripts/`, python3 standard library or plain bash, no project config file.
- **Both harnesses**: each skill ships an `agents/openai.yaml` for Codex; the frontmatter extras are Claude Code-only; `disable-model-invocation: true` keeps manually run skills off the always-loaded list. Codex-side gaps of the roster are listed in [`agents/README.md`](agents/README.md). The one deliberate model pin is spec-viewer's (the cheapest tier that can run a script).

## Previous pipeline

These skills come from the earlier OpenSpec-based pipeline. They stay installed and working, but they are no longer the recommended path. They need [OpenSpec](https://github.com/Fission-AI/OpenSpec) where marked, plus the rule template in [`openspec-rules/`](openspec-rules/); without a spec directory most fall back to a mini-spec saved verbatim at `.review/<branch-slug>/mini-spec.md`.

| Skill | What it does | OpenSpec |
| --- | --- | --- |
| [`grill`](skills/grill/) | Interview until the change is pinned down; ends in a brief `begin` saves as the spec | none |
| [`begin`](skills/begin/) | Sync the default branch, open a clean feature branch | none |
| [`factory`](skills/factory/) | Drive the active change, one section per round, a fresh subagent every round | required |
| [`section`](skills/section/) | Run one numbered `tasks.md` section, TDD per task, one commit | required |
| [`cross-check`](skills/cross-check/) | Standards and spec review of the diff; persists a verdict | optional |
| [`vibe-diff`](skills/vibe-diff/) | Self-contained diff-review page read against the change's intent | optional |
| [`preflight`](skills/preflight/) | Pre-PR gate: reconcile, run the review layers, rule on findings | optional |
| [`land-old`](skills/land-old/) | Quality gate, adversarial review, organize commits, write the PR body | optional |
| [`retro-old`](skills/retro-old/) | Lessons ledger; a recurring class becomes a script, check or test after approval | optional |

`spec-viewer` still renders a single OpenSpec change as before. The behavioral evals in [`evals/EVALUATION.md`](evals/EVALUATION.md) cover these skills only; the new flow has no evals yet. The eval harness uses `--dangerously-skip-permissions` inside a disposable sandbox checkout so a batch runs unattended; that is not a recommendation for normal work.
