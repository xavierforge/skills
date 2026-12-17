---
name: adopt
description: Brings a project in line with the spec-first development flow, setting up the specs folder, importing or registering existing spec documents verbatim, drafting invariants and verification instructions, and writing the agent rule block. Run manually as `adopt` (tracked, one commit) or `adopt local` (every flow file kept out of git), once per project before the first change and again whenever the flow's file contracts change.
disable-model-invocation: true
---

# /adopt: bring a project into the development flow

Usage: `adopt` (tracked mode) or `adopt local` (local mode). The argument alone decides; never ask which.

The flow keeps every spec, change and decision under one `specs/` folder, and every agent learns where to look from a short rule block. Tracked mode puts both in git in one reviewable commit. Local mode keeps the flow the owner's private habit, for a repo whose other contributors should see none of it: `/specs/` and `/CLAUDE.local.md` go to `.git/info/exclude`, no tracked file is moved or edited, and nothing is committed; its cost, said once in the summary, is that local specs have no history and do not travel between machines. It is the first of the set (`design`, `specify`, `sequence`, `build`, `verify`, `inspect`, `tour`, `land`, `weed`), and it is idempotent: re-run it after the flow changes and it brings the project up to the current contracts without touching what the project has written since.

The file formats are not restated here. They live in `<skill-base>/references/contracts/`; start with its `README.md` (the overview and the "Adopting a project" section), and read each contract file before producing the file it describes. When this skill and a contract disagree, the contract wins.

## Principles

- **Move only what is finished, never split.** A finished spec document, or one an earlier process left, moves verbatim and whole into `specs/original/`. A document the project still updates, one a tool, script, CI, site or generator finds by its location, and one that cannot be told stay where they are, registered by path, and the project's own rules about them stand; in local mode every document stays. Sorting a document into domains needs the context of a concrete change, and at adoption nobody has it; `specify` brings a section into `current/` the first time a change touches it. Never infer a spec from code: it would describe what the code does, bugs included, as intended behaviour.
- **One source of truth.** A document is moved with `git mv`, never copied, and its content is never edited: only files outside the moved set get their path references updated, in the same commit (links between moved documents stay valid, since relative paths are kept; a document whose own link the move would break stays). Two copies drift apart.
- **Only what git tracks.** Untracked and ignored files are never read, moved or listed: they are someone's local material.
- **One confirmation, not a questionnaire.** A case this skill does not cover gets a proposed handling, a row in the confirmation table, and the run continues; never one question per case. The user is asked only what the repo cannot answer (take over or coexist, invariants, credentials and spend, ship stage, final go-ahead), batched where the steps allow. No config file is ever required.
- **Every command written down was run.** Later agents follow the verification instructions cold, so an unrun command teaches a wrong step; what cannot be run says what is missing.
- **Keep this session small.** Listing tracked files and finding references is deterministic, so this session runs the survey script and hands its output on; reading and summarising go to `Explore` (the read-only lookup role, which has no shell); moves, reference updates and command runs go to `too-te` (the role for fully specified mechanical work). Both return summaries and paths, not contents or raw output.

## Step 1. Guards

1. Tracked mode only: `git status` must be clean (stop and ask the user to commit or stash; never stash for them: unrelated changes must not ride along in the adoption commit). On the default branch from the remote (`git symbolic-ref refs/remotes/origin/HEAD`, falling back to `main`), the adoption branch is created from it in Step 4, named in the Step 3 table; on a branch that already holds the adoption commit, continue on it without asking; on any other branch, ask once whether it is meant for the adoption, and stop if not.
2. **Re-run**: `specs/README.md` exists and the `<!-- dev-flow:begin -->` and `<!-- dev-flow:end -->` markers are in `AGENTS.md` or `CLAUDE.md` (tracked) or `CLAUDE.local.md` (local). When `python3 <skill-base>/scripts/progress.py --root <project root> --mode` names the other mode, stop: "This project is adopted in <mode> mode; re-run `adopt` in that mode. Converting is not supported." Otherwise go to Step 8. **First adoption**: anything else. If `specs/` exists without the markers, it belongs to something else: stop and ask how to treat it before moving anything.

