# Role agents

[繁體中文](README.zh-TW.md)

## Why this exists

In short: when the Skills in this repo hand out work, they dispatch to four
custom sub-agents, each pinned to a model tier:

| Role | Tier | Job |
|---|---|---|
| `Explore` (read-only recon) | smallest | Local lookups: files, symbols, sweeps. Conclusions come with file:line citations; it never touches the code and has no web or shell access. |
| `too-te` (apprentice) | mid-small | The default implementer: one task from a complete brief, local implementation choices made freely and reported. Also mechanical runs: test runs, bulk edits, data extraction, web lookups, cloning and small experiments. |
| `sai-hu` (master) | middle | The second attempt after a failed `too-te` attempt, integration across tasks, diagnosis of failures, and the first choice for migrations and genuinely concurrent state transitions. |
| `kiam-tsa` (inspector) | middle | The independent verifier and reviewer: reads anything, runs what its check needs, writes only its own verification and review files and scratch tests, never edits source. |

The point of this setup: a `SKILL.md` only ever names roles, so later swaps of
model or platform never touch a written `SKILL.md`. `agents/claude/` and
`agents/codex/` are just this contract implemented on each platform; the core
rules are identical, only the config format differs.

## Routing

- **Lookups**: reading this repo or this machine goes to `Explore`; anything
  that needs the network or a shell (web search, docs fetch, cloning a
  library, a small experiment) goes to `too-te`.
- **Implementation, two attempts**: every task gets at most two attempts, one
  per tier. Attempt 1 goes to `too-te`; if it fails, attempt 2 goes to a fresh
  `sai-hu` together with the first report and the failure evidence. A task
  marked as a migration or a concurrent state transition starts at `sai-hu`.
  When a failure shows the brief lacked information, it goes back to planning
  instead of to a second attempt.
- **No automatic escalation to the top tier**: when `sai-hu` also fails, the
  task stops and goes to the user as a recorded decision. A stronger model is
  used only when the user decides it.
- **Independent verification**: `kiam-tsa` never verifies its own work and
  never trusts a summary, a worker's or a script's; it opens the decisive
  evidence itself, judges whether each relied-upon assertion could fail,
  traces one invariant across callers and tries one counterexample of its
  own. Each verification or review pass is a fresh `kiam-tsa` that did not
  build or verify the same change.
- **Sessions**: planning (`design`, `specify`, `sequence`) runs in the main session
  on the top tier, since its mistakes cost the most downstream. `build`,
  `verify`, `inspect` and `land` mostly dispatch and read reports, so the
  session itself can run on a middle model.

## Choosing tiers

The pins are a starting point, not a measurement: small experiments with
complete briefs showed the smallest tier solving whole features, while real
work with incomplete specs and traps is still being measured. A role's tier
is one line: `model:` in the role's `agents/claude/*.md`
frontmatter, or `model` and `model_reasoning_effort` in its
`agents/codex/*.toml`. No `SKILL.md` changes.

Do not edit that line by hand. Test the candidate with the role capability
eval ([`evals/roles/`](../evals/roles/README.md)), then apply it with
`agents/set-role-model.sh`; the steps are "Changing a role's model" in `AGENTS.md`.

## Installation

### Claude Code

Symlink the `.md` files under `agents/claude/` into `~/.claude/agents/`; that
way, when the repo updates, these custom sub-agents upgrade with it:

```bash
for f in agents/claude/*.md; do ln -sfn "$PWD/$f" ~/.claude/agents/"$(basename "$f")"; done
```

### Codex

Copy the `.toml` files under `agents/codex/` straight into `~/.codex/agents/`:

```bash
mkdir -p ~/.codex/agents && cp agents/codex/*.toml ~/.codex/agents/
```

Note that Codex is currently (codex-cli 0.150) less flexible; two limitations
make plain copying the only install method that works:

- **No symlink support**: a linked file shows up in the listing, but actually
  running it errors out (agent type is currently not available), so after
  changing a config file, remember to copy it over again.
- **Global path only**: it reads the user-wide folder exclusively; the
  project-level `.codex/agents/` in the official docs is never picked up.

_(Aside: Codex's tool listing is generated dynamically. Before any files are
installed you will not even see a role parameter; it appears once they are in
place.)_

## Dispatch

Once both platforms are installed, there is no need for elaborate model
routing in a global CLAUDE.md or AGENTS.md. Write one line in a script,
"dispatch the `too-te` role", and the system takes care of itself:

- **Claude Code**: goes through the Agent tool's subagent mechanism.
- **Codex**: goes through the spawn tool's `agent_type` argument, which loads
  the matching instructions and applies the model and reasoning effort set in
  the TOML. Note that in Codex only the proper argument (`agent_type`)
  actually summons a role; just naming a task or subagent after a role does
  nothing.

Whoever dispatches, every role is a leaf: it never asks a person, never waits
for a reply and never delegates further. It finishes, or ends the run with a
report, stopping only for a failing check, a choice its brief marks as costly
to reverse, or an irreversible action the brief did not authorize. Implementer
reports end with a `Gaps and assumptions` heading (or `none`): every mismatch
with the brief and every choice the brief did not settle, marked local, cheap
to reverse or costly to reverse. The dispatcher reads it before accepting the
work and records it in the change's record.

A lead on Claude Code can send review axes of `inspect` to the Codex side
without changing harness: `agents/outside-reviewer.sh` runs one axis as
`kiam-tsa` through `codex exec`, taking the model, effort, sandbox and
instructions from `agents/codex/kiam-tsa.toml`. The owner names it on the
`## Reviewer` line of a project's `specs/project.md`, with `--axes` listing
the axes that go outside; the rest stay with the local role. `--dry-run`
prints the command without calling a model, and `--help` lists the arguments.

## Known platform differences (Codex degraded mode)

No sugarcoating here: Codex's config cannot yet reach full parity with Claude
Code:

- **No hard turn ceiling**: `too-te` has `maxTurns: 80` as a forced brake on
  the Claude Code side, but Codex has no such feature, so the budget can only
  be written into the prompt as self-restraint; the system will not cut the
  line for us. The fallback is the contract's rule to stop early and report
  what is done, the next step and where the work sits.
- **No precise tool restriction (Tool Blocklist)**: Claude Code can pin roles
  down to leaf nodes in config (`disallowedTools: Agent, Workflow` on
  `too-te` and `sai-hu`), restrict `Explore` to reading, and withhold Edit
  from `kiam-tsa`. Codex currently has no such denylist mechanism. That said,
  testing shows subagents spawned on the current version cannot reach any
  multi-agent tools in the first place, so "no further delegation" is
  natively guaranteed for now; the `[agents] enabled = false` and written
  rules in the Codex rendering are insurance against a future release
  opening up nested spawning. What truly stays on the honor system is the
  finer tool restriction, such as requiring `explore` to use only read tools,
  which has no counterpart in Codex.
- **Coarser sandbox permissions**: Codex's sandbox is a three-way switch
  (read-only, workspace-write, danger-full-access); we set `explore` to
  read-only and the other three to write. `kiam-tsa` needs write to run
  builds and save its reports, so its no-source-edit rule is prompt-only on
  Codex. Even on Claude Code it is only partly enforced: without Edit it
  cannot patch a file in place, but Write and Bash can still change any file.

To sum up, this repo provides basic dual-platform support. If you need
hardened safety guarantees (such as a strict forced stop or tool lockdown),
you will still have to tune things yourself against what the platform can do
at the time.
