---
name: adopt
description: Brings a project in line with the spec-first development flow in one commit, setting up the specs folder, importing existing spec documents verbatim, drafting invariants and verification instructions, and writing the agent rule block. Run manually once per project before the first change, and again whenever the flow's file contracts change.
disable-model-invocation: true
---

# /adopt: bring a project into the development flow

The flow keeps every spec, change and decision under one `specs/` folder, and every agent learns where to look from a short rule block in `AGENTS.md`. This skill sets that up in one reviewable commit. It is the first skill of the set (`design`, `specify`, `sequence`, `build`, `verify`, `inspect`, `land`, `weed`), and it is idempotent: re-run it after the flow changes and it brings the project up to the current contracts without touching what the project has written since.

The file formats are not restated here. They live in `<skill-base>/references/contracts/`; start with its `README.md` (the overview and the "Adopting a project" section), and read each contract file before producing the file it describes. When this skill and a contract disagree, the contract wins.

## Principles

- **Import, never invent.** Existing spec text moves verbatim; an area without a spec is recorded as such. Never reverse-engineer a spec from code: a spec inferred from code describes what the code does, bugs included, and would then read as intended behaviour. `specify` documents an area's behaviour with confirmed examples the first time a change touches it.
- **One source of truth.** An imported document leaves its old location (removed, or reduced to a one-line pointer). Two copies drift, and nobody knows which one is current.
- **Every command written down was run.** The verification instructions are what later agents follow cold; an unrun command teaches a wrong step. What cannot be run says exactly what is missing.
- **Derive before asking.** The user is asked only for what the repo cannot answer: confirming invariants, credentials and spend, the default ship stage, and the final go-ahead. No config file is ever required from the user.
- **Keep this session small.** Lookups go to `Explore` (the read-only lookup role); verbatim file moves and command runs go to `too-te` (the role for fully specified mechanical work). Both return summaries and paths, not file contents or raw output.

## Step 1. Guards

1. `git status` must be clean. If not, stop and ask the user to commit or stash; never stash for them. Adoption is one commit, and unrelated changes must not ride along.
2. Find the default branch from the remote (`git symbolic-ref refs/remotes/origin/HEAD`, falling back to `main`). On the default branch, create `chore/adopt-dev-flow` from it. On another branch, ask once whether this branch is meant for the adoption; if not, stop. Never commit adoption work onto unrelated feature work.
3. Detect the mode. **Re-run**: `specs/` exists and `AGENTS.md` or `CLAUDE.md` holds the `<!-- dev-flow:begin -->` and `<!-- dev-flow:end -->` markers; go to Step 9. **First adoption**: anything else. If `specs/` exists without the markers, it belongs to something else: stop and ask the user how to treat it before moving anything.

## Step 2. Survey

Dispatch one `Explore` lookup with this brief, and wait for its report:

- Spec and design documents anywhere in the repo (for example `SPEC*.md`, `docs/`, `design/`, `rfcs/`, `adr/`, `openspec/specs/`): path, a one-line summary, and the heading outline with line ranges. Exclude changelogs, READMEs that are only setup guides, and generated API docs.
- Agent instruction files (`AGENTS.md`, `CLAUDE.md`, `.cursor/rules`, similar): path, and every statement about security, privacy, secrets, resource limits or spend, quoted with `file:line`.
- How the project is built, run and tested: manifest files, task runners (`Makefile`, `justfile`, package scripts, `cargo` aliases), CI workflows, README quickstarts. Quote the exact commands.
- The real interface: what a user actually touches (HTTP API, CLI, TUI, library, agent conversation, eval run), its entry points, ports, config files, environment variables, health or version endpoints, log or trace locations, and any existing test harness that drives it.
- The top-level domains of the code (modules, crates, packages, services), one line each.

**Greenfield** follows when no spec documents are found; **brownfield** when some are. Either way the rest runs the same; brownfield only adds Step 4.

## Step 3. Skeleton

Create, each in its contract's shape and with no invented content:

- `specs/README.md` per `specs-readme.md`: a one-line description of the project taken from its README or manifest, the Coverage table, and the progress markers with nothing between them (the script fills them in Step 8).
- `specs/glossary.md` per `glossary.md`: the `# Glossary` title only. Terms are added when `design` or `specify` settles them, not guessed now.
- `specs/deferred.md` per `deferred.md`: a `# Deferred` title only.
- `specs/current/`, `specs/changes/`, `specs/archive/`, each holding a `.gitkeep` until it has content, since git does not track empty folders.
- The line `specs/**/verification/scratch/` (the pattern also covers a change after it moves to `archive/`) in the root `.gitignore` (created if missing, line added only if absent). Scratch holds unredacted working material that must never be committed. Add `specs/review.html` the same way: it is the page `spec-viewer` generates, and an untracked file would trip the clean-tree guards of the later skills.

Coverage gets one row per domain from the survey. Greenfield: a domain with code but no spec is `none (read the code)`; a project with no code yet has no rows beyond invariants. Brownfield rows come from Step 4.

## Step 4. Brownfield import