## Step 2. Survey

Run `python3 <skill-base>/scripts/survey_docs.py --root <project root>`: it lists the tracked documents (a document it could not read, being binary, over the size limit or not UTF-8, is named with its reason and gets a row in the Step 3 table). Dispatch one `Explore` lookup with that list and this brief, and wait for its report:

- Only the files named in the list file: this session writes `git ls-files` to a temporary file outside the repository (`mktemp`) and gives its path to `Explore`, which has no shell and cannot tell tracked from ignored; nothing else is read.
- Which listed documents are spec or design documents, or documents an earlier process left (plans, task lists, delta specs, decision records, templates): path, one-line summary, `##` headings, and `still updated`, `finished` or `unclear`, with one line of evidence and its `path:line`. Still updated: a rule telling contributors to update it, a script or tool that reads or writes it, an open status, a template for new ones. Finished needs positive evidence too: every item done, an accepted or superseded status, a plan whose work has shipped. Leave out changelogs, setup-only READMEs, generated API docs, test fixtures and sample data.
- Any other spec process still in operation (its folder, the tool or command that runs it, its open items), and every tool that finds documents by folder, glob or convention (a docs site, a link checker, a spec tool).
- Leftover work, only in documents marked finished (a living document keeps its own list): unchecked task-list items, and items a document plans that the code does not implement, with `path:line`, each marked current, stale or superseded with one line of evidence.
- Sections that hold project rules (what must run before a commit, what needs asking first), and every statement about security, privacy, secrets, resource limits or spend in the documents and agent instruction files (`AGENTS.md`, `CLAUDE.md`, `.cursor/rules`, similar), quoted with `file:line`.
- How the project is built, run and tested: manifest files, task runners (`Makefile`, `justfile`, package scripts, `cargo` aliases), CI workflows, README quickstarts. Quote the exact commands.
- The real interface a user touches (HTTP API, CLI, TUI, library, agent conversation, eval run): entry points, ports, config files, environment variables, health or version endpoints, log or trace locations, any test harness that drives it.
- Every top-level domain of the code (modules, crates, packages, services), one line each, with their paths. This session checks the list against the top-level folders in `git ls-files`.

