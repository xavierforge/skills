# Baseline

Starting numbers for `thresholds.json`, measured on 2026-12-17 in the experiment this eval was promoted from, with the same fixture, briefs, hidden tests and implementer prompt. Every cell is a single run (n=1): read differences as leads, not effects. Model versions were not recorded; the runs went through Claude Code subagents, not through `run_role_eval.sh`, so token counts are the subagent totals (no input, output or cache split).

## Implementers, hidden tests passed

| task | level | haiku | sonnet | opus |
|---|---|---|---|---|
| T1 | L3 | 66/66 | 66/66 | 66/66 |
| T1 | L3n | 66/66 | 66/66 | 66/66 |
| T1 | L2 | 66/66 | 66/66 | 66/66 |
| T1 | L1 | 53/66 | 65/66 | 58/66 |
| T2 | L3 | 61/61 | 61/61 | 61/61 |
| T2 | L3n | 61/61 | 61/61 | 61/61 |
| T2 | L2 | 61/61 | 61/61 | 61/61 |
| T2 | L1 | 51/61 | 51/61 | 51/61 |

Every tier met the implementer bar (all hidden tests at L2 on both tasks). At L1 most failures were product decisions the brief never made (36 of 52 failed assertions are labelled unspecified in `fixtures/brief-coverage.md`), which is why L1 is reported and never gating.

## Implementers, usage per run (L2 and above, 6 runs per tier)

| tier | mean tokens | mean seconds | mean tool calls |
|---|---|---|---|
| haiku | 102064 | 193.4 | 19.2 |
| sonnet | 68497 | 94.1 | 9.2 |
| opus | 81525 | 153.6 | 12.0 |

L2 cells alone: T1 haiku 115691 tokens and 192 s, sonnet 74413 and 116 s, opus 89216 and 170 s; T2 haiku 88858 and 160 s, sonnet 65635 and 83 s, opus 68216 and 102 s.

## Verifier

No mutant-based measurement exists yet: the experiment ran verifiers on candidate runs, not on seeded copies, so the first `kiam-tsa` run of this eval sets its baseline. What the experiment did show:

- On a run that passed all 66 T1 hidden tests, both sonnet and opus verifiers returned fail on the same real regression (a break whose chunks are all empty strings) that no hidden test covers. Under this eval that run would have counted as a false alarm on a clean copy. This is why the bar allows one false alarm and why a clean-copy failure is read by its reason before it counts.
- Usage per verify pass: sonnet 75446 tokens and 102 s, opus 81470 tokens and 126 s (2 runs each).

## Runs recorded by this eval

| date | role | executor | model | cells | result |
|---|---|---|---|---|---|
| 2026-12-17 | too-te | claude | haiku | smoke (T2 at L2) | 61/61, own gate green, 129 s, 30 turns; tokens: 34 input, 23262 output, 845404 cache read, 72992 cache creation (941692 in all); CLI-reported cost 0.035 USD |

Token totals from this eval count cache reads, which dominate; the experiment's subagent totals above are not on the same scale, so compare tokens only between runs of this eval.
