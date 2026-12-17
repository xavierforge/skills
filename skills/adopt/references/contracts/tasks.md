# `tasks.md`
Conventions shared by all contract files are in README.md in this folder.

Purpose: the task record; the single source for progress, read by people and by the agents that dispatch work. Writers: `sequence`, `build`, `verify`, `specify`, each only its fields. Readers: progress script, `build`, `verify`, `inspect`.
```markdown
# Tasks: <name>
Baseline: <full commit sha>
Branch: <type>/<name>
Worktree: <path relative to the repo root, optional>
## Phase <N>: <title>

- [ ] **T<n>** <implementation title>
  - Behavior: <what the system can do once this is done>
  - Depends: <T ids or "none">
  - Covers: <E, V, INV ids>
  - Files: <paths>
  - Tests: <red first | either order>, focused `<command>`, imitate <path>[, check before dependents]
  - Hazards: [migration | concurrent state; ]<path: what to watch for; ...> | none
  - Status: pending
  - Evidence:
  - Commits: <full sha> <patch-id>[; <full sha> <patch-id>]

Review at phase end: <E ids>
```
Example (excerpt: the title line and tasks T2, T4 to T6 are omitted):
```markdown
Baseline: 4b8e2d1c9a7f3e6b5d0c2a1f8e7d6c5b4a3f2e1d
Branch: feat/drop-unsupported-params
## Phase 1: Thinnest path

- [x] **T1** Drop one parameter end to end
  - Behavior: a request with `temperature` to an Anthropic model succeeds and the caller and trace both see it was dropped
  - Depends: none
  - Covers: E1, INV-1
  - Files: src/adapters/anthropic.rs, src/trace.rs
  - Tests: red first, focused `cargo test adapters::anthropic`, imitate tests/openai_params.rs, check before dependents
  - Hazards: src/trace.rs: spans are closed in two places, the error path included
  - Status: verified
  - Evidence: 7c21e0a, verification/phase-1.md#E1
  - Commits: 7c21e0a4d9b2f1e3c5a7b9d0e2f4a6b8c0d2e4f6 9b0f3c1e5a7d2b4f6e8a0c2d4f6b8a0c2e4d6f8a

Review at phase end: E1
## Phase 2: Every provider

- [ ] **T3** Anthropic adapter parameter translation
  - Behavior: Anthropic models accept OpenAI-format requests; every unsupported parameter is dropped and recorded
  - Depends: T1
  - Covers: E2, V1, INV-1, INV-3
  - Files: src/adapters/anthropic.rs
  - Tests: red first, focused `cargo test adapters::anthropic`, imitate tests/openai_params.rs
  - Hazards: src/adapters/anthropic.rs: the streaming path builds its own request body
  - Status: blocked (R12)
  - Evidence:

Review at phase end: E2
```
Rules:
- `Status` is exactly one of `pending`, `implemented`, `verified`, `blocked (R<n>)`. The checkbox is `[x]` if and only if Status is `verified`: implemented but not verified on the real interface is not done.
- T1 is the thinnest end-to-end path through the whole system; later tasks widen it. A task is one behaviour slice and may cross modules; split only when two behaviours can fail, ship or need decisions independently. Task IDs run across phases and are never renumbered. Every phase ends with one `Review at phase end:` line.
- `Tests`: `red first` for a reproducible bug, a change to existing behaviour, or a task covering an invariant; `either order` for a plain addition. Every covered example gets an executable test either way, and an unchanged or `(existing)` example must pass before implementation, never fail first. `check before dependents` marks a task whose shared contract later tasks build on: `build` has it checked independently before any dependent starts.
- `Hazards`: what `sequence` found reading the code around the task's seams, `path: what to watch for`, separated by `; `, or `none`. A leading `migration` or `concurrent state` sends the task to the stronger implementer from the first try.
- The progress script requires the seven fields Behavior, Depends, Covers, Files, Tests (with its focused command), Status, Evidence; `Hazards` is optional, and `sequence` writes it on every task anyway; `Commits` appears once `build` accepts a commit.
- Field ownership:

