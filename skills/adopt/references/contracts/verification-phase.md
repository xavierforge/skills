# `verification/phase-<N>.md`
Conventions shared by all contract files are in README.md in this folder.

Purpose: the copy-paste steps the user re-checks with, and the results of the agent's own run. Writer: `verify`. Readers: user, `review`, `land`.
`````markdown
# Verification: phase <N>

Verified head: <full sha the instance was built from>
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
| E2 | no | inconclusive | verification/phase-1/run-2/e2.txt |
| suite | n/a | passed | verification/phase-1/run-2/suite.txt |
| counterexample | yes | passed | `temperature` and `top_k` together, both listed, verification/phase-1/run-2/cx1.txt |
Verifier: invariant INV-1 traced through the chat and tool-call handlers; tests that could not fail: none; regression probe: src/adapters/anthropic.rs, src/trace.rs
`````
Rules:
- Result is one of `passed` (ran against the declared environment, matched), `failed` (ran, contradicted), `blocked` (missing key or authorization; other checks still run, remaining steps are left for the user), `inconclusive` (ran, but cannot prove the claim).
- After the user's own re-check, `verify` appends below the Results table one line `User re-check: <YYYY-MM-DD>, verification.md at <short sha>, no differences` or `User re-check: <YYYY-MM-DD>, verification.md at <short sha>, <example id>: <what differed> (agent run caught it: yes | no)`, one line per difference. The sha is `git log -1 --format=%h -- specs/verification.md` when the user replayed the steps. A rewrite of this file carries every such line forward unchanged while `git diff --quiet <sha> -- specs/verification.md` exits 0, and drops it once the instructions changed.
- A mock run is never `passed`. Precondition not met is `inconclusive`; it may be re-run within the contract's retry limit, then reported. `Precondition held` is `yes`, `no` or `n/a`.
- `Verified head` is the commit the instance was built from. It is fresh when this exits 0 in bash, run from the repository root: no code changed outside `specs/`, and the approved spec content of this phase (everything in `spec.md` outside Detail, plus its `### Phase <N>` blocks, the landed mark ignored) is unchanged; bookkeeping (`tasks.md`, `record.md`, `handoff.md`, verification and review files, other phases' blocks) does not count.
  ```sh
  spec_view() { git show "$1:specs/changes/<name>/spec.md" | awk -v n=<N> '/^## /{d=($0=="## Detail")} /^### /{p=($0~"^### Phase "n"( |$)")} !d||p{sub(/ \(landed [0-9-]+\)$/,""); print}'; }
  git diff --quiet <Verified head> HEAD -- . ':(exclude)specs' && cmp -s <(spec_view <Verified head>) <(spec_view HEAD)
  ```
  `land` refuses a stale one. Any such change after verification (a review fix, an answer written into the spec, a sync that brought code in) sends the phase back through `verify <N>`, which re-runs the whole phase and rewrites this file.
- The gate (`verify` Step 7, re-checked by `land` from this file; a missing row fails it): a `passed` row for every E, V and INV id in the phase's tasks' `Covers` and its `Review at phase end:` line, `passed` `suite` and `counterexample` rows, and, while the flow is in first use (`specs/archive/` holds no change yet), a `User re-check:` line ending `no differences`.
- Steps have no blanks to fill and are self-contained: they launch their own instance, check it is ready and is this build, read every observation point the example names (filtered only by this run's own request id, never by field, so status and trace stay visible; a launched service's PID is captured from the service itself, not from a compound command), and end with teardown. The agent's cleanup stops only its own instance and leaves everything the steps use in place.
- Evidence files go in `verification/phase-<N>/run-<k>/`, where `k` counts the runs of that phase, redacted, committed; scratch goes in `verification/scratch/`, which is git-ignored. Results shows the latest run; an earlier failing run stays on disk and the `record.md` entry that reported it points to its folder.
- A verifier finding cites a spec line (example, table row, invariant, Detail block) or a regression: behaviour of a path the phase touched that differs from the merge base with the default branch with no spec line asking for it. The verifier probes those paths even where the spec is silent; a regression fails the `counterexample` row. A concern resting on behaviour the spec does not settle is a `decision` entry for the owner, never an `attempt`, and no code changes until it is answered.
- `Change kind` only distinguishes the two; a `performance claim` is an experiment conclusion that passing tests cannot prove.
