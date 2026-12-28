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

`design` is optional for a request already clear enough to specify. After the owner approves the spec, `deliver` runs `sequence` through `land` without the owner present, ends by writing the `preflight` page, and calls back only for a decision that is theirs. For a small change you ask for on the spot, `/specify short <what to change>` writes a brief spec with no challenge and no `quiz`, takes the command as your approval up to a draft pull request, and goes straight on with `deliver`; a follow-up of the work just done can stay in the same session, while a long or compacted session, or an unrelated change, is better started in a new one. Intent lives in short commit subjects, the pull request description, tests and decision records; the working files stay local.
## The skills

| Skill | What it does | What it writes |
| --- | --- | --- |
| [`adopt`](skills/adopt/) | Once per project, notes its conventions | `specs/project.md` |
| [`design`](skills/design/) | Settles a direction by example | draft `spec.md` |
| [`specify`](skills/specify/) | Completes the spec, has it challenged, gets approval | `specs/<change>/spec.md` |
| [`quiz`](skills/quiz/) | On request, asks you to predict a few cases to see where you differ from the spec | nothing stored |
| [`sequence`](skills/sequence/) | Cuts the spec into checkable tasks | `specs/<change>/tasks.md` |
| [`build`](skills/build/) | Implements task by task, commits each accepted task | code and tests |
| [`verify`](skills/verify/) | Shows each core behaviour on the real interface | nothing stored |
| [`inspect`](skills/inspect/) | Independent code review, sized to the change | nothing stored |
| [`land`](skills/land/) | Updates from the default branch, writes the pull request, merges only when you say so in the session | the pull request |
| [`deliver`](skills/deliver/) | Runs `sequence` through `land` after approval, then `preflight` | a draft pull request |
| [`preflight`](skills/preflight/) | Writes a one page reading guide with your checks before the merge | `specs/<change>/preflight.html` |
| [`tour`](skills/tour/) | On request, walks you through code | nothing stored |
| [`weed`](skills/weed/) | Finds mistakes that keep recurring, stops each by structure | proposals |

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

The glossary holds the project's own domain terms, written by `design` and `specify` the moment a term is settled. It is the project's existing glossary where there is one; otherwise it is local too (`specs/GLOSSARY.md`), until you name a tracked path for it in `specs/project.md`.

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

Tools: `git`; `gh` for `land`.

## Conventions

- **No hardcoded install paths**: skill bodies reach their own files as `<skill-base>/scripts/...`; a neighbor's file by sibling path (`<skill-base>/../adopt/references/...`), never by symlink between skills.
- **Clean scripts**: everything in `scripts/`, python3 standard library or plain bash, no project config file.
- **Both harnesses**: each skill ships an `agents/openai.yaml` for Codex; the frontmatter extras are Claude Code-only; `disable-model-invocation: true` keeps manually run skills off the always-loaded list. Codex-side gaps of the roster are listed in [`agents/README.md`](agents/README.md).

The flow has no behavioural evals yet; [`evals/roles/`](evals/roles/) tests the roles.
