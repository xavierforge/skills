# xavier skills

[繁體中文](README.zh-TW.md)

A spec-first development flow for coding agents: a change is designed, specified with examples, planned in phases, then built, verified against the real interface, reviewed and landed one phase (one pull request) at a time. What a phase lands moves into a living spec, so the spec in the repo always says what the code does. The flow needs no external tool: its files are plain Markdown under `specs/`, kept in shape by two standard-library scripts.

This repo is the single source of truth. The symlink installs below follow it, so make changes here, never in the installed copy.

## The flow

```mermaid
flowchart LR
  adopt["adopt<br/>(once per project)"] --> design --> specify --> sequence
  subgraph phase["per phase, one pull request"]
    build --> verify --> inspect --> tour["tour<br/>(optional)"] --> land
  end
  sequence --> build
  land -- next phase --> build
  land -- last phase --> weed
```

`design` is optional for a request already clear enough to specify. `weed` also runs when a review marks a finding as repeated.

## The skills

| Skill | What it does | What it writes |
| --- | --- | --- |
| [`adopt`](skills/adopt/) | Sets a project up for the flow in one commit, or with `adopt local` keeps every flow file out of git; moves finished spec documents verbatim and registers the ones still in use where they are, drafts invariants | `specs/` skeleton, `verification.md`, `current/invariants.md`, the rule block in `AGENTS.md` (`CLAUDE.local.md` in local mode) |
| [`design`](skills/design/) | Turns an article, a library or a goal into a confirmed direction; opens the change branch | `changes/<name>/design.md`, `glossary.md` |
| [`specify`](skills/specify/) | Writes examples, variation tables, invariants and open questions to read, plus the final blocks that land; gates on approval | `changes/<name>/spec.md` |
| [`sequence`](skills/sequence/) | Splits the spec into phases and vertical-slice tasks; one approval covers scope and the execution contract | `tasks.md`, `record.md` |
| [`build`](skills/build/) | Implements the current phase unattended, one fresh agent per task in a disposable worktree; records gaps and decisions | code commits, `tasks.md`, `record.md`, `handoff.md` |
| [`verify`](skills/verify/) | Runs every example of the phase against the real interface in an isolated instance; hands you copy-paste re-check steps | `verification/phase-<N>.md`, evidence per run |
| [`inspect`](skills/inspect/) | Fresh reviewers check the phase diff against standards and spec; confirmed findings fixed in small batches | `review/phase-<N>.md`, `deferred.md` |
| [`tour`](skills/tour/) | Optional: a picture-first walk of one example through the reviewed code, so you can stand behind the pull request | `tour/phase-<N>.md` |
| [`land`](skills/land/) | Moves the phase's spec blocks into `current/` by script, opens the pull request (never merges); after the merge readies the next phase; archives the change after its last phase | `current/*.md`, `archive/` |
| [`weed`](skills/weed/) | A reviewer from another model family traces a repeated finding or sweeps the deferred list; changes nothing until you rule | proposals, `deferred.md` |
| [`spec-viewer`](skills/spec-viewer/) | Renders the whole `specs/` tree as one HTML page: flow map, progress, decisions, spec diagrams, verification, review, tours | `specs/review.html` (git-ignored) |

Scripts: `skills/adopt/scripts/progress.py` regenerates the progress block and every `handoff.md` (including the next step); `merge.py` moves a phase's spec blocks into `current/` verbatim; `survey_docs.py` lists a project's tracked documents, every reference to them and their location dependencies, and computes which can move. All are python3 standard library only.

## Where the files live in a project

```
specs/
  README.md          index plus generated progress block
  glossary.md, verification.md, deferred.md
  current/           the living spec, changed only by landing
  changes/<name>/    design.md, spec.md, tasks.md, record.md, handoff.md,
                     verification/, review/, tour/
  archive/<date>-<name>/
```

The file contracts are in [`skills/adopt/references/contracts/`](skills/adopt/references/contracts/).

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
3. **Project**: run `adopt` in the target project and merge its commit (or run `adopt local` to keep the flow out of git), then start a change with `design` or `specify`.

Tools: `git`; `gh` for `land`; `python3` (or `uv`) for the scripts.

## Conventions

- **No hardcoded install paths**: skill bodies reach their own files as `<skill-base>/scripts/...`; a neighbor's script by sibling path (`<skill-base>/../adopt/scripts/...`), never by symlink between skills.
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