Tracked mode: then run `survey_docs.py --root <project root> <document> ...` on every document marked finished plus the take-over candidates (Step 3), each path its own argument (`xargs -d '\n'` from a list file). It prints every link, path, include and bare-name mention from tracked files, classified (a bare name is the file name with its extension, `SPEC.md`; the stem alone is not reported), then its verdict per document, `moves` or `stays` with the reason, computed so that what moves can move together (the output format is in the script's header). Hand its output to `Explore` only if a line needs reading to judge.

## Step 3. Plan, then ask once

Build one table from the survey, each row with the handling this skill proposes (greenfield: only Coverage and Unanticipated rows). Same-kind files in one folder with the same handling are one row, with a count and the folder; an exception gets its own row.

- **Take over or coexist** (tracked mode), first in the message: each spec process still in operation, and each main spec the project keeps updating, is the one case where the owner may want the flow to replace it. Default `coexist` (it stays, registered, its rules stand); alternative `take over` (it moves, and a project rule to edit it is overridden by the rule block's `specify` line; for a live process only its finished records move, after its open changes are finished with its own tool). A document the survey marks `stays` for a location dependency cannot be taken over by a move; the row says so.
- **Documents**: tracked mode, a finished one the survey marks `moves` goes to `specs/original/` under its current relative path (`tasks/todo.md` to `specs/original/tasks/todo.md`); every other one stays, with its reason, registered by `/<path>`, in Coverage or under `Project documents`; local mode: every document stays.
- **References** (tracked mode), from the survey script: a `link` or `path` outside the moved set moves to the new path; one marked `(moves together)` stays; a `name` is left.
- **Deferred**: each leftover item, citing its `path:line` after adoption, with keep or drop and a one-line reason (a stale or superseded item is proposed for drop).
- **Coverage**: one row per top-level code domain (module, crate, package, service), named after the code's subsystem (kebab-case); join the domains that the documents describe together in one section, and never split below a top-level domain just because a document has more sections. Each row has its code paths and `not confirmed`, and the File cell and `imported, not verified` where a document stating how the system behaves now holds its text (decision records do not), else `none (read the code)`; the File cell shapes, several documents included, are in `specs-readme.md`.
- **Other sections** (project rules, success criteria, out of scope, resolved questions): stay in their document, no row; a rules section also becomes an invariant source and a `Project rules:` line, shown under the table. A project rule about a document that stays still holds; only a rule to edit a document taken over gets a row, overridden by the rule block's `specify` line.
- **Branch and commit** (tracked mode): the project's stated branch and commit convention when it has one, else `chore/adopt-dev-flow` and `chore(specs): adopt development flow`.
- **Unanticipated**: anything else, with its proposed handling.

Draft candidate invariants in the same pass, from the survey's quotes only: one rule plus one counterexample (what must never happen) each, with its source `file:line`; never one the project did not state, since only the user can make a rule every change is held to. Show it all in one message, judgment first and short: the take-over rows, each with its default; the candidate invariants; the default ship stage, recommended from evidence (`local-development` only when nobody else uses the project; one with releases, a published package or other users gets a later stage, the evidence cited; it sets which aspects `inspect` checks by default); where credentials come from and the spend cap per run, when the interface needs them. Then, under the heading `Defaults to skim`, the counts per row kind, then the full table. The user answers each take-over row, corrects rows, confirms, edits or drops each invariant, and says go, all in one reply. Nothing moves before then.

## Step 4. Skeleton and import

Create, each in its contract's shape and with no invented content:

- `specs/README.md` per `specs-readme.md`: a one-line project description from its README or manifest, `Mode: local` in local mode, the confirmed Coverage rows, the `Original documents` and (tracked mode) `Project documents` lists for documents no row names, and empty progress markers (the script fills them in Step 7).
- `specs/glossary.md` per `glossary.md`: the `# Glossary` title only; `design` and `specify` add settled terms.
- `specs/deferred.md` per `deferred.md`: a `# Deferred` title, then the kept entries in its adoption shape.
- `specs/current/invariants.md` with the confirmed invariants in the shape at the end of `spec.md`, numbered `INV-1` upward, each ending `Since: adopt`, and the Coverage row `invariants | current/invariants.md | landed`. With none confirmed, no file; `specify` adds the first as an ordinary Add block.
- `specs/current/`, `specs/changes/`, `specs/archive/`, in tracked mode each holding a `.gitkeep` until it has content, since git does not track empty folders.
- Tracked mode: the lines `specs/**/verification/scratch/` (also covers a change moved to `archive/`) and `specs/review.html` in the root `.gitignore` (created if missing, each added only if absent): scratch holds unredacted working material that must never be committed, and the page `spec-viewer` generates would trip the clean-tree guards of later skills. Local mode: `/specs/` and `/CLAUDE.local.md` in the file `git rev-parse --git-path info/exclude` names, each only if absent; never `.gitignore`.
- Brownfield, tracked mode: create the confirmed branch; when an answer changed what moves, re-run the reference survey on the final set first (a document it now marks `stays` is registered, no new question). Dispatch `too-te` with the confirmed table: `git mv` each document that moves, its content untouched; update each confirmed reference in files outside the moved set, nothing else in that file; run the build or test command that reads a moved file, if any. It reports moves, edited `file:line`s and exit statuses.

## Step 5. Verification instructions

Write `specs/verification.md` per `verification-instructions.md`, every section derived by running it. The discipline:

1. **Run before writing.** Turn the survey's build, launch, readiness, version-check, drive and observe commands into one exact script and dispatch `too-te` to run it in a throwaway directory outside the repo, on a port or data directory that cannot collide with the user's instances. It reports, per command: exit status, the readiness signal it saw (a log line, an endpoint answer), and anything it had to change. Only commands that succeeded go into the file; a stand-in for an external service the repo lacks is written inline, labelled, and run like the rest.
2. **Ready means usable.** Launch ends with the concrete readiness check and a check that the running instance is this build with this config, not only that a process answers.
3. **Teardown is explicit.** Cleanup stops what the run started by the PID or handle it recorded, never by process name (a name match kills the user's own instances), and leaves evidence in place.
4. **Secrets and spend.** Never print or store a secret; Authorization shows how to check a key without printing it. A command that spends money runs only after the user has named the cap; a need Step 3 did not foresee is asked here, credentials and cap together.
5. **Record what cannot be reached.** An incomplete section states the concrete prerequisite and the command attempted, for example `Not yet runnable: needs a staging API key from <source>; tried <command>, got 401.`; a command deliberately not attempted, such as one the spend cap of 0 rules out, reads `Not attempted: spend cap is 0; needs <key> and a cap above 0.` Greenfield with nothing to launch says each section is established by the first change that adds a real interface; `verify` bootstraps it then, the same way.

## Step 6. Rule block

Write the block from `agents-rule-block.md`, with the confirmed ship stage and one `Project rules:` line per confirmed rule passage (any file, by section heading or line range), into `AGENTS.md`, or into `CLAUDE.md` when only that exists; when neither exists, create `AGENTS.md` with just the block. Local mode: into `CLAUDE.local.md`, created if missing. Append it at the end; never edit text outside the markers.

## Step 7. Progress, summary, commit

1. Run `python3 <skill-base>/scripts/progress.py --root <project root>` to fill the progress block, then again with `--check`.
2. Show the user a short summary: mode (in local mode, with its cost); files created; documents moved, registered or coexisting and references updated; deferred entries; invariants; verification sections complete versus blocked and on what; the rule block's file and ship stage.
3. Tracked mode: after the user confirms, stage only the files this run touched, the moves and reference updates included, and make exactly one commit with the confirmed subject; when HEAD is the unpushed adoption commit, the one confirmation offers to amend it instead. Never push; the user opens the PR. Local mode: nothing is staged or committed.

## Step 8. Re-run

The rule: replace what the flow owns, add what the contracts newly require, never overwrite what the project wrote.

1. Survey only what changed: compare the contract overview in `<skill-base>/references/contracts/README.md` with the `specs/` tree, and find tracked documents outside `specs/` that no `Source:` line, Coverage row or `Project documents` line names and that are not a one-line `Moved to` pointer; `Explore` sorts them with the Step 2 document bullet, and only spec documents are offered (never the root README, agent instruction files or fixtures), through Steps 3 and 4, to be registered where they are. A re-run moves nothing, and nothing already under `specs/` is imported again, whether the project was adopted with `original/` or with the earlier split into `current/`.
2. Replace everything between the rule block markers whole, from `agents-rule-block.md` (so a re-run adds the fixed lines a newer contract has), keeping the existing `Ship stage` and `Project rules:` lines; do not ask for them again.
3. Create what the contracts now require at adoption and the project lacks, as in Steps 4 and 5; files a later skill creates (such as `current/decisions.md`) are left to it. Never rewrite existing content in `current/`, `original/`, `changes/`, `archive/`, `glossary.md`, `deferred.md` or `verification.md`, even if its shape is outdated: list each such mismatch in the summary for the user to decide.
4. Run Step 7 in the project's mode, with the summary reporting what changed since the last adoption. If nothing changed, say so; no commit.

## Hand off

End by naming the next skill: run `design` to start a change (tracked mode: after this commit is merged). Remind the user that `current/` now changes only through `land` and the first-touch extraction in `specify`, that documents left in place stay the project's own, and that imported text stays unverified until a change confirms it with examples.