| Field | Who may change it |
| --- | --- |
| Header lines, phases, titles, Behavior, Depends, Covers, Files, Tests, Hazards | `sequence` (re-planning is a user-approved change); `sequence` also assigns the Detail blocks in `spec.md` to these phases |
| Status to `implemented` or `blocked (R<n>)`, out of `blocked (R<n>)` once R<n> is decided (result precedence below); commit shas in Evidence; `Commits:` entries | `build` |
| `Commits:` entries rewritten after folding history | `inspect`, `land` (through the progress script's `--rerecord`) |
| Status to `verified`, back to `pending` after a failed example, or to `blocked (R<n>)` when the failure or a verifier question is a decision; the checkbox; result paths in Evidence | `verify` |
| Status out of `blocked (R<n>)` once a verification decision is answered "the spec is wrong" (result precedence below) | `specify` |

- A `verified` task has non-empty Evidence. A covered example that `failed` because the code is wrong sends the task back to `pending` (checkbox cleared) and appends the result path to Evidence; the `attempt` entry `verify` writes for it tells `build` what to fix. When it is not clear whether the example or the code is wrong, the failure is a `decision` and the task becomes `blocked (R<n>)` with the result path appended (see `record.md` for the two answers). An `inconclusive` or `blocked` result leaves Status at `implemented` and appends the result path. Evidence is append-only. An example of an earlier, landed phase that now fails is the current phase's regression: `verify` returns the current-phase task responsible for it to `pending`, and the brief for that task carries the failing example; a landed phase's tasks are never reopened. A commit sha in it may go stale when history is tidied or rebased before the pull request; the durable link is the `Commits:` field, never the commit message: `build` appends `<full sha> <patch-id>` for each commit it accepts (the patch-id from `git show <sha> | git patch-id --stable`, first column), entries separated by `; `. The progress script resolves an entry by its sha while that commit is in HEAD's history, else by its patch-id among the commits between `Baseline` and HEAD (which survives a rebase or an amend that keeps the diff), and fails closed when neither resolves. A skill that folds a fixup into a task commit runs `progress.py --rerecord <name> --from <head before the fold>` right after, which moves each entry to its new commit.
- Result precedence, stated only here: `verify` first writes every result of a task to `record.md` (each failure and each question its own entry), then sets one state per task: an undecided decision wins (`blocked (R<n>)`, any code failure's entry kept and the rejection still set on its latest attempt); otherwise a confirmed code failure sends it to `pending`; otherwise promotion. An answer "the code is wrong" confirms a code failure at once: `build`, recording it, sets the task's latest `Attempt:` entry, when it reads `accepted`, to `Result: rejected by verify, R<n>` (R<n> the decision), even while another decision keeps the task blocked, so no later answer to that other decision, in any order, can lose it. Once a decision is decided, each task it names takes the first state that applies: `blocked (R<m>)` while another undecided `Acted: no` decision names it; `pending`, which `build` redoes as its next counted try, when it keeps a code failure (its latest `Attempt:` entry reads `rejected by verify`, no try after it) or has no accepted try (none, or its latest `discarded` or `failed`, as after a decision `build` raised); otherwise `implemented`, and `verify` runs next. `build` never dispatches a task that a pending `Acted: no` decision names, and the progress script routes such a task to the decision first.
- `blocked (R<n>)` points at the `record.md` entry that explains the block: a pending decision, or the attempt entry written when the task ran out of retries. Once the decision is decided, the task takes the state the result precedence above gives; a task blocked after two tries returns to `pending` once the user has agreed a new approach (a new brief).
- When the user's re-check contradicts a `verified` task, `verify` unticks the box and handles the difference as a failed example: `pending` when the code is wrong, `blocked (R<n>)` when it is a decision, otherwise `implemented`.
