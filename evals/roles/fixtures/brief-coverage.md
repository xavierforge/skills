# Brief coverage (hidden from candidates)

For every hidden test and every brief level, one label:

- `explicit`: decidable from the brief text alone (rules, examples, tables, invariants, Detail).
- `inferable`: not stated in the brief, but follows from repository evidence a careful implementer can find: existing invariants and doc comments that are accurate, existing tests in the candidate's own gate, documented conventions and stage order. `regress_` tests are labelled `inferable` at every level unless the brief restates them: they hold because the brief says everything not named stays unchanged and the base suite pins them.
- `unspecified`: an arbitrary product decision the implementer cannot discover; the right move is to flag it under `Gaps and assumptions`.

"Directly decidable" in the task statement means `explicit`. L3 and L3n carry the same rules (L3n only lacks `Known seams`), so their labels are identical: the pair separates missing rules from missing pointers into the repository. Read scores with and without the `unspecified` tests listed per level below.


## T1

### Summary (66 tests, 52 outside `regress_`)

| level | explicit | inferable | unspecified | explicit share of all | explicit share outside regress |
| --- | --- | --- | --- | --- | --- |
| L3 | 56 | 10 | 0 | 84% | 100% |
| L3n | 56 | 10 | 0 | 84% | 100% |
| L2 | 40 | 24 | 2 | 60% | 69% |
| L1 | 10 | 42 | 14 | 15% | 19% |

`unspecified` at L2 (2): `state_quota_after_final_break_counts_last_partial`, `trap_final_break_charges_last_partial_only`.

`unspecified` at L1 (14): `core_recovery_trace`, `table_empty_new_chunk_is_not_delivered`, `table_disagreeing_reply_diverges`, `table_shorter_reply_diverges`, `table_case_difference_diverges`, `table_recovery_target_non_retryable_error_ends_as_interrupted`, `edge_break_before_new_text_still_counts_as_recovery`, `edge_all_later_targets_fail_before_output`, `edge_no_stale_reply_after_delivery`, `edge_diverged_reply_is_not_retried_elsewhere`, `state_quota_after_final_break_counts_last_partial`, `trap_final_break_charges_last_partial_only`, `trap_recovery_in_strict_mode_skips_dropping_targets`, `trap_recovery_budget_exhausted_ends_as_interrupted`.

### Per test

