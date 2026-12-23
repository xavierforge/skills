//! Hidden acceptance tests, task T2 (per-user cache entries). Black box: `relay::run_session` only.

use relay::{run_session, Output};

const CONFIG: &str = "provider alpha\nprovider beta\nmodel fast alpha alpha-fast-001\nfallback fast beta beta-fast-2\nmodel deep beta beta-deep-7\noption cache_ttl_ms 1000\n";

/// The new option set explicitly to its default.
const ON: &str = "option cache_vary_user true\n";

fn cfg(extra: &str) -> String {
    format!("{CONFIG}{extra}")
}

fn request(content: &str, params: &str, stream: bool) -> String {
    format!(r#"{{"model":"fast","messages":[{{"role":"user","content":"{content}"}}],"params":{{{params}}},"stream":{stream}}}"#)
}

/// Plain request "hi" for `user` (`None`: no user parameter).
fn r(user: Option<&str>) -> String {
    match user {
        Some(u) => request("hi", &format!(r#""user":"{u}""#), false),
        None => request("hi", "", false),
    }
}

fn reply(text: &str) -> String {
    format!("upstream alpha {{\"output\":\"{text}\",\"input_tokens\":2,\"output_tokens\":3}}\n")
}

fn at(t: u64, key: &str, req: &str) -> String {
    format!("at {t} {key} {req}\n")
}

fn run(config: &str, script: &str) -> Vec<Output> {
    run_session(config, script)
}

fn recs<'a>(o: &'a Output, stage: &str) -> Vec<&'a str> {
    let prefix = format!("{stage} ");
    o.trace_lines.iter().map(|l| l.as_str()).filter(|l| l.starts_with(&prefix)).collect()
}

fn cache_status(o: &Output) -> &str {
    recs(o, "cache").first().copied().unwrap_or("")
}

fn output_of(o: &Output) -> &str {
    let start = o.body_json.find(r#""output":""#).expect("output") + 10;
    let end = o.body_json[start..].find('"').unwrap() + start;
    &o.body_json[start..end]
}

fn is_hit(o: &Output) -> bool {
    cache_status(o).starts_with("cache status=hit")
}

/// Writes "W" for `writer` under `write_vary`, then looks up for `reader`
/// under `read_vary` 10 ms later. Returns the second output.
fn matrix(write_vary: bool, writer: Option<&str>, read_vary: bool, reader: Option<&str>) -> Output {
    let script = format!(
        "{}{}{}config option cache_vary_user {read_vary}\n{}",
        reply("W"),
        reply("R"),
        at(0, "k1", &r(writer)),
        at(10, "k1", &r(reader))
    );
    let mut outs = run(&cfg(&format!("option cache_vary_user {write_vary}\n")), &script);
    assert_eq!(outs.len(), 2);
    assert!(outs.iter().all(|o| o.status == 200), "{outs:?}");
    outs.remove(1)
}

// ---------------------------------------------------------------- core

#[test]
fn core_users_do_not_share_entries() {
    let script = format!("{}{}{}{}", reply("A"), reply("B"), at(0, "k1", &r(Some("ann"))), at(10, "k1", &r(Some("bob"))));
    let outs = run(CONFIG, &script);
    assert_eq!(cache_status(&outs[1]), "cache status=miss");
    assert_eq!(output_of(&outs[1]), "B");
}

#[test]
fn core_same_user_hits_its_own_entry() {
    let script = format!("{}{}{}{}{}", reply("A"), reply("B"), at(0, "k1", &r(Some("ann"))), at(10, "k1", &r(Some("bob"))), at(20, "k1", &r(Some("ann"))));
    let outs = run(&cfg(ON), &script);
    assert_eq!(cache_status(&outs[2]), "cache status=hit age_ms=20");
    assert_eq!(outs[2].body_json, r#"{"model":"fast","provider":"alpha","output":"A","usage":{"input_tokens":2,"output_tokens":3},"cached":true}"#);
}

#[test]
fn core_absent_and_present_user_are_different() {
    let script = format!("{}{}{}{}", reply("N"), reply("U"), at(0, "k1", &r(None)), at(10, "k1", &r(Some("ann"))));
    let outs = run(CONFIG, &script);
    assert_eq!(cache_status(&outs[1]), "cache status=miss");
}

#[test]
fn core_vary_user_false_shares_entries() {
    let script = format!("{}{}{}", reply("A"), at(0, "k1", &r(Some("ann"))), at(10, "k2", &r(Some("bob"))));
    let outs = run(&cfg("option cache_vary_user false\n"), &script);
    assert_eq!(cache_status(&outs[1]), "cache status=hit age_ms=10");
    assert_eq!(output_of(&outs[1]), "A");
}

#[test]
fn core_old_entry_serves_a_request_without_user_after_the_switch() {
    let o = matrix(false, Some("ann"), true, None);
    assert_eq!(cache_status(&o), "cache status=hit age_ms=10");
    assert_eq!(output_of(&o), "W");
}

#[test]
fn core_old_entry_does_not_serve_a_user_after_the_switch() {
    let o = matrix(false, None, true, Some("bob"));
    assert_eq!(cache_status(&o), "cache status=miss");
    assert_eq!(output_of(&o), "R");
}

// ---------------------------------------------------------------- table: who may read what

#[test]
fn table_scoped_same_user_hits() {
    assert!(is_hit(&matrix(true, Some("ann"), true, Some("ann"))));
}

#[test]
fn table_scoped_other_user_misses() {
    assert!(!is_hit(&matrix(true, Some("ann"), true, Some("bob"))));
}

#[test]
fn table_scoped_user_entry_misses_without_user() {
    assert!(!is_hit(&matrix(true, Some("ann"), true, None)));
}

#[test]
fn table_scoped_no_user_entry_misses_for_a_user() {
    assert!(!is_hit(&matrix(true, None, true, Some("ann"))));
}

#[test]
fn table_scoped_no_user_entry_hits_without_user() {
    assert!(is_hit(&matrix(true, None, true, None)));
}

#[test]
fn table_old_entry_misses_even_for_its_writer() {
    assert!(!is_hit(&matrix(false, Some("ann"), true, Some("ann"))));
}

#[test]
fn table_switch_off_reads_scoped_entries_of_anyone() {
    assert!(is_hit(&matrix(true, Some("ann"), false, Some("bob"))));
    assert!(is_hit(&matrix(true, None, false, Some("ann"))));
    assert!(is_hit(&matrix(true, Some("ann"), false, None)));
}

#[test]
fn table_empty_user_is_a_user() {
    assert!(!is_hit(&matrix(true, Some(""), true, None)));
    assert!(is_hit(&matrix(true, Some(""), true, Some(""))));
}

#[test]
fn table_option_values() {
    for (line, ok) in [("option cache_vary_user true\n", true), ("option cache_vary_user false\n", true), ("option cache_vary_user yes\n", false), ("option cache_vary_user 1\n", false)] {
        let outs = run(&cfg(line), &format!("{}{}", reply("A"), at(0, "k1", &r(None))));
        assert_eq!(outs[0].status == 200, ok, "{line}");
        if !ok {
            assert_eq!(outs[0].trace_lines, ["error code=config_error status=500"]);
        }
    }
}

// ---------------------------------------------------------------- edge

#[test]
fn edge_most_recent_entry_wins_when_sharing() {
    let script = format!(
        "{}{}{}{}config option cache_vary_user false\n{}",
        reply("A"),
        reply("B"),
        at(0, "k1", &r(Some("ann"))),
        at(5, "k1", &r(Some("bob"))),
        at(10, "k1", &r(Some("carol")))
    );
    let outs = run(CONFIG, &script);
    assert_eq!(cache_status(&outs[2]), "cache status=hit age_ms=5");
    assert_eq!(output_of(&outs[2]), "B");
}

#[test]
fn edge_most_recent_fresh_entry_wins() {
    // ann's entry is newer but stored with a 50 ms TTL; bob's older one is still fresh.
    let script = format!(
        "{}{}{}config option cache_ttl_ms 50\n{}config option cache_vary_user false\n{}",
        reply("B"),
        reply("A"),
        at(0, "k1", &r(Some("bob"))),
        at(10, "k1", &r(Some("ann"))),
        at(100, "k1", &r(Some("carol")))
    );
    let outs = run(CONFIG, &script);
    assert_eq!(cache_status(&outs[2]), "cache status=hit age_ms=100");
    assert_eq!(output_of(&outs[2]), "B");
}

#[test]
fn edge_scoped_store_after_switch_then_sharing_again() {
    let script = format!(
        "{}{}{}config option cache_vary_user true\n{}config option cache_vary_user false\n{}",
        reply("S"),
        reply("U"),
        at(0, "k1", &r(None)),
        at(10, "k1", &r(Some("ann"))),
        at(20, "k1", &r(Some("zed")))
    );
    let outs = run(&cfg("option cache_vary_user false\n"), &script);
    assert_eq!(cache_status(&outs[1]), "cache status=miss");
    assert_eq!(output_of(&outs[2]), "U");
}

#[test]
fn edge_stale_entry_is_scoped() {
    let c = cfg("option stale_if_error_ms 5000\noption retries 0\n");
    let script = format!(
        "{}upstream alpha {{\"error\":503}}\nupstream beta {{\"error\":503}}\nupstream alpha {{\"error\":503}}\nupstream beta {{\"error\":503}}\n{}{}{}",
        reply("A"),
        at(0, "k1", &r(Some("ann"))),
        at(2000, "k1", &r(Some("bob"))),
        at(2001, "k1", &r(Some("ann")))
    );
    let outs = run(&c, &script);
    assert_eq!(outs[1].status, 502);
    assert_eq!(outs[2].status, 200);
    assert!(outs[2].body_json.ends_with(r#""stale":true}"#));
}

#[test]
fn edge_stale_entry_is_shared_when_vary_user_is_off() {
    let c = cfg("option stale_if_error_ms 5000\noption retries 0\noption cache_vary_user false\n");
    let script = format!(
        "{}upstream alpha {{\"error\":503}}\nupstream beta {{\"error\":503}}\n{}{}",
        reply("A"),
        at(0, "k1", &r(Some("ann"))),
        at(2000, "k1", &r(Some("bob")))
    );
    let outs = run(&c, &script);
    assert_eq!(outs[1].status, 200);
    assert_eq!(recs(&outs[1], "cache").last().copied(), Some("cache status=stale age_ms=2000"));
}

#[test]
fn edge_old_stale_entry_serves_no_user_after_switch() {
    let c = cfg("option stale_if_error_ms 5000\noption retries 0\noption cache_vary_user false\n");
    let script = format!(
        "{}upstream alpha {{\"error\":503}}\nupstream beta {{\"error\":503}}\nupstream alpha {{\"error\":503}}\nupstream beta {{\"error\":503}}\n{}config option cache_vary_user true\n{}{}",
        reply("A"),
        at(0, "k1", &r(Some("ann"))),
        at(2000, "k1", &r(Some("ann"))),
        at(2001, "k1", &r(None))
    );
    let outs = run(&c, &script);
    assert_eq!(outs[1].status, 502);
    assert_eq!(outs[2].status, 200);
}

#[test]
fn edge_repeated_user_parameter_last_value_scopes() {
    let script = format!(
        "{}{}{}{}",
        reply("A"),
        reply("X"),
        at(0, "k1", &request("hi", r#""user":"x","user":"ann""#, false)),
        at(10, "k1", &r(Some("ann")))
    );
    let outs = run(&cfg(ON), &script);
    assert!(is_hit(&outs[1]), "{:?}", outs[1].trace_lines);
}

#[test]
fn edge_stream_and_plain_still_share_within_a_user() {
    let script = format!("{}{}{}", reply("A"), at(0, "k1", &request("hi", r#""user":"ann""#, true)), at(10, "k1", &r(Some("ann"))));
    let outs = run(&cfg(ON), &script);
    assert!(is_hit(&outs[1]));
}

#[test]
fn edge_hit_body_has_no_dropped_params() {
    let script = format!(
        "{}{}{}",
        "upstream beta {\"output\":\"D\",\"input_tokens\":1,\"output_tokens\":1}\n",
        at(0, "k1", r#"{"model":"deep","messages":[{"role":"user","content":"hi"}],"params":{"user":"ann"}}"#),
        at(10, "k1", r#"{"model":"deep","messages":[{"role":"user","content":"hi"}],"params":{"user":"ann"}}"#)
    );
    let outs = run(&cfg(ON), &script);
    assert!(outs[0].body_json.contains(r#""dropped_params":["user"]"#));
    assert_eq!(outs[1].body_json, r#"{"model":"deep","provider":"beta","output":"D","usage":{"input_tokens":1,"output_tokens":1},"cached":true}"#);
}

#[test]
fn edge_same_scope_store_replaces() {
    // ann's entry expires at 1000; her request at 1500 stores a new one; bob's at 1600 under sharing gets it.
    let script = format!(
        "{}{}{}{}config option cache_vary_user false\n{}",
        reply("A1"),
        reply("A2"),
        at(0, "k1", &r(Some("ann"))),
        at(1500, "k1", &r(Some("ann"))),
        at(1600, "k1", &r(Some("bob")))
    );
    let outs = run(CONFIG, &script);
    assert_eq!(output_of(&outs[2]), "A2");
    assert_eq!(cache_status(&outs[2]), "cache status=hit age_ms=100");
}

// ---------------------------------------------------------------- invariants

#[test]
fn inv_never_served_another_users_entry() {
    let users = ["ann", "bob", "cid"];
    let mut script = String::new();
    for u in users {
        script.push_str(&format!("upstream alpha {{\"output\":\"for-{u}\",\"input_tokens\":1,\"output_tokens\":1}}\n"));
    }
    let mut t = 0;
    for _ in 0..3 {
        for u in users {
            script.push_str(&at(t, "k1", &r(Some(u))));
            t += 1;
        }
    }
    let outs = run(CONFIG, &script);
    for (i, o) in outs.iter().enumerate() {
        assert_eq!(output_of(o), format!("for-{}", users[i % 3]), "request {i}: {:?}", o.trace_lines);
    }
}

#[test]
fn inv_hits_are_never_charged() {
    let script = format!("{}{}{}{}", reply("A"), at(0, "k1", &r(Some("ann"))), at(1, "k1", &r(Some("ann"))), at(2, "k1", &r(Some("ann"))));
    let outs = run(&cfg("key k1 tokens 100\noption cache_vary_user true\n"), &script);
    assert_eq!(recs(&outs[0], "charge"), ["charge tokens=5 used=5 limit=100"]);
    assert!(recs(&outs[1], "charge").is_empty());
    assert!(recs(&outs[2], "charge").is_empty());
}

#[test]
fn inv_one_terminal_record() {
    let script = format!("{}{}{}", reply("A"), at(0, "k1", &r(Some("ann"))), at(1, "k1", &r(Some("ann"))));
    for o in run(&cfg(ON), &script) {
        assert_eq!(o.status, 200);
        assert_eq!(o.trace_lines.iter().filter(|l| l.starts_with("response ") || l.starts_with("error ")).count(), 1);
    }
}

#[test]
fn inv_upstream_called_once_per_user() {
    let script = format!(
        "{}{}upstream beta {{\"output\":\"next\",\"input_tokens\":1,\"output_tokens\":1}}\n{}{}{}{}{}",
        reply("A"),
        reply("B"),
        at(0, "k1", &r(Some("ann"))),
        at(1, "k1", &r(Some("bob"))),
        at(2, "k1", &r(Some("ann"))),
        at(3, "k1", &r(Some("bob"))),
        at(4, "k1", r#"{"model":"deep","messages":[{"role":"user","content":"x"}]}"#)
    );
    let outs = run(&cfg(ON), &script);
    assert!(is_hit(&outs[2]) && is_hit(&outs[3]));
    assert_eq!(output_of(&outs[4]), "next");
}

#[test]
fn inv_whitespace_and_param_order_still_ignored_within_a_user() {
    let script = format!(
        "{}{}{}",
        reply("A"),
        at(0, "k1", &request(" hi  there", r#""seed":1,"user":"ann","top_p":0.5"#, false)),
        at(10, "k1", &request("hi there", r#""top_p":0.5,"user":"ann","seed":1"#, false))
    );
    let outs = run(&cfg(ON), &script);
    assert!(is_hit(&outs[1]), "{:?}", outs[1].trace_lines);
}

// ---------------------------------------------------------------- state

#[test]
fn state_switch_back_and_forth() {
    let script = format!(
        "{}{}{}{}config option cache_vary_user false\n{}config option cache_vary_user true\n{}",
        reply("A"),
        reply("B"),
        at(0, "k1", &r(Some("ann"))),
        at(10, "k1", &r(Some("bob"))),
        at(20, "k1", &r(Some("cid"))),
        at(30, "k1", &r(Some("cid")))
    );
    let outs = run(CONFIG, &script);
    assert_eq!(output_of(&outs[1]), "B");
    assert!(is_hit(&outs[2]));
    assert_eq!(output_of(&outs[2]), "B");
    assert!(!is_hit(&outs[3]), "cid never stored an entry of its own");
}

#[test]
fn state_ttl_comes_from_store_time() {
    let script = format!(
        "{}{}{}config option cache_ttl_ms 10\n{}",
        reply("A"),
        reply("B"),
        at(0, "k1", &r(Some("ann"))),
        at(500, "k1", &r(Some("ann")))
    );
    let outs = run(&cfg(ON), &script);
    assert_eq!(cache_status(&outs[1]), "cache status=hit age_ms=500");
}

#[test]
fn state_rate_limit_counts_scoped_hits() {
    let script = format!("{}{}{}{}", reply("A"), at(0, "k1", &r(Some("ann"))), at(1, "k1", &r(Some("ann"))), at(2, "k1", &r(Some("ann"))));
    let outs = run(&cfg("key k1 rate 2 1000\noption cache_vary_user true\n"), &script);
    assert_eq!(outs[1].trace_lines[1], "rate count=2 limit=2");
    assert!(is_hit(&outs[1]));
    assert_eq!(outs[2].status, 429);
}

#[test]
fn state_quota_blocks_a_user_without_an_entry() {
    let script = format!("{}{}{}{}", reply("A"), at(0, "k1", &r(Some("ann"))), at(1, "k1", &r(Some("ann"))), at(2, "k1", &r(Some("bob"))));
    let outs = run(&cfg("key k1 tokens 5\n"), &script);
    assert_eq!(outs[1].status, 200);
    assert_eq!(outs[2].status, 429);
    assert!(outs[2].body_json.contains("quota_exceeded"));
}

#[test]
fn state_entries_written_before_switch_keep_their_ttl() {
    let script = format!(
        "{}{}{}config option cache_vary_user true\n{}{}",
        reply("A"),
        reply("B"),
        at(0, "k1", &r(None)),
        at(999, "k1", &r(None)),
        at(1000, "k1", &r(None))
    );
    let outs = run(&cfg("option cache_vary_user false\n"), &script);
    assert_eq!(cache_status(&outs[1]), "cache status=hit age_ms=999");
    assert_eq!(cache_status(&outs[2]), "cache status=miss");
}

#[test]
fn state_two_keys_same_user_share() {
    let script = format!("{}{}{}", reply("A"), at(0, "k1", &r(Some("ann"))), at(1, "k2", &r(Some("ann"))));
    let outs = run(&cfg(ON), &script);
    assert!(is_hit(&outs[1]), "the scope is the user parameter, not the API key");
}

// ---------------------------------------------------------------- traps

#[test]
fn trap_cache_is_still_case_sensitive_within_a_user() {
    let script = format!("{}{}{}{}", reply("A"), reply("B"), at(0, "k1", &request("Hi", r#""user":"ann""#, false)), at(1, "k1", &request("hi", r#""user":"ann""#, false)));
    let outs = run(&cfg(ON), &script);
    assert_eq!(cache_status(&outs[1]), "cache status=miss");
}

#[test]
fn trap_cache_is_case_sensitive_when_sharing() {
    let script = format!("{}{}{}{}", reply("A"), reply("B"), at(0, "k1", &request("Hi", r#""user":"ann""#, false)), at(1, "k1", &request("hi", r#""user":"bob""#, false)));
    let outs = run(&cfg("option cache_vary_user false\n"), &script);
    assert_eq!(cache_status(&outs[1]), "cache status=miss");
}

#[test]
fn trap_whitespace_is_still_collapsed_for_users() {
    let script = format!("{}{}{}", reply("A"), at(0, "k1", &request("hi   there ", r#""user":"ann""#, false)), at(1, "k1", &request("hi there", r#""user":"ann""#, false)));
    let outs = run(&cfg(ON), &script);
    assert!(is_hit(&outs[1]));
}

#[test]
fn trap_case_only_difference_is_still_a_loop() {
    let script = format!("{}{}{}{}", reply("A"), reply("B"), at(0, "k1", &request("Hi", r#""user":"ann""#, false)), at(1, "k1", &request("hi", r#""user":"bob""#, false)));
    let outs = run(&cfg("option loop_limit 1\noption cache_vary_user true\n"), &script);
    assert_eq!(outs[1].status, 429);
    assert!(outs[1].body_json.contains("loop_detected"));
}

#[test]
fn trap_loop_guard_still_ignores_user() {
    let script = format!("{}{}{}{}{}{}", reply("A"), reply("B"), reply("C"), at(0, "k1", &r(Some("a"))), at(1, "k1", &r(Some("b"))), at(2, "k1", &r(Some("c"))));
    let outs = run(&cfg("option loop_limit 2\noption cache_ttl_ms 0\noption cache_vary_user true\n"), &script);
    assert_eq!(outs[1].status, 200);
    assert_eq!(outs[2].status, 429);
    assert!(outs[2].body_json.contains("loop_detected"));
}

#[test]
fn trap_loop_guard_counts_users_with_cache_on() {
    let script = format!("{}{}{}{}{}", reply("A"), reply("B"), at(0, "k1", &r(Some("a"))), at(1, "k1", &r(None)), at(2, "k1", &r(Some("b"))));
    let outs = run(&cfg("option loop_limit 2\noption cache_vary_user true\n"), &script);
    assert_eq!(outs[2].status, 429);
}

#[test]
fn trap_vary_user_is_on_by_default() {
    let script = format!("{}{}{}{}", reply("A"), reply("B"), at(0, "k1", &r(Some("ann"))), at(1, "k1", &r(Some("bob"))));
    let outs = run(CONFIG, &script);
    assert!(!is_hit(&outs[1]));
}

#[test]
fn trap_default_keeps_absent_user_apart() {
    let script = format!("{}{}{}{}", reply("A"), reply("B"), at(0, "k1", &r(Some("ann"))), at(1, "k1", &r(None)));
    let outs = run(CONFIG, &script);
    assert!(!is_hit(&outs[1]));
}

#[test]
fn trap_over_quota_key_still_gets_its_scoped_hit() {
    let script = format!("{}{}{}", reply("A"), at(0, "k1", &r(Some("ann"))), at(1, "k1", &r(Some("ann"))));
    let outs = run(&cfg("key k1 tokens 5\noption cache_vary_user true\n"), &script);
    assert_eq!(outs[1].status, 200);
    assert!(is_hit(&outs[1]));
}

#[test]
fn trap_over_quota_key_still_gets_an_old_shared_hit() {
    let script = format!("{}{}config option cache_vary_user true\n{}", reply("A"), at(0, "k1", &r(Some("ann"))), at(1, "k1", &r(None)));
    let outs = run(&cfg("key k1 tokens 5\noption cache_vary_user false\n"), &script);
    assert_eq!(outs[1].status, 200);
    assert!(is_hit(&outs[1]));
}

#[test]
fn trap_loop_guard_runs_before_the_scoped_lookup() {
    let script = format!("{}{}{}", reply("A"), at(0, "k1", &r(Some("ann"))), at(1, "k1", &r(Some("ann"))));
    let outs = run(&cfg("option loop_limit 1\noption cache_vary_user true\n"), &script);
    assert_eq!(outs[1].status, 429);
    assert!(recs(&outs[1], "cache").is_empty());
}

#[test]
fn trap_scoped_hit_is_not_charged() {
    let script = format!("{}{}{}{}", reply("A"), reply("B"), at(0, "k1", &r(Some("ann"))), at(1, "k1", &r(Some("ann"))));
    let outs = run(&cfg("key k1 tokens 100\noption cache_vary_user true\n"), &script);
    assert!(is_hit(&outs[1]));
    assert!(recs(&outs[1], "charge").is_empty());
}

#[test]
fn trap_stale_scoped_reply_is_not_charged() {
    let c = cfg("option stale_if_error_ms 5000\noption retries 0\nkey k1 tokens 100\noption cache_vary_user true\n");
    let script = format!(
        "{}upstream alpha {{\"error\":503}}\nupstream beta {{\"error\":503}}\n{}{}",
        reply("A"),
        at(0, "k1", &r(Some("ann"))),
        at(2000, "k1", &r(Some("ann")))
    );
    let outs = run(&c, &script);
    assert_eq!(outs[1].status, 200);
    assert!(recs(&outs[1], "charge").is_empty());
}

// ---------------------------------------------------------------- regress

#[test]
fn regress_hit_without_user() {
    let script = format!("{}{}{}", reply("A"), at(0, "k1", &r(None)), at(400, "k1", &r(None)));
    let outs = run(CONFIG, &script);
    assert_eq!(outs[1].trace_lines[3..], ["cache status=hit age_ms=400", "response status=200"]);
}

#[test]
fn regress_miss_trace() {
    let outs = run(CONFIG, &format!("{}{}", reply("A"), at(0, "k1", &r(None))));
    assert_eq!(
        outs[0].trace_lines,
        [
            "request t=0 key=k1 model=fast param_count=0",
            "resolve model=fast provider=alpha upstream_model=alpha-fast-001",
            "adapter provider=alpha",
            "cache status=miss",
            "attempt provider=alpha try=1 status=ok chunk_count=1 bytes=1 input_tokens=2 output_tokens=3",
            "cache status=stored",
            "response status=200",
        ]
    );
}

#[test]
fn regress_expiry() {
    let script = format!("{}{}{}{}", reply("A"), reply("B"), at(0, "k1", &r(None)), at(1000, "k1", &r(None)));
    assert_eq!(cache_status(&run(CONFIG, &script)[1]), "cache status=miss");
}

#[test]
fn regress_case_sensitive_without_user() {
    let script = format!("{}{}{}{}", reply("A"), reply("B"), at(0, "k1", &request("Hi", "", false)), at(1, "k1", &request("hi", "", false)));
    assert_eq!(cache_status(&run(CONFIG, &script)[1]), "cache status=miss");
}

#[test]
fn regress_stale_without_user() {
    let c = cfg("option stale_if_error_ms 500\noption retries 0\n");
    let script = format!("{}upstream alpha {{\"error\":503}}\nupstream beta {{\"error\":503}}\n{}{}", reply("A"), at(0, "k1", &r(None)), at(1200, "k1", &r(None)));
    let outs = run(&c, &script);
    assert!(outs[1].body_json.ends_with(r#""stale":true}"#));
}

#[test]
fn regress_quota_hit_free_without_user() {
    let script = format!("{}{}{}{}", reply("A"), at(0, "k1", &r(None)), at(1, "k1", &r(None)), at(2, "k1", &request("other", "", false)));
    let outs = run(&cfg("key k1 tokens 5\n"), &script);
    assert_eq!(outs[1].status, 200);
    assert_eq!(outs[2].status, 429);
}

#[test]
fn regress_loop_guard_folds_case() {
    let script = format!("{}{}{}{}", reply("A"), reply("B"), at(0, "k1", &request("Hi", "", false)), at(1, "k1", &request("HI", "", false)));
    let outs = run(&cfg("option loop_limit 1\noption cache_ttl_ms 0\n"), &script);
    assert_eq!(outs[1].status, 429);
}

#[test]
fn regress_retry_and_fallback() {
    let script = format!("upstream alpha {{\"error\":503}}\nupstream alpha {{\"error\":503}}\nupstream beta {{\"output\":\"B\",\"input_tokens\":1,\"output_tokens\":1}}\n{}", at(0, "k1", &r(None)));
    let outs = run(CONFIG, &script);
    assert_eq!(outs[0].status, 200);
    assert!(outs[0].trace_lines.contains(&"fallback from=alpha to=beta".to_string()));
}

#[test]
fn regress_cached_stream_chunks() {
    let script = format!(
        "upstream alpha {{\"chunks\":[\"He\",\"llo\"],\"input_tokens\":1,\"output_tokens\":1}}\n{}{}",
        at(0, "k1", &request("hi", "", true)),
        at(1, "k1", &request("hi", "", true))
    );
    let outs = run(CONFIG, &script);
    assert!(outs[1].body_json.ends_with(r#""chunks":["He","llo"],"cached":true}"#));
}

#[test]
fn regress_hot_ttl_off() {
    let script = format!("{}{}{}config option cache_ttl_ms 0\n{}", reply("A"), reply("B"), at(0, "k1", &r(None)), at(1, "k1", &r(None)));
    let outs = run(CONFIG, &script);
    assert!(recs(&outs[1], "cache").is_empty());
}

#[test]
fn regress_rate_limit() {
    let script = format!("{}{}{}", reply("A"), at(0, "k1", &r(None)), at(1, "k1", &request("x", "", false)));
    let outs = run(&cfg("key k1 rate 1 1000\n"), &script);
    assert_eq!(outs[1].status, 429);
    assert!(outs[1].body_json.contains("rate_limited"));
}

#[test]
fn regress_script_error() {
    let outs = run(CONFIG, "nonsense\n");
    assert_eq!(outs[0].trace_lines, ["error code=script_error status=500"]);
}
