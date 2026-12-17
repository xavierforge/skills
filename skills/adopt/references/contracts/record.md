# `record.md`
Conventions shared by all contract files are in README.md in this folder.

Purpose: the approved execution boundary, each phase's pull request, then the run log and the user's decision list in one append-only file. Writers: `sequence` (contract and `Approved:`), `build` (entries and the answers to decisions), `verify` (entries), `inspect` (decisions it must ask the user, and their answers), `land` (pull request lines, closing `Acted: yes` decisions), `specify` (answers to verification decisions it closes). Readers: user (pending decisions only), `build`, `verify`, `inspect`, `land`, `weed`, progress script.
```markdown
# Record: <name>
## Execution contract
| Field | Value |
| --- | --- |
| Outcome | |
| Done when | |
| Invariants not to break | |
| Decisions delegated to the agent | |
| Decisions reserved for the user | |
| Limits | spend <amount>, time <hours>, retries per example <n> |
| When stuck | |
Approved: <YYYY-MM-DD>, phase <N> <spec hash>[, phase <N> <spec hash> ...]
## Pull requests
- Phase <N>: #<number> prepared at <full sha>, code patch <patch-id>[, merged <full sha> on <YYYY-MM-DD>]
## Entries
```
Entry formats:
```markdown
### R<n> | attempt | open
- Date: <date> | Task: T<n>
- Attempt: brief <b>, try <1|2>, <role>[, brief changed: <what and why>]
- Tried:
- Result: dispatched | accepted <sha> | failed | discarded, R<n> | rejected by verify, R<n>
- Why it failed:
- Evidence:
### R<n> | assumption | open
- Date: <date> | Task: T<n>
- Assumed:
- Basis:
- Evidence:
### R<n> | decision | pending
- Date: <date> | Task: T<n>
- Class: product behavior | system invariant
- Found: <the spec said X, the run showed Y>
- Options:
- Recommendation:
- Acted: yes, <what> | no, blocked <T ids> | no, blocked landing of phase <N>
- Why:
- Evidence:
- Answer:
- Written to:
```
Example:
```markdown
| Done when | Every approved example passes through the router's public API |
| Limits | spend 5 USD, time 4 h, retries per example 2 |
Approved: 2026-12-16, phase 1 5d1e9c03a7b2f4e6, phase 2 8c0a1b3e5f7092c4
### R11 | attempt | open
- Date: 2026-12-16 | Task: T3
- Attempt: brief 1, try 1, too-te
- Tried: drop unsupported parameters in the request builder
- Result: discarded, R12
- Why it failed: the gate passed, but the report's gaps named `n: 2`, which V1 does not settle and a caller can observe; a public response shape, so R12 instead of a second try
- Evidence: verification/scratch/T3-attempt-1.patch
### R12 | decision | pending
- Date: 2026-12-16 | Task: T3
- Class: product behavior
- Found: V1 says `n` is dropped for Anthropic; the run showed a caller sending `n: 2` gets one choice and a 200
- Options: (a) drop and report as V1 says; (b) reject with 400 when `n > 1`
- Recommendation: (b), a caller asking for two answers silently gets one
- Acted: no, blocked T3 and T5
- Why: the response shape is a public contract; T5 builds on it
- Evidence: tests/anthropic_n.rs, 3e5f7a2
- Answer:
- Written to:
```
Pull requests example:
```markdown
## Pull requests
- Phase 1: #12 prepared at 7c21e0a4d9b2f1e3c5a7b9d0e2f4a6b8c0d2e4f6, code patch 2d4f6b8a0c2e4d6f8a9b0f3c1e5a7d2b4f6e8a0c, merged 1f3a5c7e9b0d2f4a6c8e0b2d4f6a8c0e2b4d6f8a on 2026-12-16
- Phase 2: #15 prepared at 5e2b7c9d1f3a4b6c8d0e2f4a6b8c0d2e4f6a8b0c, code patch 6b8c0d2e4f6a8b0c5e2b7c9d1f3a4b6c8d0e2f4a
```
Rules:
- The contract is filled by `sequence` from the spec and the plan it just wrote, with limits proposed from the size of the change; the user approves it together with scope and phase boundaries, and `sequence` writes `Approved:` with each phase's spec hash as `progress.py --hashes <name>` prints it (the approved content of that phase, defined in `verification-phase.md`), the spec version `build` compares against. `build` starts only when `Approved:` is present and never asks again. After `Approved:` a row changes only through re-planning the user approves; done conditions are never relaxed to declare completion.
- `## Pull requests` holds one line per phase whose pull request `land` opened or reused: its number, the head it pushed (`prepared at`), and `code patch`, the patch-id of the pull request's change outside `specs/` (`git diff <merge base> <head> -- . ':(exclude)specs' | git patch-id --stable`, first column), which lets the drift report recognise a squash merge of it. Reusing the pull request rewrites the line; once `gh pr view <number> --json state,mergeCommit` confirms the merge, `land` appends `, merged <mergeCommit> on <date>`. These are the section's only edits. Later runs of `land` find the pull request by this number, and `build` reads `merged` to know an earlier phase is merged. In tracked mode the line is committed alone right after the pull request is opened, so the pull request's head is that commit, which changes nothing but this file.
- States: attempt and assumption are `open` or `superseded`; decision is `pending` or `decided`. Entries are append-only. The only in-place edits: the state word in the heading; an attempt's `Result`, `Why it failed` and `Evidence` (below); for a decision, `Answer` and `Written to` (the spec.md section where the conclusion now lives), and `land` rewriting the `Acted:` line of a decision the user objects to. A decision is `decided` only once `Written to` is filled. The skill that asked a decision closes it: `inspect` for the decisions it asked, `land` for `Acted: yes` decisions nobody objected to, `specify` for a verification decision answered "the spec is wrong", `build` for every other. A wrong entry is superseded by a new entry, never deleted.
- A failed example in verification where the code is clearly wrong against an unambiguous example is an `attempt` entry (Tried: the example run; Result: the spec said X, the run showed Y) and the responsible task of the current phase goes back to `pending` for `build` (see `tasks.md`). When it is not clear whether the example or the code is wrong, it is a `decision` (`Acted: no, blocked T<n>`) and the task becomes `blocked (R<n>)`: answered "the code is wrong", `build` closes it and runs the task as its next counted try with the failure evidence; answered "the spec is wrong", `specify` edits the example; either way the task's next state is the one the result precedence of `tasks.md` gives.
- Class: ask "if the user did not know this, would the system silently behave differently from what they believe?" Yes is `product behavior`, the only class that becomes a decision. A violated invariant is fixed, never deferred and never a decision; `system invariant` appears only when the agent asks to relax one. Implementation freedom is never recorded.
- Attempts: `Attempt:` is written by `build` only, when the try is dispatched (`Result: dispatched`), and `build` fills `Result` when it ends. A brief gets at most two tries, try 1 by `too-te` (the default implementer role), try 2 by `sai-hu` (the stronger implementer role) with try 1's report and evidence; a task `sequence` marked `migration` or `concurrent state` starts with `sai-hu`. The count is the entries with an `Attempt:` line under the task's highest brief number, accepted ones included, except `discarded`: a try `verify` later rejects stays used (`verify` sets its `Result: rejected by verify, R<n>`), so the next goes to the next tier and a third needs the owner. A brief changed after an answer takes the next number and says what changed; a failure caused by missing information becomes a `decision`, not a try. A stronger tier than `sai-hu` only through a decision the user answers. `verify` writes failed examples as `attempt` entries without an `Attempt:` line.
- Every choice a worker lists under `Gaps and assumptions` about externally observable behaviour becomes a `decision` before its commit is accepted. A concern from `build`'s task check, `verify` or `inspect` that cites neither a spec line nor a regression against the code before the phase is a `decision` too (`Acted: no`, blocking the affected task, or landing for `inspect`), never a failed attempt or a fix; no code changes until it is answered. `verify` sets that task to `blocked (R<n>)` before promotion, even when all its rows passed.
- `Acted: yes` for observable behaviour the brief did not settle and that is cheap to reverse (nothing later builds on it); `Acted: no` and block the dependent tasks for an external format, contract, stored data shape or key invariant. A decision that blocks no task but must be answered before the phase lands (one `inspect` asks) reads `Acted: no, blocked landing of phase <N>`.
- Closing at the phase boundary: an `Acted: no` decision needs the user's explicit answer. `Acted: yes` decisions still pending when the phase lands are listed by `land` in one compact list; unless the user objects, `land` closes them all with `Answer: accepted without objection (<YYYY-MM-DD>)` and the recommendation written to the spec, in a bookkeeping commit before the landing; one written into this phase's approved spec content sends the phase back through `verify`. An objected one has its `Acted:` line rewritten to `no, blocked landing of phase <N>` and is answered like any `Acted: no` decision. `Why` must be clear enough to judge by scanning.
- Record: failed approaches and why; assumptions and their basis; flaky tests or tools; behaviour-level gaps (things dropped or not done, behaviour differing from spec or examples, trade-offs made for the user); when stuck, which condition failed, what was tried, what was learned.
- Do not record: every action or tool call (the transcript has them); work that went to plan (task status and commits have it); pure implementation-freedom choices.
- An entry is a few lines with evidence pointers: short enough to write during the run, concrete enough to resume without the conversation.
