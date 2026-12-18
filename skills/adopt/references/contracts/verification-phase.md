# `verification/phase-<N>.md`
Conventions shared by all contract files are in README.md in this folder.

Purpose: the copy-paste steps the user re-checks with, and the results of the agent's own run. Writer: `verify`. Readers: user, `inspect`, `land`.
`````markdown
# Verification: phase <N>

Verified head: <full sha the instance was built from>
Spec hash: <spec hash of this phase when verified>
Change kind: behavior change | performance claim
Environment: <instance, config>
Prepared: <what was built and placed, where>. Untouched: <what was not changed>.
Tested: <one sentence on what this tests>.

1. <step title>
   ```sh
   <self-contained command with cd and env vars>
   ```
   Expected: <result>

| Field | Expected | Also passes |
| --- | --- | --- |

When done: paste back the output of steps <n>; on failure also attach <what>.
## Results
| Example | Precondition held | Result | Evidence |
| --- | --- | --- | --- |
| suite | n/a | <result> | verification/phase-<N>/run-<k>/suite.txt |
| counterexample | <yes, no, n/a> | <result> | <what was tried>, verification/phase-<N>/run-<k>/<file> |
Verifier: invariant <INV id> traced through <callers>; tests that could not fail: <names, or none>; regression probe: <paths compared with the code before this phase>
`````
Example:
`````markdown
Verified head: 7c21e0a4d9b8f6e2c1a3b5d7f9e0c2a4b6d8f0e1
Spec hash: 5d1e9c03a7b2f4e6
Change kind: behavior change
Environment: router on port 18080, verify.toml
Prepared: release build, request file in verification/scratch/. Untouched: your own router config and running instances.
Tested: an unsupported parameter is dropped and reported to the caller and the trace.

1. Start an isolated router
   ```sh
   cd ~/src/router
   ./target/release/router --config verify.toml --port 18080 --trace specs/changes/drop-unsupported-params/verification/scratch/trace.jsonl & echo $! > specs/changes/drop-unsupported-params/verification/scratch/router.pid
   ```
   Expected: no error output
2. Confirm it is ready and is this build
   ```sh
   curl -s localhost:18080/version
   ```
   Expected: `"commit":"7c21e0a"`
3. Send a request with `temperature`
   ```sh
   cd ~/src/router && curl -si localhost:18080/v1/chat/completions -H 'x-request-id: p1-run-2-e1' -d @specs/changes/drop-unsupported-params/verification/scratch/e1.json
   ```
   Expected: status 200 and header `x-router-dropped-params: temperature`
4. Read the trace record of that request
   ```sh
   cd ~/src/router && grep '"request_id":"p1-run-2-e1"' specs/changes/drop-unsupported-params/verification/scratch/trace.jsonl
   ```
   Expected: `"dropped_params":["temperature"]`
5. Stop the router
   ```sh
   cd ~/src/router && kill $(cat specs/changes/drop-unsupported-params/verification/scratch/router.pid)
   ```
   Expected: no output

| Field | Expected | Also passes |
| --- | --- | --- |
| HTTP status | 200 | none |
| dropped_params | ["temperature"] | none |

When done: paste back steps 2 to 4; on failure also attach the trace file.
## Results
| Example | Precondition held | Result | Evidence |
| --- | --- | --- | --- |
| E1 | yes | passed | verification/phase-1/run-2/e1.txt |
| INV-1 | yes | passed | verification/phase-1/run-2/inv1.txt |
| V1#2 | no | inconclusive | verification/phase-1/run-2/v1-2.txt |
| suite | n/a | passed | verification/phase-1/run-2/suite.txt |
| counterexample | yes | passed | `temperature` and `top_k` together, both listed, verification/phase-1/run-2/cx1.txt |
Verifier: invariant INV-1 traced through the chat and tool-call handlers; tests that could not fail: none; regression probe: src/adapters/anthropic.rs, src/trace.rs
`````
Rules:
- Result is one of `passed` (ran against the declared environment, matched), `failed` (ran, contradicted), `blocked` (missing key or authorization; other checks still run, remaining steps are left for the user), `inconclusive` (ran, but cannot prove the claim).
- Rows: one per E id and INV id, and one per data row of a covered variation table, named `V<n>#<r>` (`V1#2` is the table's second row under the header); a bare `V<n>` row covers nothing, and a covered `V<n>` whose table has no data rows is malformed.
- After the user's own re-check, `verify` appends below the Results table `User re-check: <YYYY-MM-DD>, run-<k> at <short Verified head>, spec <Spec hash>, verification.md <hash>, no differences`, or the same prefix ending `<example id>: <what differed> (agent run caught it: yes | no)`, one line per difference. Both hashes are the ones `progress.py --hashes <name> --phase <N>` printed when the user replayed. A line counts only while `specs/verification.md` and the phase's approved spec content still have those hashes, and only for the run it names, unless the code at its head equals the code at the new `Verified head` (then a rerun carries it forward unchanged; otherwise it is dropped). The last line that counts is the verdict: a later difference overrides an earlier `no differences`.
- A mock run is never `passed`. Precondition not met is `inconclusive`; it may be re-run within the contract's retry limit, then reported. `Precondition held` is `yes`, `no` or `n/a`; a `passed` row never has `no`.
- `Verified head` is the commit the instance was built from, and `Spec hash` the hash of this phase's approved spec content at that moment: everything in the working tree's `spec.md` outside Detail, plus its `### Phase <N>` blocks, the landed mark ignored, hashed as the first 16 hex digits of SHA-256 over those lines joined by newlines (`progress.py --hashes <name> --phase <N>` prints it). The head is fresh when no code changed outside `specs/` (`git diff --quiet <Verified head> HEAD -- . ':(exclude)specs'`) and the working spec still has that hash; bookkeeping (`tasks.md`, `record.md`, `handoff.md`, verification and review files, other phases' blocks) does not count. No spec file is read from git, so the check is the same whether or not `specs/` is tracked; a phase file without `Spec hash` is stale. `land` refuses a stale one. An uncommitted answer written into the spec already reads as stale. Any such change after verification (a review fix, an answer written into the spec, a sync that brought code in) sends the phase back through `verify <N>`, which re-runs the whole phase and rewrites this file.
- The gate is one command, run by `verify` before it marks a phase verified and by `land` immediately before the merge script: the progress script's `--gate <name> --phase <N>`. It exits 1 with one line per failure: a task of the phase not `implemented` or `verified` (one `blocked (R<n>)`, by a verifier question too, keeps the phase unverified); a Results row missing for an E, V row or INV id in the phase's tasks' `Covers` or its `Review at phase end:` line, or for `suite` or `counterexample`; a malformed covered `V<n>`; any row not `passed`, or `passed` with `Precondition held` `no`; Evidence not in an accepted form (the Evidence rule below); `Verified head` missing or not fresh; and, while the flow is in first use (`specs/archive/` holds no change yet), no counting `User re-check:` line or a latest one with a difference. `handoff.md`'s next step runs the same checks.
- Steps have no blanks to fill and are self-contained: they launch their own instance, check it is ready and is this build, read every observation point the example names (filtered only by this run's own request id, never by field, so status and trace stay visible; a launched service's PID is captured from the service itself, not from a compound command), and end with teardown. The agent's cleanup stops only its own instance and leaves everything the steps use in place.
- Evidence files go in `verification/phase-<N>/run-<k>/`, where `k` counts the runs of that phase, redacted as they are written (a local file gets shared too); scratch goes in `verification/scratch/`. Every folder under `verification/` is local working material and only the files directly in it are tracked: git-ignored in tracked mode (`specs/**/verification/*/`), never staged, committed or pushed, and not kept once the change lands, so the committed phase file is the lasting record. Results shows the latest run, the highest `run-<k>` its rows name. The accepted Evidence forms, stated only here: every Results row names at least one regular file inside that run's folder, as a path relative to the change folder or the repo root (prose, `#anchor` and `:line` around it are ignored); a task's `Evidence` in `tasks.md` names paths that exist and commit shas that resolve (there any 7 to 40 hex characters are a commit id, letters only included; in a Results row an id needs a digit, so prose words are not read as commits), or, when history folding replaced one, whose task's `Commits:` entries all resolve (the `tasks.md` rule; a `Baseline` that does not resolve fails, and history before it is never searched). Any other named path or sha that does not resolve fails too. A run-folder file is required only while its phase is not landed, which holds in the checkout where `verify` and `land` run; for a landed phase, in any checkout, a missing run file never fails, and an archived change is never gated. An earlier failing run stays on disk until the change lands, and the `record.md` entry that reported it points to its folder.
- A verifier finding cites a spec line (example, table row, invariant, Detail block) or a regression: behaviour of a path the phase touched that differs from the merge base with the default branch with no spec line asking for it. The verifier probes those paths even where the spec is silent; a regression fails the `counterexample` row. A concern resting on behaviour the spec does not settle is a `decision` entry for the owner, never an `attempt`, and no code changes until it is answered.
- `Change kind` only distinguishes the two; a `performance claim` is an experiment conclusion that passing tests cannot prove.