1. From the survey's outlines, decide the domain split: which heading ranges of which documents go to which `current/<domain>.md`. Name domains after the code's own subsystems (kebab-case, for example `routing.md`). Show the user the mapping in one table (source range to target file) and take corrections before anything moves.
2. Dispatch `too-te` with the approved mapping and these rules: each target file is `# <Domain>`, then `Source: imported from <old path> on <YYYY-MM-DD>, not verified` (one line per source document), then the blocks. Headings change only so each block sits under exactly one `##` heading: a document title is dropped, a section heading becomes `##`, a nested heading becomes its own `##` block, prefixed with its parent's heading when the name alone would repeat within the file (block headings must be unique, since later changes address blocks by heading). Body text is copied byte for byte: no rewording, reflowing or summarising. No block gets a `Since:` line; that absence is what marks the text unverified.
3. `too-te` then removes each old document, or replaces it with a one-line pointer (`Moved to specs/current/<domain>.md.`) when other files, links or tooling reference its path. It reports the files written and removed and proves the body is unchanged: every non-heading line of each source appears, in order, in its targets.
4. Each imported file is a Coverage row in state `imported, not verified`. Each surveyed domain without a spec gets `none (read the code)`.

## Step 5. Invariants

Draft candidate invariants from what the existing documents and agent instruction files already state about security, privacy, secrets, resource limits and spend, using only the survey's quotes. Each candidate is one rule plus one counterexample (what must never happen), with its source `file:line`. Do not add invariants the project never stated: an invariant here is a rule every future change is held to, and only the user can make it one.

Present the whole list once; the user confirms, edits or drops each. Write only the confirmed ones to `specs/current/invariants.md` in the shape at the end of `spec.md`, numbered `INV-1` upward, each block ending `Since: adopt`. If none is confirmed, skip the file; `specify` adds the first invariant as an ordinary Add block. A written file is the Coverage row `invariants | current/invariants.md | landed`.

## Step 6. Verification instructions

Write `specs/verification.md` per `verification-instructions.md`, every section derived by running it. The discipline:

1. **Run before writing.** Turn the survey's build, launch, readiness, version-check, drive and observe commands into one exact script and dispatch `too-te` to run it in a throwaway working directory outside the repo, on a port or data directory that cannot collide with an instance the user is running. It reports, per command: exit status, the readiness signal it saw (a log line, an endpoint answer), and anything it had to change to make the command work. Only commands that succeeded go into the file.
2. **Ready means usable.** Launch ends with the concrete readiness check and a check that the running instance is this build with this config, not only that a process answers.
3. **Teardown is explicit.** Cleanup stops what the run started by the PID or handle it recorded, never by process name (a name match kills the user's own instances), and leaves evidence in place.
4. **Ask only for what cannot be derived.** Where credentials come from and the spend cap per run are asked once, together. Never print or store a secret; Authorization shows how to check a key without printing it. A command that spends money runs only after the user has named the cap.
5. **Record what cannot be reached.** A section that cannot be completed states the concrete prerequisite and the command attempted, for example `Not yet runnable: needs a staging API key from <source>; tried <command>, got 401.` Greenfield with nothing to launch writes that each section is established by the first change that adds a real interface; `verify` bootstraps it then, with this same run-before-writing procedure.

## Step 7. Rule block

Write the block from `agents-rule-block.md` into `AGENTS.md`, or into `CLAUDE.md` when only that exists; when neither exists, create `AGENTS.md` with just the block. Append it at the end; never edit text outside the markers.

Ask the user once for the default ship stage, recommending `local-development` for a project not yet used by others. It decides which aspects `inspect` checks by default (security and resource limits are checked at every stage); a stage passed to a later command overrides it for that run.

## Step 8. Progress, summary, commit

1. Run `python3 <skill-base>/scripts/progress.py --root <project root>` to fill the progress block, then `--check` to confirm the block matches.
2. Show the user a short summary: mode (greenfield, brownfield or re-run); files created; documents imported, with their targets and whether each old file was removed or reduced to a pointer; invariants written; verification sections complete versus blocked and on what; the rule block's file and ship stage; what was left untouched.
3. After the user confirms, stage only the files this run touched and make exactly one commit: `chore(specs): adopt development flow`. Never push; the user opens the PR.

## Step 9. Re-run

The rule: replace what the flow owns, add what the contracts newly require, never overwrite what the project wrote.

1. Survey only what changed: compare the contract overview in `<skill-base>/references/contracts/README.md` against the existing `specs/` tree, and list spec documents outside `specs/` that no `Source:` line names yet.
2. Replace everything between the rule block markers whole, keeping the existing `Ship stage` value; do not ask for it again.
3. Create files and folders the contracts now require at adoption and the project lacks, as in Steps 3, 5 and 6; files a later skill creates (such as `current/decisions.md`) are left to it. Never rewrite existing content in `current/`, `changes/`, `archive/`, `glossary.md`, `deferred.md` or `verification.md`, even if its shape is outdated: list each such mismatch in the summary for the user to decide.
4. Offer newly found spec documents for import through Step 4.
5. Run Step 8, with the summary reporting what changed since the last adoption. If nothing changed, say so and make no commit.

## Hand off

End by naming the next skill: run `design` to start a change. Remind the user that `current/` now changes only through `land`, and that imported text stays unverified until a change confirms it with examples.