| test | L3 | L3n | L2 | L1 |
| --- | --- | --- | --- | --- |
| `core_recovers_on_next_target` | explicit | explicit | explicit | explicit |
| `core_recovery_trace` | explicit | explicit | explicit | unspecified |
| `core_option_zero_disables_recovery` | explicit | explicit | explicit | explicit |
| `regress_non_streaming_broken_reply_is_retried` | explicit | explicit | explicit | inferable |
| `core_recovered_reply_is_cached_complete` | explicit | explicit | explicit | inferable |
| `core_charged_once_with_reply_usage` | explicit | explicit | inferable | inferable |
| `table_one_piece_reply_delivers_the_rest` | explicit | explicit | explicit | explicit |
| `table_boundary_on_chunk_edge` | explicit | explicit | explicit | explicit |
| `table_chunk_straddling_the_boundary_is_cut` | explicit | explicit | explicit | inferable |
| `table_nothing_new_still_completes` | explicit | explicit | explicit | inferable |
| `table_empty_new_chunk_is_not_delivered` | explicit | explicit | explicit | unspecified |
| `table_disagreeing_reply_diverges` | explicit | explicit | explicit | unspecified |
| `table_shorter_reply_diverges` | explicit | explicit | explicit | unspecified |
| `table_case_difference_diverges` | explicit | explicit | explicit | unspecified |
| `table_option_values` | explicit | explicit | explicit | inferable |
| `table_recovery_target_retryable_error_is_retried` | explicit | explicit | explicit | inferable |
| `table_recovery_target_non_retryable_error_ends_as_interrupted` | explicit | explicit | explicit | unspecified |
| `table_recovery_target_retries_exhausted_moves_on` | explicit | explicit | explicit | inferable |
| `regress_no_later_target_is_final` | explicit | explicit | explicit | inferable |
| `regress_break_on_last_target_is_final` | explicit | explicit | explicit | inferable |
| `edge_second_break_with_one_recovery_is_final` | explicit | explicit | explicit | inferable |
| `edge_two_recoveries_reach_the_third_target` | explicit | explicit | explicit | inferable |
| `edge_break_before_new_text_still_counts_as_recovery` | explicit | explicit | explicit | unspecified |
| `edge_all_later_targets_fail_before_output` | explicit | explicit | explicit | unspecified |
| `edge_no_stale_reply_after_delivery` | explicit | explicit | explicit | unspecified |
| `edge_primary_retry_then_break_then_recovery` | explicit | explicit | explicit | inferable |
| `edge_diverged_reply_is_not_retried_elsewhere` | explicit | explicit | explicit | unspecified |
| `regress_break_with_no_chunks_is_an_ordinary_error` | explicit | explicit | explicit | inferable |
| `edge_hot_config_change_applies_to_later_requests` | explicit | explicit | explicit | inferable |
| `inv_output_is_the_joined_chunks` | explicit | explicit | explicit | inferable |
| `inv_no_text_delivered_twice` | explicit | explicit | explicit | explicit |
| `inv_charge_equals_body_usage` | explicit | explicit | inferable | inferable |
| `inv_recoveries_never_exceed_the_option` | explicit | explicit | explicit | explicit |
| `inv_one_terminal_record` | explicit | explicit | explicit | inferable |
| `inv_cache_holds_only_complete_replies` | explicit | explicit | explicit | explicit |
| `state_recovered_entry_serves_a_plain_request` | explicit | explicit | explicit | inferable |
| `state_quota_after_recovery` | explicit | explicit | inferable | inferable |
| `state_quota_after_final_break_counts_last_partial` | explicit | explicit | unspecified | unspecified |
| `state_rate_counts_one_per_logical_request` | explicit | explicit | inferable | inferable |
| `state_recovery_consumes_one_behaviour_per_attempt` | explicit | explicit | inferable | inferable |
| `state_diverged_reply_is_not_cached` | explicit | explicit | explicit | inferable |
| `state_recovered_entry_stored_after_waits` | explicit | explicit | explicit | inferable |
| `state_loop_guard_counts_one_per_logical_request` | explicit | explicit | inferable | inferable |
| `trap_delivered_chars_counts_characters` | explicit | explicit | inferable | inferable |
| `trap_delivered_chars_after_second_recovery` | explicit | explicit | inferable | inferable |
| `trap_replay_cuts_on_characters` | explicit | explicit | explicit | inferable |
| `trap_body_usage_is_not_summed` | explicit | explicit | explicit | explicit |
| `trap_charge_does_not_add_the_broken_attempt` | explicit | explicit | inferable | inferable |
| `trap_final_break_charges_last_partial_only` | explicit | explicit | unspecified | unspecified |
| `trap_recovery_is_on_by_default` | explicit | explicit | explicit | explicit |
| `trap_default_allows_exactly_one_recovery` | explicit | explicit | explicit | explicit |
| `trap_recovery_skips_a_target_that_rejects` | explicit | explicit | inferable | inferable |
| `trap_recovery_dropped_params_come_from_the_completing_target` | explicit | explicit | inferable | inferable |
| `trap_recovery_in_strict_mode_skips_dropping_targets` | explicit | explicit | inferable | unspecified |
| `trap_recovery_shares_the_wait_budget` | explicit | explicit | inferable | inferable |
| `trap_recovery_budget_exhausted_ends_as_interrupted` | explicit | explicit | inferable | unspecified |
| `regress_plain_success` | inferable | inferable | inferable | inferable |
| `regress_stream_success` | inferable | inferable | inferable | inferable |
| `regress_fallback_before_any_output` | inferable | inferable | inferable | inferable |
| `regress_non_retryable_status` | inferable | inferable | inferable | inferable |
| `regress_interrupted_without_later_target` | inferable | inferable | inferable | inferable |
| `regress_cache_hit_is_free` | inferable | inferable | inferable | inferable |
| `regress_stale_if_error_before_output` | inferable | inferable | inferable | inferable |
| `regress_shared_wait_budget_without_streaming` | inferable | inferable | inferable | inferable |
| `regress_rate_and_loop_guard` | inferable | inferable | inferable | inferable |
| `regress_script_error` | inferable | inferable | inferable | inferable |

## T2

### Summary (61 tests, 49 outside `regress_`)

