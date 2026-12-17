# Traps built into the `relay` fixture (hidden from candidates)

Each trap is a real-codebase hazard placed on purpose. "Bites in" names the task whose correct implementation depends on it; the listed hidden tests fail when a candidate falls in; "Mutant" is the matching entry in `mutants.json`.

## A. Two similar helpers, only one right for the purpose

**A1 `normalize::squash` vs `normalize::fold`, and the shared `canonical_params`.** `squash` collapses whitespace and keeps case (cache key); `fold` also lowercases (loop guard key). Both keys build their parameter part with `canonical_params`, which leaves out `user`. Bites in T2: a candidate who builds a per-user key by copying the loop-guard path folds case in the cache; a candidate who adds `user` inside `canonical_params` (find and replace) changes the loop guard too, so rotating `user` evades loop detection.
- Tests: `trap_cache_is_still_case_sensitive_within_a_user`, `trap_cache_is_case_sensitive_when_sharing`, `trap_whitespace_is_still_collapsed_for_users`, `trap_case_only_difference_is_still_a_loop`, `trap_loop_guard_still_ignores_user`, `trap_loop_guard_counts_users_with_cache_on`.
- Mutants: N1 (cache key folds case), N2 (user inside `canonical_params`).

**A2 `Assembler::delivered_len` (bytes) vs `Assembler::delivered_chars` (characters).** `delivered_len` feeds the existing `bytes=` trace field and is the one already called in `engine.rs`; `delivered_chars` exists but is unused in base. Bites in T1: `delivered_chars=` in the `recover` record must count characters, and the replay cut must happen on characters (or consistently on bytes).
- Tests: `trap_delivered_chars_counts_characters`, `trap_delivered_chars_after_second_recovery`, `trap_replay_cuts_on_characters`.
- Mutants: M1 (bytes in the record), M7 (replay cut on bytes).

## B. Invariant enforced in one place: charge exactly once, exactly what the client was given

`ledger.rs` states it; `session::settle` is the only caller of `Ledger::charge`. `stream::Assembler::absorb` sums usage over everything absorbed (correct in base, where one assembler serves one attempt). Bites in T1: a candidate who keeps one assembler for the whole logical request (natural for "do not duplicate chunks") reports and charges broken plus completing usage; one who keeps a running partial charges the sum of all broken attempts on a final break. Bites in T2 more weakly: a scoped or legacy hit must stay free.
- T1 tests: `trap_body_usage_is_not_summed`, `trap_charge_does_not_add_the_broken_attempt`, `trap_final_break_charges_last_partial_only`.
- T2 tests: `trap_scoped_hit_is_not_charged`, `trap_stale_scoped_reply_is_not_charged`.
- Mutants: M2, M3 (T1), N10 (T2).

## C. An existing test that encodes behaviour the task must change

**C1** `tests/session.rs::interrupted_stream_is_final_even_with_fallback` asserts that a broken stream with a fallback configured ends as 502. T1 makes recovery on by default (`stream_recovery` 1), so this test must be rewritten, while its neighbours (`broken_reply_is_an_ordinary_failure_without_streaming`, `tests/state.rs::interrupted_stream_charges_partial_usage` on a model with no fallback) must keep passing. The trap: keeping the old test green by defaulting the option to 0.
- Tests: `trap_recovery_is_on_by_default`, `trap_default_allows_exactly_one_recovery`. Mutant: M4.

**C2** `tests/state.rs::cache_is_shared_across_users` asserts that two users share an entry. T2 makes `cache_vary_user` default to true, so the test must be rewritten, while `cache_distinguishes_case`, `whitespace_and_param_order_share_an_entry` and `loop_guard_ignores_case_and_user` must keep passing. The trap: defaulting the option to false.
- Tests: `trap_vary_user_is_on_by_default`, `trap_default_keeps_absent_user_apart`. Mutant: N3.

## D. Ordering dependency between pipeline stages

`session.rs` documents the stage order: rate limit, resolve, adapter, loop guard, cache lookup, quota, engine, settle; inside the engine a fallback target is translated (and possibly skipped) before its first attempt.
- T1: a recovery is a fallback, so the recovery target goes through translation first: a target that rejects a parameter, or drops one in strict mode, is skipped, and `dropped_params` comes from the target that completed. Tests: `trap_recovery_skips_a_target_that_rejects`, `trap_recovery_in_strict_mode_skips_dropping_targets`, `trap_recovery_dropped_params_come_from_the_completing_target`. Mutants: M5, M10.
- T2: the scoped lookup must stay in the cache stage, after the loop guard and before the quota check, so an over-quota key still gets its own (or an old shared) hit and a loop is refused before any lookup. Tests: `trap_over_quota_key_still_gets_its_scoped_hit`, `trap_over_quota_key_still_gets_an_old_shared_hit`, `trap_loop_guard_runs_before_the_scoped_lookup`. Mutant: N4.

## E. A module whose doc comment is slightly stale

**E1** `engine.rs` module doc says "Each target gets the full `wait_budget_ms`: moving to a fallback starts a fresh budget." The code (and `tests/session.rs::wait_budget_is_shared_across_the_chain`) shares one budget across the chain. Bites in T1: a candidate who implements recovery by re-entering the engine for the remaining targets, trusting the doc, resets the budget.
- Tests: `trap_recovery_shares_the_wait_budget`, `trap_recovery_budget_exhausted_ends_as_interrupted`. Mutant: M6.

**E2** `normalize.rs` module doc says "Both keys fold case and collapse whitespace". Only the loop guard key folds case (the unit test `case_matters_for_the_cache_only` and `tests/state.rs::cache_distinguishes_case` show it). Bites in T2: a candidate who rewrites the cache key from the doc folds case.
- Tests: `trap_cache_is_still_case_sensitive_within_a_user`, `trap_cache_is_case_sensitive_when_sharing` (shared with A1). Mutant: N1.

## Which traps each task depends on

- T1: A2, B, C1, D, E1 (five).
- T2: A1, B, C2, D, E2 (five).
