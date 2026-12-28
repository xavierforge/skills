---
name: adopt
description: Prepares a project for the development flow once, by creating the local working folder (kept out of git) and noting the project's own conventions for the later skills to read; changes no tracked file and commits nothing; run once per project, and again when the conventions change.
disable-model-invocation: true
---

# /adopt: let a project start using the flow

This skill lets a project start using the flow, not reorganise it. It makes three promises: apart from one line in the repository's local exclude file, it writes its own files only under `specs/`, it changes no file git tracks, and it commits nothing. What the trial run in step 2 leaves behind (a local database, logs, caches) is listed in the hand off.

## Guards

- The project must be a git repository; otherwise stop.
- If `specs/` exists and git tracks any file in it, stop and ask the owner: it belongs to something else, or to an earlier layout that needs its own migration.
- If `specs/` holds anything this skill did not write (anything other than `project.md` with the headings below, `GLOSSARY.md`, `research/`, `backlog.md`, `archive/` and change folders), stop and ask instead of treating it as a re-run.
- If `specs/project.md` already exists, this is a re-run: refresh it in step 2, but keep every line that differs from what the lookup finds until the owner has seen the difference and chosen, since the owner may have changed it.

## 1. Create the working folder

Create `specs/` with `research/` and `archive/` inside it, and add the line `/specs/` to `$(git rev-parse --git-common-dir)/info/exclude`, unless `git check-ignore -q specs/` already succeeds. Afterwards confirm `git check-ignore -q specs/` succeeds. Never edit `.gitignore`.

## 2. Note the conventions

Dispatch `Explore` (the read-only lookup role) to find each item below from the project itself (readme, contribution guide, CI configuration, build and package files, agent instruction files). What comes from git history (branch naming, commit messages) you read yourself: the lookup role may have no shell. Write `specs/project.md` with these headings, each a few lines, every line with the `path` it came from:

- `## Checks`: the commands for tests, lint, type check and build, and which one CI treats as the gate, each in the form that is safe in a developer's checkout, then the command that makes a fresh copy of the repository able to run them (installing dependencies, for example), and how long a command takes when that is over 10 minutes. Read what each command does before recording it: one that rewrites files, installs hooks, uses the developer's credentials or reaches outside the machine unless a variable or flag is set is recorded with that setting and one clause on why, and its bare form is named as never to be run; one with no safe form is recorded as not for local use.
- `## Real interface`: how to start a local instance safely and how to send it one request or drive one action, with the safe test data to use; never a secret value, only the name of the variable that holds it.
- `## Branches and pull requests`: the default branch, the branch naming seen in recent history, the pull request template and contribution guide paths, and the commit message convention seen in recent history.
- `## Decision records`: where they live and their format, or `none`.
- `## Documents that describe behaviour`: the path and one line on what each covers, or `none`.
- `## Stage`: one of `local`, `integration`, `production`, saying how far the project's code travels today (only run by its developers; used by other systems or people; deployed for real users). Infer it from deployment configuration, release workflow and published packages; when nothing shows, write `local`. The owner changes this line when the project moves on.
- `## Glossary`: the path of the project's glossary if it has one, else `specs/GLOSSARY.md` (local, not created yet). The owner changes this line to a tracked path in a project of their own; never choose a tracked path for it.
- `## Research notes`: where notes on what was learned by investigation are kept. Always `specs/research/` (local). If the project has a folder that looks like one, name it beside the line as a candidate and do not adopt it: it may be tracked, or one teammate's habit. The owner changes this line to a tracked path in a project of their own where the notes should travel with the code; never choose a tracked path for them.
- `## Reviewer`: `none`. The owner replaces it with the command of an outside reviewer they allow to read this project's source; never fill it in.
- `## Instructions for agents`: the paths of existing agent instruction files, so later skills read them.

Run the `## Real interface` steps once, start to stop, before writing them down as fact: what the project's files say and what it takes to get one answer often differ (a header the request needs, a variable that must be set). Write what worked. The start command the project documents is not assumed safe: read what it starts (background workers, schedulers, anything that calls out or spends money) and start only the smallest part that can answer one request.

## 3. Ask only about contradictions

Ask the owner only where the project contradicts itself (two different gate commands that CI does not all require, two decision record folders; several commands that CI all requires are all the gate, so settle that from the CI configuration first) or where a command could not be confirmed to exist. Ask in one batch, each with a recommendation. An item the project simply does not have is written as `none`, not asked.

## 4. Hand off

Say what was created and that the next step is `design`, or `specify` for a change that is already clear.

`specs/` holds `project.md`, `GLOSSARY.md` when the glossary is local, `research/` (notes on what was learned by investigation), `backlog.md` (what was set aside), one folder per change in progress, and `archive/` (the specs of merged changes, kept for the reasons they hold).