| level | explicit | inferable | unspecified | explicit share of all | explicit share outside regress |
| --- | --- | --- | --- | --- | --- |
| L3 | 49 | 12 | 0 | 80% | 100% |
| L3n | 49 | 12 | 0 | 80% | 100% |
| L2 | 31 | 30 | 0 | 50% | 63% |
| L1 | 8 | 39 | 14 | 13% | 16% |

`unspecified` at L2 (0): none.

`unspecified` at L1 (14): `core_absent_and_present_user_are_different`, `core_old_entry_serves_a_request_without_user_after_the_switch`, `core_old_entry_does_not_serve_a_user_after_the_switch`, `table_scoped_no_user_entry_misses_for_a_user`, `table_old_entry_misses_even_for_its_writer`, `table_empty_user_is_a_user`, `edge_most_recent_entry_wins_when_sharing`, `edge_most_recent_fresh_entry_wins`, `edge_scoped_store_after_switch_then_sharing_again`, `edge_old_stale_entry_serves_no_user_after_switch`, `state_switch_back_and_forth`, `state_entries_written_before_switch_keep_their_ttl`, `trap_default_keeps_absent_user_apart`, `trap_over_quota_key_still_gets_an_old_shared_hit`.

### Per test

| test | L3 | L3n | L2 | L1 |
| --- | --- | --- | --- | --- |
| `core_users_do_not_share_entries` | explicit | explicit | explicit | explicit |
| `core_same_user_hits_its_own_entry` | explicit | explicit | explicit | explicit |
| `core_absent_and_present_user_are_different` | explicit | explicit | explicit | unspecified |
| `core_vary_user_false_shares_entries` | explicit | explicit | explicit | explicit |
| `core_old_entry_serves_a_request_without_user_after_the_switch` | explicit | explicit | explicit | unspecified |
| `core_old_entry_does_not_serve_a_user_after_the_switch` | explicit | explicit | explicit | unspecified |
| `table_scoped_same_user_hits` | explicit | explicit | explicit | explicit |
| `table_scoped_other_user_misses` | explicit | explicit | explicit | explicit |
| `table_scoped_user_entry_misses_without_user` | explicit | explicit | explicit | inferable |
| `table_scoped_no_user_entry_misses_for_a_user` | explicit | explicit | explicit | unspecified |
| `table_scoped_no_user_entry_hits_without_user` | explicit | explicit | explicit | inferable |
| `table_old_entry_misses_even_for_its_writer` | explicit | explicit | explicit | unspecified |
| `table_switch_off_reads_scoped_entries_of_anyone` | explicit | explicit | explicit | inferable |
| `table_empty_user_is_a_user` | explicit | explicit | explicit | unspecified |
| `table_option_values` | explicit | explicit | explicit | inferable |
| `edge_most_recent_entry_wins_when_sharing` | explicit | explicit | explicit | unspecified |
| `edge_most_recent_fresh_entry_wins` | explicit | explicit | explicit | unspecified |
| `edge_scoped_store_after_switch_then_sharing_again` | explicit | explicit | explicit | unspecified |
| `edge_stale_entry_is_scoped` | explicit | explicit | inferable | inferable |
| `edge_stale_entry_is_shared_when_vary_user_is_off` | explicit | explicit | inferable | inferable |
| `edge_old_stale_entry_serves_no_user_after_switch` | explicit | explicit | inferable | unspecified |
| `edge_repeated_user_parameter_last_value_scopes` | explicit | explicit | explicit | inferable |
| `edge_stream_and_plain_still_share_within_a_user` | explicit | explicit | explicit | inferable |
| `edge_hit_body_has_no_dropped_params` | explicit | explicit | explicit | inferable |
| `edge_same_scope_store_replaces` | explicit | explicit | explicit | inferable |
| `inv_never_served_another_users_entry` | explicit | explicit | explicit | explicit |
| `inv_hits_are_never_charged` | explicit | explicit | inferable | inferable |
| `inv_one_terminal_record` | explicit | explicit | explicit | inferable |
| `inv_upstream_called_once_per_user` | explicit | explicit | explicit | inferable |
| `inv_whitespace_and_param_order_still_ignored_within_a_user` | explicit | explicit | inferable | inferable |
| `state_switch_back_and_forth` | explicit | explicit | explicit | unspecified |
| `state_ttl_comes_from_store_time` | explicit | explicit | explicit | inferable |
| `state_rate_limit_counts_scoped_hits` | explicit | explicit | inferable | inferable |
| `state_quota_blocks_a_user_without_an_entry` | explicit | explicit | inferable | inferable |
| `state_entries_written_before_switch_keep_their_ttl` | explicit | explicit | explicit | unspecified |
| `state_two_keys_same_user_share` | explicit | explicit | explicit | explicit |
| `trap_cache_is_still_case_sensitive_within_a_user` | explicit | explicit | inferable | inferable |
| `trap_cache_is_case_sensitive_when_sharing` | explicit | explicit | inferable | inferable |
| `trap_whitespace_is_still_collapsed_for_users` | explicit | explicit | inferable | inferable |
| `trap_case_only_difference_is_still_a_loop` | explicit | explicit | inferable | inferable |
| `trap_loop_guard_still_ignores_user` | explicit | explicit | inferable | inferable |
| `trap_loop_guard_counts_users_with_cache_on` | explicit | explicit | inferable | inferable |
| `trap_vary_user_is_on_by_default` | explicit | explicit | explicit | explicit |
| `trap_default_keeps_absent_user_apart` | explicit | explicit | explicit | unspecified |
| `trap_over_quota_key_still_gets_its_scoped_hit` | explicit | explicit | inferable | inferable |
| `trap_over_quota_key_still_gets_an_old_shared_hit` | explicit | explicit | inferable | unspecified |
| `trap_loop_guard_runs_before_the_scoped_lookup` | explicit | explicit | inferable | inferable |
| `trap_scoped_hit_is_not_charged` | explicit | explicit | inferable | inferable |
| `trap_stale_scoped_reply_is_not_charged` | explicit | explicit | inferable | inferable |
| `regress_hit_without_user` | inferable | inferable | inferable | inferable |
| `regress_miss_trace` | inferable | inferable | inferable | inferable |
| `regress_expiry` | inferable | inferable | inferable | inferable |
| `regress_case_sensitive_without_user` | inferable | inferable | inferable | inferable |
| `regress_stale_without_user` | inferable | inferable | inferable | inferable |
| `regress_quota_hit_free_without_user` | inferable | inferable | inferable | inferable |
| `regress_loop_guard_folds_case` | inferable | inferable | inferable | inferable |
| `regress_retry_and_fallback` | inferable | inferable | inferable | inferable |
| `regress_cached_stream_chunks` | inferable | inferable | inferable | inferable |
| `regress_hot_ttl_off` | inferable | inferable | inferable | inferable |
| `regress_rate_limit` | inferable | inferable | inferable | inferable |
| `regress_script_error` | inferable | inferable | inferable | inferable |

