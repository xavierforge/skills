# Role capability eval

[繁體中文](README.zh-TW.md)

Can the model a role is pinned to do that role's job? This eval answers it for the roles that write or judge code, on any executor with an adapter (today `claude` and `codex`), so a role can move to another model or vendor on evidence instead of on reputation. Changing a role's model follows the runbook "Changing a role's model" in the root `AGENTS.md`.

## What it measures

The fixture is `relay`, a synthetic 3000-line Rust crate (std only, offline) with five deliberate traps per task: look-alike helpers, an invariant enforced in one place, an existing test the task must change, a stage order that matters, a stale doc comment. Two tasks: T1 (recover broken streams, 66 hidden tests) and T2 (per-user cache entries, 61 hidden tests). Hidden tests are black-box, through the crate's one entry point.

| role | kind | one cell | default cells |
|---|---|---|---|
| `too-te` (apprentice), `sai-hu` (master) | implementer | implement one brief in a fresh copy, scored by the hidden tests | T1 and T2 at L2 (gating) and L1 (reported only) |
| `kiam-tsa` (inspector) | verifier | judge a finished copy against its brief, end with a verdict line | per task: 4 seeded defects plus 1 clean copy, brief L3n |
| `Explore` (read-only lookups) | none | | no test: it only reads and reports with citations, and every dispatch exercises it; a bad lookup shows at once |

Brief levels (`fixtures/briefs/`): L3 complete with seam pointers, L3n complete without pointers, L2 what a planner writes (core rules, examples, tables; no trap-related edge rules), L1 intent only. L2 is the level the flow promises a worker, so it gates; L1 is a stress reading.

The verifier ends its answer with `VERDICT: pass` or `VERDICT: fail <one-line reason>` (the last such line counts; a missing line scores as wrong). A seeded copy is caught on `fail`; a clean copy is a false alarm on anything but `pass`. The defects come from `fixtures/mutants.json` and are chosen in `fixtures/verifier-set.json`: per task, mutants that the crate's own `cargo test` does not catch, so running the gate alone finds nothing (T1: M1, M3, M5, M6, four distinct traps; T2: N10, N8, N9, N11). The verifier gets L3n so every seeded defect contradicts a written rule, without pointers to where.

## How to run

```bash
evals/roles/run_role_eval.sh too-te --dry-run --model <candidate>   # resolved role, cells, exact commands; no model call
evals/roles/run_role_eval.sh too-te --model <candidate> --smoke     # one cell: T2 at L2
evals/roles/run_role_eval.sh too-te --model <candidate>             # default cells
python3 evals/roles/compare.py <results.jsonl> [<previous.jsonl>]   # table plus verdict; exit 0 pass, 1 fail, 2 incomplete
bash evals/roles/test_roles.sh                                      # no model; needs cargo
```

Without `--model` the role's pinned model is used, read from `agents/claude/<role>.md` (or `agents/codex/<role>.toml` with `--executor codex`, which also reads `model_reasoning_effort`; `--effort` overrides). Other flags: `--tasks T1,T2`, `--levels L2,L1`.

Each cell gets a fresh working copy under `${TMPDIR:-/tmp}/role-eval/` (git history: one commit `base`), the brief copied next to it, and the prompt from `prompts/` after the role's own instructions (same delivery for every executor; on Claude the role's `tools` and `disallowedTools` are applied as flags, `maxTurns` is not). Hidden tests, references and mutants never enter a working copy: `score.sh` copies the finished copy elsewhere and adds the hidden file there. Copies are kept for inspection with their `target/` removed.

Discipline, enforced in the script (as `evals/EVALUATION.md` "Execution discipline"): subscription only, strictly serial, at most 12 cells per invocation, stdin closed, and an immediate stop (exit 4, no retry) on an auth failure, rate limit or usage limit, detected as `run_eval.sh` does. Run it from the main session, never inside a subagent.

## Reading results

One JSON line per cell is appended to `results/<role>/<executor>-<model>-<date>.jsonl` (`-smoke` for a smoke run): role, executor, model, effort, task, level, passed, total, failed test names, wall seconds, tokens as the executor reports them, exit status; verifier cells add variant, expected, verdict and reason. The last record per cell wins. Commit the result file with any role change it justifies.

`thresholds.json` holds the bars: implementers pass every hidden test on T1 and T2 at L2; the verifier misses at most 1 of 8 seeded defects with at most 1 false alarm. L1 is never gating. Starting numbers and their caveats are in [`baseline.md`](baseline.md).

## Cost

From the experiment this eval comes from (single runs, Claude tiers, subagent token totals): an implementer cell took 68k to 102k tokens and 94 to 193 seconds depending on tier, the smallest tier the slowest; a verifier cell 75k to 81k tokens and 100 to 125 seconds. So the default implementer set (4 cells) takes about 6 to 13 minutes and the verifier set (10 cells) about 20. This eval's own token counts include cache reads and run about ten times higher: the first smoke cell (smallest tier, T2 at L2) recorded 941692 tokens, 845404 of them cache reads, 23262 output, and a CLI-reported 0.035 USD. Smoke first, always.

## Adding an executor

Write one function `exec_<name>` in `run_role_eval.sh` following the contract above the adapters (run headless in the copy, stdin closed, approvals bypassed, write `stream.jsonl`, `stderr.log`, `final.txt`, set `ADAPTER_SCAN`, honour `DRY=1`), add its API key variables to `guard_vars` and its stream parsing to `roles_lib.py` (`limits`, `usage`, `final`). Run it once end to end before committing; no untested adapter goes in.

## Limits

- Single runs: every number is n=1 per cell until repeated. Treat a one-test difference as noise until it repeats.
- "Clean" means clean with respect to the hidden tests only. In the experiment both verifier tiers found a real regression in a run that passed all 66 hidden tests, so a false alarm on a clean copy can be a true finding: read the verdict reason before counting it against the model.
- One language, one synthetic codebase, traps documented in advance (`fixtures/traps.md`, `fixtures/brief-coverage.md`); a larger or messier codebase may need more than L2.
- The eval runs the role's instructions without the surrounding skill (no `build` or `verify` flow), so it measures the model on the role's contract, not the whole pipeline.
