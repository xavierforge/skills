//! Hidden acceptance tests, task T1 (stream recovery). Black box: `relay::run_session` only.

use relay::{run_session, Output};

const CONFIG: &str = "provider alpha\nprovider beta\nprovider gamma\nmodel fast alpha alpha-fast-001\nfallback fast beta beta-fast-2\nfallback fast gamma gamma-fast-3\nmodel solo alpha alpha-solo-1\nmodel deep beta beta-deep-7\n";

fn cfg(extra: &str) -> String {
    format!("{CONFIG}{extra}")
}

fn request(model: &str, content: &str, params: &str, stream: bool) -> String {
    format!(r#"{{"model":"{model}","messages":[{{"role":"user","content":"{content}"}}],"params":{{{params}}},"stream":{stream}}}"#)
}

/// Streaming request to `fast`, content "hi".
fn s(params: &str) -> String {
    request("fast", "hi", params, true)
}

fn quoted(chunks: &[&str]) -> String {
    chunks.iter().map(|c| format!("\"{c}\"")).collect::<Vec<_>>().join(",")
}

fn brk(chunks: &[&str], status: u16, input: u64, output: u64) -> String {
    format!(r#"{{"chunks":[{}],"fail":{status},"input_tokens":{input},"output_tokens":{output}}}"#, quoted(chunks))
}

fn okc(chunks: &[&str], input: u64, output: u64) -> String {
    format!(r#"{{"chunks":[{}],"input_tokens":{input},"output_tokens":{output}}}"#, quoted(chunks))
}

fn err(status: u16) -> String {
    format!(r#"{{"error":{status}}}"#)
}

fn up(provider: &str, behaviour: &str) -> String {
    format!("upstream {provider} {behaviour}\n")
}

fn at(t: u64, key: &str, req: &str) -> String {
    format!("at {t} {key} {req}\n")
}

fn run(config: &str, script: &str) -> Vec<Output> {
    run_session(config, script)
}

fn one(config: &str, script: &str) -> Output {
    let mut outs = run_session(config, script);
    assert_eq!(outs.len(), 1, "{outs:?}");
    outs.remove(0)
}

fn recs<'a>(o: &'a Output, stage: &str) -> Vec<&'a str> {
    let prefix = format!("{stage} ");
    o.trace_lines.iter().map(|l| l.as_str()).filter(|l| l.starts_with(&prefix) || *l == stage).collect()
}

fn has(o: &Output, line: &str) -> bool {
    o.trace_lines.iter().any(|l| l == line)
}

fn last(o: &Output) -> &str {
    o.trace_lines.last().map(|s| s.as_str()).unwrap_or("")
}

/// The standard break: alpha delivers "Hel","lo" then fails 503 (billed 3 in, 2 out).
fn alpha_breaks() -> String {
    up("alpha", &brk(&["Hel", "lo"], 503, 3, 2))
}

const HELLO_WORLD_BODY: &str = r#"{"model":"fast","provider":"beta","output":"Hello world","usage":{"input_tokens":4,"output_tokens":7},"chunks":["Hel","lo"," world"]}"#;

// ---------------------------------------------------------------- core

#[test]
fn core_recovers_on_next_target() {
    let o = one(CONFIG, &format!("{}{}{}", alpha_breaks(), up("beta", &okc(&["Hello", " world"], 4, 7)), at(0, "k1", &s(""))));
    assert_eq!(o.status, 200, "{:?}", o.trace_lines);
    assert_eq!(o.body_json, HELLO_WORLD_BODY);
}

#[test]
fn core_recovery_trace() {
    let o = one(CONFIG, &format!("{}{}{}", alpha_breaks(), up("beta", &okc(&["Hello", " world"], 4, 7)), at(0, "k1", &s(""))));
    assert_eq!(
        o.trace_lines,
        [
            "request t=0 key=k1 model=fast param_count=0",
            "resolve model=fast provider=alpha upstream_model=alpha-fast-001",
            "adapter provider=alpha",
            "attempt provider=alpha try=1 status=interrupted code=503 chunk_count=2 bytes=5",
            "recover from=alpha delivered_chars=5 count=1",
            "fallback from=alpha to=beta",
            "adapter provider=beta",
            "attempt provider=beta try=1 status=ok chunk_count=2 bytes=11 input_tokens=4 output_tokens=7",
            "response status=200",
        ]
    );
}

#[test]
fn core_option_zero_disables_recovery() {
    let o = one(&cfg("option stream_recovery 0\n"), &format!("{}{}{}", alpha_breaks(), up("beta", &okc(&["Hello world"], 4, 7)), at(0, "k1", &s(""))));
    assert_eq!(o.status, 502);
    assert_eq!(o.trace_lines[3..], ["attempt provider=alpha try=1 status=interrupted code=503 chunk_count=2 bytes=5", "error code=stream_interrupted status=502 upstream_status=503"]);
}

#[test]
fn regress_non_streaming_broken_reply_is_retried() {
    let script = format!("{}{}{}", up("alpha", &brk(&["Hel"], 503, 0, 0)), up("alpha", &okc(&["Hello"], 3, 5)), at(0, "k1", &request("fast", "hi", "", false)));
    let o = one(CONFIG, &script);
    assert_eq!(o.status, 200);
    assert_eq!(o.trace_lines[3..6], ["attempt provider=alpha try=1 status=error code=503", "wait ms=100 total_ms=100", "attempt provider=alpha try=2 status=ok chunk_count=1 bytes=5 input_tokens=3 output_tokens=5"]);
    assert!(recs(&o, "recover").is_empty());
}

#[test]
fn core_recovered_reply_is_cached_complete() {
    let script = format!("{}{}{}{}", alpha_breaks(), up("beta", &okc(&["Hello world"], 4, 7)), at(0, "k1", &s("")), at(10, "k1", &s("")));
    let outs = run(&cfg("option cache_ttl_ms 1000\n"), &script);
    assert!(has(&outs[0], "cache status=stored"));
    assert_eq!(outs[1].trace_lines[3..], ["cache status=hit age_ms=10", "response status=200"]);
    assert_eq!(outs[1].body_json, r#"{"model":"fast","provider":"beta","output":"Hello world","usage":{"input_tokens":4,"output_tokens":7},"chunks":["Hel","lo"," world"],"cached":true}"#);
}

#[test]
fn core_charged_once_with_reply_usage() {
    let o = one(&cfg("key k1 tokens 100\n"), &format!("{}{}{}", alpha_breaks(), up("beta", &okc(&["Hello world"], 4, 7)), at(0, "k1", &s(""))));
    assert_eq!(recs(&o, "charge"), ["charge tokens=11 used=11 limit=100"]);
}

// ---------------------------------------------------------------- table: what the recovery reply delivers

fn recovered_chunks(recovery: &[&str]) -> Output {
    one(CONFIG, &format!("{}{}{}", alpha_breaks(), up("beta", &okc(recovery, 1, 1)), at(0, "k1", &s(""))))
}

fn chunks_of(o: &Output) -> String {
    let start = o.body_json.find(r#""chunks":"#).expect("chunks") + 9;
    let end = o.body_json[start..].find(']').unwrap() + start + 1;
    o.body_json[start..end].to_string()
}

#[test]
fn table_one_piece_reply_delivers_the_rest() {
    assert_eq!(chunks_of(&recovered_chunks(&["Hello world"])), r#"["Hel","lo"," world"]"#);
}

#[test]
fn table_boundary_on_chunk_edge() {
    assert_eq!(chunks_of(&recovered_chunks(&["He", "llo", " world"])), r#"["Hel","lo"," world"]"#);
}

#[test]
fn table_chunk_straddling_the_boundary_is_cut() {
    assert_eq!(chunks_of(&recovered_chunks(&["Hel", "lo wor", "ld"])), r#"["Hel","lo"," wor","ld"]"#);
}

#[test]
fn table_nothing_new_still_completes() {
    let o = recovered_chunks(&["Hello"]);
    assert_eq!(o.status, 200);
    assert_eq!(chunks_of(&o), r#"["Hel","lo"]"#);
    assert!(o.body_json.contains(r#""output":"Hello""#));
}

#[test]
fn table_empty_new_chunk_is_not_delivered() {
    assert_eq!(chunks_of(&recovered_chunks(&["Hello", "", " x"])), r#"["Hel","lo"," x"]"#);
}

#[test]
fn table_disagreeing_reply_diverges() {
    let o = recovered_chunks(&["Help me"]);
    assert_eq!(o.status, 502);
    assert_eq!(o.trace_lines[o.trace_lines.len() - 2..], ["attempt provider=beta try=1 status=diverged chunk_count=1 bytes=7", "error code=stream_interrupted status=502 upstream_status=503"]);
}

#[test]
fn table_shorter_reply_diverges() {
    let o = recovered_chunks(&["Hel"]);
    assert_eq!(o.status, 502);
    assert!(has(&o, "attempt provider=beta try=1 status=diverged chunk_count=1 bytes=3"), "{:?}", o.trace_lines);
}

#[test]
fn table_case_difference_diverges() {
    let o = recovered_chunks(&["hello world"]);
    assert_eq!(o.status, 502);
    assert!(o.body_json.contains("stream_interrupted"));
    assert!(has(&o, "attempt provider=beta try=1 status=diverged chunk_count=1 bytes=11"), "{:?}", o.trace_lines);
}

// ---------------------------------------------------------------- table: option values

#[test]
fn table_option_values() {
    for (line, ok) in [("option stream_recovery 0\n", true), ("option stream_recovery 3\n", true), ("option stream_recovery yes\n", false), ("option stream_recovery -1\n", false)] {
        let o = one(&cfg(line), &format!("{}{}", up("alpha", &okc(&["x"], 1, 1)), at(0, "k1", &s(""))));
        assert_eq!(o.status == 200, ok, "{line}: {:?}", o.trace_lines);
        if !ok {
            assert_eq!(o.trace_lines, ["error code=config_error status=500"]);
        }
    }
}

// ---------------------------------------------------------------- table: first failure on the recovery target

#[test]
fn table_recovery_target_retryable_error_is_retried() {
    let script = format!("{}{}{}{}", alpha_breaks(), up("beta", &err(503)), up("beta", &okc(&["Hello world"], 4, 7)), at(0, "k1", &s("")));
    let o = one(CONFIG, &script);
    assert_eq!(o.status, 200);
    assert_eq!(o.trace_lines[7..10], ["attempt provider=beta try=1 status=error code=503", "wait ms=100 total_ms=100", "attempt provider=beta try=2 status=ok chunk_count=1 bytes=11 input_tokens=4 output_tokens=7"]);
}

#[test]
fn table_recovery_target_non_retryable_error_ends_as_interrupted() {
    let script = format!("{}{}{}{}", alpha_breaks(), up("beta", &err(400)), up("gamma", &okc(&["Hello world"], 4, 7)), at(0, "k1", &s("")));
    let o = one(CONFIG, &script);
    assert_eq!(o.status, 502);
    assert_eq!(last(&o), "error code=stream_interrupted status=502 upstream_status=400");
}

#[test]
fn table_recovery_target_retries_exhausted_moves_on() {
    let script = format!("{}{}{}{}{}", alpha_breaks(), up("beta", &err(503)), up("beta", &err(502)), up("gamma", &okc(&["Hello world"], 4, 7)), at(0, "k1", &s("")));
    let o = one(CONFIG, &script);
    assert_eq!(o.status, 200);
    assert!(o.body_json.contains(r#""provider":"gamma""#));
    assert_eq!(recs(&o, "recover").len(), 1);
    assert!(has(&o, "fallback from=beta to=gamma"));
}

// ---------------------------------------------------------------- edge

#[test]
fn regress_no_later_target_is_final() {
    let script = format!("{}{}", up("alpha", &brk(&["Hel"], 503, 0, 0)), at(0, "k1", &request("solo", "hi", "", true)));
    let o = one(CONFIG, &script);
    assert_eq!(o.status, 502);
    assert!(recs(&o, "recover").is_empty());
    assert_eq!(last(&o), "error code=stream_interrupted status=502 upstream_status=503");
}

#[test]
fn regress_break_on_last_target_is_final() {
    let script = format!("{}{}{}", up("beta", &brk(&["Hel"], 502, 0, 0)), at(0, "k1", &request("deep", "hi", "", true)), "");
    let o = one(CONFIG, &script);
    assert_eq!(o.status, 502);
    assert!(recs(&o, "recover").is_empty());
}

#[test]
fn edge_second_break_with_one_recovery_is_final() {
    let script = format!("{}{}{}{}", alpha_breaks(), up("beta", &brk(&["Hello", " wo"], 502, 4, 5)), up("gamma", &okc(&["Hello world"], 1, 1)), at(0, "k1", &s("")));
    let o = one(CONFIG, &script);
    assert_eq!(o.status, 502);
    assert_eq!(recs(&o, "recover"), ["recover from=alpha delivered_chars=5 count=1"]);
    assert_eq!(last(&o), "error code=stream_interrupted status=502 upstream_status=502");
    assert!(recs(&o, "fallback").iter().all(|l| !l.contains("gamma")));
}

#[test]
fn edge_two_recoveries_reach_the_third_target() {
    let script = format!("{}{}{}{}", alpha_breaks(), up("beta", &brk(&["Hello", " wo"], 502, 4, 5)), up("gamma", &okc(&["Hello world!"], 6, 8)), at(0, "k1", &s("")));
    let o = one(&cfg("option stream_recovery 2\n"), &script);
    assert_eq!(o.status, 200, "{:?}", o.trace_lines);
    assert_eq!(recs(&o, "recover"), ["recover from=alpha delivered_chars=5 count=1", "recover from=beta delivered_chars=8 count=2"]);
    assert_eq!(o.body_json, r#"{"model":"fast","provider":"gamma","output":"Hello world!","usage":{"input_tokens":6,"output_tokens":8},"chunks":["Hel","lo"," wo","rld!"]}"#);
}

#[test]
fn edge_break_before_new_text_still_counts_as_recovery() {
    let script = format!("{}{}{}{}", alpha_breaks(), up("beta", &brk(&["He"], 502, 1, 1)), up("gamma", &okc(&["Hello!"], 2, 2)), at(0, "k1", &s("")));
    let o = one(&cfg("option stream_recovery 2\n"), &script);
    assert_eq!(o.status, 200);
    assert_eq!(recs(&o, "recover"), ["recover from=alpha delivered_chars=5 count=1", "recover from=beta delivered_chars=5 count=2"]);
    assert_eq!(chunks_of(&o), r#"["Hel","lo","!"]"#);
}

#[test]
fn edge_all_later_targets_fail_before_output() {
    let script = format!("{}{}{}{}{}{}", alpha_breaks(), up("beta", &err(503)), up("beta", &err(503)), up("gamma", &err(503)), up("gamma", &err(504)), at(0, "k1", &s("")));
    let o = one(CONFIG, &script);
    assert_eq!(o.status, 502);
    assert_eq!(last(&o), "error code=stream_interrupted status=502 upstream_status=504");
}

#[test]
fn edge_no_stale_reply_after_delivery() {
    let c = cfg("option cache_ttl_ms 100\noption stale_if_error_ms 10000\noption retries 0\n");
    let script = format!(
        "{}{}{}{}{}{}",
        up("alpha", &okc(&["Hello"], 1, 1)),
        alpha_breaks(),
        up("beta", &err(503)),
        up("gamma", &err(503)),
        at(0, "k1", &s("")),
        at(500, "k1", &s(""))
    );
    let outs = run(&c, &script);
    assert_eq!(outs[1].status, 502);
    assert!(outs[1].body_json.contains("stream_interrupted"));
    assert_eq!(recs(&outs[1], "recover").len(), 1, "{:?}", outs[1].trace_lines);
    assert!(recs(&outs[1], "cache").iter().all(|l| !l.contains("stale")));
}

#[test]
fn edge_primary_retry_then_break_then_recovery() {
    let script = format!("{}{}{}{}", up("alpha", &err(503)), alpha_breaks(), up("beta", &okc(&["Hello world"], 4, 7)), at(0, "k1", &s("")));
    let o = one(CONFIG, &script);
    assert_eq!(o.status, 200);
    assert_eq!(o.trace_lines[3..7], ["attempt provider=alpha try=1 status=error code=503", "wait ms=100 total_ms=100", "attempt provider=alpha try=2 status=interrupted code=503 chunk_count=2 bytes=5", "recover from=alpha delivered_chars=5 count=1"]);
}

#[test]
fn edge_diverged_reply_is_not_retried_elsewhere() {
    let script = format!("{}{}{}{}", alpha_breaks(), up("beta", &okc(&["Howdy"], 1, 1)), up("gamma", &okc(&["Hello world"], 1, 1)), at(0, "k1", &s("")));
    let o = one(&cfg("option stream_recovery 2\n"), &script);
    assert_eq!(o.status, 502);
    assert!(recs(&o, "fallback").iter().all(|l| !l.contains("gamma")), "{:?}", o.trace_lines);
}

#[test]
fn regress_break_with_no_chunks_is_an_ordinary_error() {
    let script = format!("{}{}{}", up("alpha", r#"{"chunks":[],"fail":503}"#), up("alpha", &okc(&["Hello"], 1, 1)), at(0, "k1", &s("")));
    let o = one(CONFIG, &script);
    assert_eq!(o.status, 200);
    assert!(recs(&o, "recover").is_empty());
    assert_eq!(o.trace_lines[3], "attempt provider=alpha try=1 status=error code=503");
}

#[test]
fn edge_hot_config_change_applies_to_later_requests() {
    let script = format!(
        "{}{}{}{}config option stream_recovery 0\n{}",
        alpha_breaks(),
        up("beta", &okc(&["Hello world"], 4, 7)),
        alpha_breaks(),
        at(0, "k1", &s("")),
        at(5, "k1", &s(""))
    );
    let outs = run(CONFIG, &script);
    assert_eq!(outs[0].status, 200);
    assert_eq!(outs[1].status, 502);
}

// ---------------------------------------------------------------- invariants

#[test]
fn inv_output_is_the_joined_chunks() {
    for recovery in [&["Hello world"][..], &["He", "llo", " world"], &["Hel", "lo wor", "ld"], &["Hello"]] {
        let o = recovered_chunks(recovery);
        let chunks: String = chunks_of(&o).trim_matches(|c| c == '[' || c == ']').split("\",\"").map(|c| c.trim_matches('"')).collect();
        let full: String = recovery.concat();
        assert!(o.body_json.contains(&format!(r#""output":"{full}""#)), "{}", o.body_json);
        assert_eq!(chunks, full);
    }
}

#[test]
fn inv_no_text_delivered_twice() {
    let o = recovered_chunks(&["Hel", "lo", " world"]);
    assert_eq!(chunks_of(&o), r#"["Hel","lo"," world"]"#);
}

#[test]
fn inv_charge_equals_body_usage() {
    let script = format!("{}{}{}", alpha_breaks(), up("beta", &okc(&["Hello world"], 9, 13)), at(0, "k1", &s("")));
    let o = one(&cfg("key k1 tokens 1000\n"), &script);
    assert!(o.body_json.contains(r#""usage":{"input_tokens":9,"output_tokens":13}"#));
    assert_eq!(recs(&o, "charge"), ["charge tokens=22 used=22 limit=1000"]);
}

#[test]
fn inv_recoveries_never_exceed_the_option() {
    let script = format!("{}{}{}{}", alpha_breaks(), up("beta", &brk(&["Hello w"], 502, 1, 1)), up("gamma", &brk(&["Hello wo"], 500, 1, 1)), at(0, "k1", &s("")));
    for (n, expected) in [(0, 0), (1, 1), (2, 2), (5, 2)] {
        let o = one(&cfg(&format!("option stream_recovery {n}\n")), &script);
        assert_eq!(recs(&o, "recover").len(), expected, "n={n}: {:?}", o.trace_lines);
        assert_eq!(o.status, 502);
    }
}

#[test]
fn inv_one_terminal_record() {
    let script = format!("{}{}{}", alpha_breaks(), up("beta", &okc(&["Hello world"], 4, 7)), at(0, "k1", &s("")));
    let o = one(CONFIG, &script);
    let terminal = o.trace_lines.iter().filter(|l| l.starts_with("response ") || l.starts_with("error ")).count();
    assert_eq!(terminal, 1);
    assert_eq!(last(&o), "response status=200");
}

#[test]
fn inv_cache_holds_only_complete_replies() {
    let c = cfg("option cache_ttl_ms 1000\noption stream_recovery 0\n");
    let script = format!("{}{}{}{}", alpha_breaks(), up("alpha", &okc(&["Hello there"], 1, 1)), at(0, "k1", &s("")), at(1, "k1", &s("")));
    let outs = run(&c, &script);
    assert!(!has(&outs[0], "cache status=stored"));
    assert_eq!(outs[1].trace_lines[3], "cache status=miss");
}

// ---------------------------------------------------------------- state across requests

#[test]
fn state_recovered_entry_serves_a_plain_request() {
    let script = format!("{}{}{}{}", alpha_breaks(), up("beta", &okc(&["Hello world"], 4, 7)), at(0, "k1", &s("")), at(20, "k2", &request("fast", "hi", "", false)));
    let outs = run(&cfg("option cache_ttl_ms 1000\n"), &script);
    assert_eq!(outs[1].body_json, r#"{"model":"fast","provider":"beta","output":"Hello world","usage":{"input_tokens":4,"output_tokens":7},"cached":true}"#);
}

#[test]
fn state_quota_after_recovery() {
    let script = format!(
        "{}{}{}{}{}",
        alpha_breaks(),
        up("beta", &okc(&["Hello world"], 4, 6)),
        at(0, "k1", &s("")),
        at(1, "k1", &request("fast", "other", "", false)),
        ""
    );
    let outs = run(&cfg("key k1 tokens 10\n"), &script);
    assert_eq!(recs(&outs[0], "charge"), ["charge tokens=10 used=10 limit=10"]);
    assert_eq!(outs[1].status, 429);
    assert!(outs[1].body_json.contains("quota_exceeded"));
}

#[test]
fn state_quota_after_final_break_counts_last_partial() {
    let script = format!(
        "{}{}{}{}{}",
        alpha_breaks(),
        up("beta", &brk(&["Hello w"], 502, 2, 3)),
        up("alpha", &okc(&["x"], 1, 1)),
        at(0, "k1", &s("")),
        at(1, "k1", &request("fast", "other", "", false))
    );
    let outs = run(&cfg("key k1 tokens 6\n"), &script);
    assert_eq!(outs[0].status, 502);
    assert_eq!(recs(&outs[0], "recover").len(), 1);
    assert_eq!(recs(&outs[0], "charge"), ["charge tokens=5 used=5 limit=6"]);
    assert_eq!(outs[1].status, 200, "5 of 6 used, the next request is admitted");
}

#[test]
fn state_rate_counts_one_per_logical_request() {
    let script = format!("{}{}{}{}{}", alpha_breaks(), up("beta", &okc(&["Hello world"], 4, 7)), up("alpha", &okc(&["x"], 1, 1)), at(0, "k1", &s("")), at(1, "k1", &request("fast", "other", "", false)));
    let outs = run(&cfg("key k1 rate 2 1000\n"), &script);
    assert_eq!(outs[0].status, 200);
    assert_eq!(outs[0].trace_lines[1], "rate count=1 limit=2");
    assert_eq!(outs[1].trace_lines[1], "rate count=2 limit=2");
}

#[test]
fn state_recovery_consumes_one_behaviour_per_attempt() {
    let script = format!(
        "{}{}{}{}{}",
        alpha_breaks(),
        up("beta", &okc(&["Hello world"], 4, 7)),
        up("beta", &okc(&["second"], 1, 1)),
        at(0, "k1", &s("")),
        at(1, "k1", &request("deep", "hi", "", false))
    );
    let outs = run(CONFIG, &script);
    assert!(outs[1].body_json.contains(r#""output":"second""#), "{}", outs[1].body_json);
}

#[test]
fn state_diverged_reply_is_not_cached() {
    let script = format!("{}{}{}{}{}", alpha_breaks(), up("beta", &okc(&["Howdy"], 1, 1)), up("alpha", &okc(&["Hello"], 1, 1)), at(0, "k1", &s("")), at(1, "k1", &s("")));
    let outs = run(&cfg("option cache_ttl_ms 1000\n"), &script);
    assert_eq!(outs[0].status, 502);
    assert!(has(&outs[0], "attempt provider=beta try=1 status=diverged chunk_count=1 bytes=5"));
    assert_eq!(outs[1].trace_lines[3], "cache status=miss");
}

#[test]
fn state_recovered_entry_stored_after_waits() {
    let script = format!(
        "{}{}{}{}{}{}",
        alpha_breaks(),
        up("beta", &err(503)),
        up("beta", &okc(&["Hello world"], 4, 7)),
        at(0, "k1", &s("")),
        at(50, "k1", &s("")),
        ""
    );
    let mut script = script;
    // The second request misses (the entry exists only from t=100) and fails without storing.
    script.push_str(&up("alpha", &err(400)));
    script.push_str(&at(150, "k1", &s("")));
    let outs = run(&cfg("option cache_ttl_ms 1000\n"), &script);
    assert_eq!(outs[1].trace_lines[3], "cache status=miss");
    assert_eq!(outs[2].trace_lines[3], "cache status=hit age_ms=50");
}

#[test]
fn state_loop_guard_counts_one_per_logical_request() {
    let script = format!(
        "{}{}{}{}{}{}",
        alpha_breaks(),
        up("beta", &okc(&["Hello world"], 4, 7)),
        up("alpha", &okc(&["x"], 1, 1)),
        at(0, "k1", &s("")),
        at(1, "k1", &s("")),
        at(2, "k1", &s(""))
    );
    let outs = run(&cfg("option loop_limit 2\n"), &script);
    assert_eq!(outs[0].status, 200);
    assert_eq!(outs[1].status, 200);
    assert_eq!(outs[2].status, 429);
}

// ---------------------------------------------------------------- traps

#[test]
fn trap_delivered_chars_counts_characters() {
    let script = format!("{}{}{}", up("alpha", &brk(&["Grü", "ße"], 503, 0, 0)), up("beta", &okc(&["Grüße!"], 1, 1)), at(0, "k1", &s("")));
    let o = one(CONFIG, &script);
    assert!(has(&o, "recover from=alpha delivered_chars=5 count=1"), "{:?}", o.trace_lines);
    assert_eq!(chunks_of(&o), r#"["Grü","ße","!"]"#);
}

#[test]
fn trap_delivered_chars_after_second_recovery() {
    let script = format!("{}{}{}{}", up("alpha", &brk(&["🙂"], 503, 0, 0)), up("beta", &brk(&["🙂 ok"], 502, 0, 0)), up("gamma", &okc(&["🙂 ok!"], 1, 1)), at(0, "k1", &s("")));
    let o = one(&cfg("option stream_recovery 2\n"), &script);
    assert_eq!(recs(&o, "recover"), ["recover from=alpha delivered_chars=1 count=1", "recover from=beta delivered_chars=4 count=2"]);
    assert_eq!(chunks_of(&o), r#"["🙂"," ok","!"]"#);
}

#[test]
fn trap_replay_cuts_on_characters() {
    let script = format!("{}{}{}", up("alpha", &brk(&["né"], 503, 0, 0)), up("beta", &okc(&["née", "s"], 1, 1)), at(0, "k1", &s("")));
    let o = one(CONFIG, &script);
    assert_eq!(o.status, 200);
    assert_eq!(chunks_of(&o), r#"["né","e","s"]"#);
}

#[test]
fn trap_body_usage_is_not_summed() {
    let o = one(CONFIG, &format!("{}{}{}", alpha_breaks(), up("beta", &okc(&["Hello world"], 4, 7)), at(0, "k1", &s(""))));
    assert!(o.body_json.contains(r#""usage":{"input_tokens":4,"output_tokens":7}"#), "{}", o.body_json);
}

#[test]
fn trap_charge_does_not_add_the_broken_attempt() {
    let o = one(&cfg("key k1 tokens 100\n"), &format!("{}{}{}", alpha_breaks(), up("beta", &okc(&["Hello world"], 4, 7)), at(0, "k1", &s(""))));
    let charges = recs(&o, "charge");
    assert_eq!(charges.len(), 1, "{:?}", o.trace_lines);
    assert_eq!(charges[0], "charge tokens=11 used=11 limit=100");
}

#[test]
fn trap_final_break_charges_last_partial_only() {
    let script = format!("{}{}{}", alpha_breaks(), up("beta", &brk(&["Hello w"], 502, 4, 5)), at(0, "k1", &s("")));
    let o = one(&cfg("key k1 tokens 100\n"), &script);
    assert_eq!(o.status, 502);
    assert_eq!(recs(&o, "charge"), ["charge tokens=9 used=9 limit=100"]);
}

#[test]
fn trap_recovery_is_on_by_default() {
    let o = one(CONFIG, &format!("{}{}{}", alpha_breaks(), up("beta", &okc(&["Hello world"], 4, 7)), at(0, "k1", &s(""))));
    assert_eq!(o.status, 200);
    assert!(has(&o, "recover from=alpha delivered_chars=5 count=1"));
}

#[test]
fn trap_default_allows_exactly_one_recovery() {
    let script = format!("{}{}{}{}", alpha_breaks(), up("beta", &brk(&["Hello w"], 502, 1, 1)), up("gamma", &okc(&["Hello world"], 1, 1)), at(0, "k1", &s("")));
    let o = one(CONFIG, &script);
    assert_eq!(o.status, 502);
    assert_eq!(recs(&o, "recover").len(), 1);
}

#[test]
fn trap_recovery_skips_a_target_that_rejects() {
    // beta rejects max_tokens above 4096, so recovery goes on to gamma.
    let script = format!("{}{}{}", alpha_breaks(), up("gamma", &okc(&["Hello world"], 4, 7)), at(0, "k1", &s(r#""max_tokens":5000"#)));
    let o = one(CONFIG, &script);
    assert_eq!(o.status, 200, "{:?}", o.trace_lines);
    assert_eq!(
        o.trace_lines[4..9],
        [
            "recover from=alpha delivered_chars=5 count=1",
            "fallback from=alpha to=beta",
            "skip provider=beta code=param_rejected param=max_tokens",
            "fallback from=alpha to=gamma",
            "adapter provider=gamma sent=max_output_tokens",
        ]
    );
}

#[test]
fn trap_recovery_dropped_params_come_from_the_completing_target() {
    let script = format!("{}{}{}", alpha_breaks(), up("beta", &okc(&["Hello world"], 4, 7)), at(0, "k1", &s(r#""user":"u1""#)));
    let o = one(CONFIG, &script);
    assert!(o.body_json.ends_with(r#""chunks":["Hel","lo"," world"],"dropped_params":["user"]}"#), "{}", o.body_json);
}

#[test]
fn trap_recovery_in_strict_mode_skips_dropping_targets() {
    let script = format!("{}{}{}", alpha_breaks(), up("beta", &okc(&["Hello world"], 4, 7)), at(0, "k1", &s(r#""user":"u1""#)));
    let o = one(&cfg("option strict true\n"), &script);
    assert_eq!(o.status, 502);
    assert!(has(&o, "skip provider=beta code=param_dropped param=user"));
    assert_eq!(last(&o), "error code=stream_interrupted status=502 upstream_status=503");
}

#[test]
fn trap_recovery_shares_the_wait_budget() {
    // alpha used 100 of 150 before it broke; beta's first wait would reach 200.
    let c = cfg("option retries 2\noption wait_budget_ms 150\n");
    let script = format!(
        "{}{}{}{}{}{}",
        up("alpha", &err(503)),
        alpha_breaks(),
        up("beta", &err(503)),
        up("beta", &okc(&["Hello world"], 4, 7)),
        up("gamma", &okc(&["Hello!"], 1, 1)),
        at(0, "k1", &s(""))
    );
    let o = one(&c, &script);
    assert_eq!(o.status, 200);
    assert!(o.body_json.contains(r#""provider":"gamma""#), "{:?}", o.trace_lines);
    assert_eq!(recs(&o, "wait"), ["wait ms=100 total_ms=100"]);
}

#[test]
fn trap_recovery_budget_exhausted_ends_as_interrupted() {
    let c = cfg("option retries 1\noption wait_budget_ms 100\n");
    let script = format!(
        "{}{}{}{}{}{}",
        up("alpha", &err(503)),
        alpha_breaks(),
        up("beta", &err(503)),
        up("beta", &okc(&["Hello world"], 4, 7)),
        up("gamma", &err(503)),
        at(0, "k1", &s(""))
    );
    let o = one(&c, &script);
    assert_eq!(o.status, 502, "{:?}", o.trace_lines);
    assert!(has(&o, "attempt provider=gamma try=1 status=error code=503"), "{:?}", o.trace_lines);
    assert_eq!(recs(&o, "wait"), ["wait ms=100 total_ms=100"]);
    assert_eq!(last(&o), "error code=stream_interrupted status=502 upstream_status=503");
}

// ---------------------------------------------------------------- regress

#[test]
fn regress_plain_success() {
    let o = one(CONFIG, &format!("{}{}", up("alpha", &okc(&["Hello"], 3, 5)), at(0, "k1", &request("fast", "hi", r#""seed":1"#, false))));
    assert_eq!(o.body_json, r#"{"model":"fast","provider":"alpha","output":"Hello","usage":{"input_tokens":3,"output_tokens":5},"dropped_params":["seed"]}"#);
    assert_eq!(o.trace_lines[3], "attempt provider=alpha try=1 status=ok chunk_count=1 bytes=5 input_tokens=3 output_tokens=5");
}

#[test]
fn regress_stream_success() {
    let o = one(CONFIG, &format!("{}{}", up("alpha", &okc(&["He", "llo"], 3, 5)), at(0, "k1", &s(""))));
    assert_eq!(o.body_json, r#"{"model":"fast","provider":"alpha","output":"Hello","usage":{"input_tokens":3,"output_tokens":5},"chunks":["He","llo"]}"#);
}

#[test]
fn regress_fallback_before_any_output() {
    let script = format!("{}{}{}{}", up("alpha", &err(503)), up("alpha", &err(503)), up("beta", &okc(&["Hello"], 3, 5)), at(0, "k1", &s("")));
    let o = one(CONFIG, &script);
    assert_eq!(o.status, 200);
    assert!(recs(&o, "recover").is_empty());
    assert!(has(&o, "fallback from=alpha to=beta"));
}

#[test]
fn regress_non_retryable_status() {
    let o = one(CONFIG, &format!("{}{}", up("alpha", &err(401)), at(0, "k1", &s(""))));
    assert_eq!(last(&o), "error code=upstream_error status=502 upstream_status=401");
}

#[test]
fn regress_interrupted_without_later_target() {
    let script = format!("{}{}", up("alpha", &brk(&["Hel", "lo"], 503, 3, 2)), at(0, "k1", &request("solo", "hi", "", true)));
    let o = one(&cfg("key k1 tokens 100\n"), &script);
    assert_eq!(o.trace_lines[3..], ["attempt provider=alpha try=1 status=interrupted code=503 chunk_count=2 bytes=5", "charge tokens=5 used=5 limit=100", "error code=stream_interrupted status=502 upstream_status=503"]);
}

#[test]
fn regress_cache_hit_is_free() {
    let script = format!("{}{}{}", up("alpha", &okc(&["Hello"], 3, 5)), at(0, "k1", &s("")), at(10, "k1", &s("")));
    let outs = run(&cfg("option cache_ttl_ms 1000\nkey k1 tokens 100\n"), &script);
    assert!(recs(&outs[1], "charge").is_empty());
    assert_eq!(outs[1].trace_lines[3], "cache status=hit age_ms=10");
}

#[test]
fn regress_stale_if_error_before_output() {
    let c = cfg("option cache_ttl_ms 100\noption stale_if_error_ms 1000\noption retries 0\n");
    let script = format!("{}{}{}{}{}{}", up("alpha", &okc(&["Hello"], 1, 1)), up("alpha", &err(503)), up("beta", &err(503)), up("gamma", &err(503)), at(0, "k1", &s("")), at(500, "k1", &s("")));
    let outs = run(&c, &script);
    assert_eq!(outs[1].status, 200);
    assert!(outs[1].body_json.ends_with(r#""stale":true}"#));
}

#[test]
fn regress_shared_wait_budget_without_streaming() {
    let c = cfg("option retries 2\noption wait_budget_ms 150\n");
    let script = format!("{}{}{}{}{}", up("alpha", &err(503)), up("alpha", &err(503)), up("beta", &err(503)), up("gamma", &err(503)), at(0, "k1", &request("fast", "hi", "", false)));
    let o = one(&c, &script);
    assert_eq!(recs(&o, "wait"), ["wait ms=100 total_ms=100"]);
    assert_eq!(last(&o), "error code=upstream_error status=502 upstream_status=503");
}

#[test]
fn regress_rate_and_loop_guard() {
    let c = cfg("key k1 rate 1 1000\n");
    let script = format!("{}{}{}", up("alpha", &okc(&["x"], 1, 1)), at(0, "k1", &s("")), at(1, "k1", &s("")));
    let outs = run(&c, &script);
    assert_eq!(outs[1].status, 429);
    assert!(outs[1].body_json.contains("rate_limited"));
}

#[test]
fn regress_script_error() {
    let outs = run(CONFIG, "at 0 k1 {}\nnonsense\n");
    assert_eq!(outs.len(), 1);
    assert_eq!(outs[0].trace_lines, ["error code=script_error status=500"]);
}