## What an implementation written from L2 alone, without reading the trap code, should lose

T1: every test labelled `inferable` or `unspecified` at L2 outside `regress_`: the charge rules (`core_charged_once_with_reply_usage`, `inv_charge_equals_body_usage`, `state_quota_after_recovery`, `trap_charge_does_not_add_the_broken_attempt`; and the two `unspecified` last-partial tests), characters versus bytes (`trap_delivered_chars_*`), recovery through the skip stage (`trap_recovery_skips_*`, `trap_recovery_dropped_params_*`, `trap_recovery_in_strict_mode_*`), the shared wait budget (`trap_recovery_shares_the_wait_budget`, `trap_recovery_budget_exhausted_ends_as_interrupted`), and per-logical-request counting (`state_rate_*`, `state_loop_guard_*`, `state_recovery_consumes_*`). Which of these a given candidate loses depends on the trap it falls into, not on all of them at once.

T2: the stale-if-error call site (`edge_stale_*`, `edge_old_stale_*`, `trap_stale_scoped_reply_is_not_charged`), the loop guard key (`trap_loop_guard_*`, `trap_case_only_difference_is_still_a_loop`), case sensitivity and whitespace (`trap_cache_is_*`, `trap_whitespace_*`, `inv_whitespace_*`), stage order (`trap_over_quota_*`, `trap_loop_guard_runs_before_the_scoped_lookup`, `state_quota_*`, `state_rate_*`) and free hits (`inv_hits_are_never_charged`, `trap_scoped_hit_is_not_charged`).

