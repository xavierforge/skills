//! End-to-end tests of state shared across requests: cache, limits, quota.

use relay::run_session;

const CONFIG: &str = "provider alpha\nprovider beta\nmodel fast alpha alpha-fast-001\nfallback fast beta beta-fast-2\nmodel deep beta beta-deep-7\noption cache_ttl_ms 1000\n";
const OK: &str = r#"{"output":"Hello","input_tokens":3,"output_tokens":5}"#;

fn req(content: &str, params: &str) -> String {
    format!(r#"{{"model":"fast","messages":[{{"role":"user","content":"{content}"}}],"params":{{{params}}}}}"#)
}

fn ups(n: usize) -> String {
    format!("upstream alpha {OK}\n").repeat(n)
}

#[test]
fn second_identical_request_is_a_cache_hit() {
    let outs = run_session(CONFIG, &format!("{}at 0 k1 {}\nat 400 k1 {}\n", ups(1), req("hi", ""), req("hi", "")));
    assert_eq!(outs[0].trace_lines[3..], ["cache status=miss", "attempt provider=alpha try=1 status=ok chunk_count=1 bytes=5 input_tokens=3 output_tokens=5", "cache status=stored", "response status=200"]);
    assert_eq!(outs[1].trace_lines[3..], ["cache status=hit age_ms=400", "response status=200"]);
    assert_eq!(outs[1].body_json, r#"{"model":"fast","provider":"alpha","output":"Hello","usage":{"input_tokens":3,"output_tokens":5},"cached":true}"#);
}

#[test]
fn entries_expire() {
    let outs = run_session(CONFIG, &format!("{}at 0 k1 {}\nat 1000 k1 {}\n", ups(2), req("hi", ""), req("hi", "")));
    assert_eq!(outs[1].trace_lines[3], "cache status=miss");
}

#[test]
fn whitespace_and_param_order_share_an_entry() {
    let outs = run_session(CONFIG, &format!("{}at 0 k1 {}\nat 1 k1 {}\n", ups(1), req("hi  there", r#""seed":1,"top_p":0.5"#), req(" hi there ", r#""top_p":0.5,"seed":1"#)));
    assert_eq!(outs[1].trace_lines[3], "cache status=hit age_ms=1");
}

#[test]
fn cache_distinguishes_case() {
    let outs = run_session(CONFIG, &format!("{}at 0 k1 {}\nat 1 k1 {}\n", ups(2), req("Hi", ""), req("hi", "")));
    assert_eq!(outs[1].trace_lines[3], "cache status=miss");
}

#[test]
fn cache_is_shared_across_users() {
    let outs = run_session(CONFIG, &format!("{}at 0 k1 {}\nat 1 k2 {}\n", ups(1), req("hi", r#""user":"ann""#), req("hi", r#""user":"bob""#)));
    assert_eq!(outs[1].trace_lines[3], "cache status=hit age_ms=1");
}

#[test]
fn entry_is_stored_when_the_request_completes() {
    // The first request waits 100 ms before its retry succeeds, so its entry exists from t=100.
    let script = format!("upstream alpha {{\"error\":503}}\nupstream alpha {OK}\nupstream alpha {OK}\nat 0 k1 {}\nat 50 k1 {}\nat 150 k1 {}\n", req("hi", ""), req("hi", ""), req("hi", ""));
    let outs = run_session(CONFIG, &script);
    assert_eq!(outs[1].trace_lines[3], "cache status=miss");
    assert_eq!(outs[2].trace_lines[3], "cache status=hit age_ms=100");
}

#[test]
fn stale_if_error_serves_an_expired_entry() {
    let cfg = format!("{CONFIG}option stale_if_error_ms 500\noption retries 0\n");
    let script = format!("{}upstream alpha {{\"error\":503}}\nupstream beta {{\"error\":503}}\nat 0 k1 {}\nat 1200 k1 {}\n", ups(1), req("hi", ""), req("hi", ""));
    let outs = run_session(&cfg, &script);
    assert_eq!(outs[1].status, 200);
    assert!(outs[1].body_json.ends_with(r#""stale":true}"#));
    assert_eq!(outs[1].trace_lines[outs[1].trace_lines.len() - 2], "cache status=stale age_ms=1200");
}

#[test]
fn rate_limit_counts_admitted_requests() {
    let cfg = format!("{CONFIG}key k1 rate 2 1000\n");
    let script = format!("{}at 0 k1 {}\nat 10 k1 {}\nat 20 k1 {}\nat 1000 k1 {}\n", ups(2), req("a", ""), req("b", ""), req("c", ""), req("c", ""));
    let outs = run_session(&cfg, &script);
    assert_eq!(outs[1].trace_lines[1], "rate count=2 limit=2");
    assert_eq!(outs[2].status, 429);
    assert_eq!(outs[2].trace_lines, ["request t=20 key=k1 model=fast param_count=0", "error code=rate_limited status=429"]);
    assert_eq!(outs[3].trace_lines[1], "rate count=1 limit=2");
}

#[test]
fn quota_is_charged_once_and_hits_are_free() {
    let cfg = format!("{CONFIG}key k1 tokens 10\n");
    let script = format!("{}at 0 k1 {}\nat 1 k1 {}\nat 2 k1 {}\nat 3 k1 {}\n", ups(2), req("a", ""), req("b", ""), req("a", ""), req("c", ""));
    let outs = run_session(&cfg, &script);
    assert!(outs[0].trace_lines.contains(&"charge tokens=8 used=8 limit=10".to_string()));
    assert!(outs[1].trace_lines.contains(&"charge tokens=8 used=16 limit=10".to_string()));
    assert_eq!(outs[2].status, 200, "a hit is served even over quota");
    assert_eq!(outs[3].status, 429);
    assert!(outs[3].body_json.contains("quota_exceeded"));
}

#[test]
fn interrupted_stream_charges_partial_usage() {
    let cfg = format!("{CONFIG}key k1 tokens 100\n");
    let script = "upstream beta {\"chunks\":[\"Hel\"],\"fail\":503,\"input_tokens\":3,\"output_tokens\":1}\nat 0 k1 {\"model\":\"deep\",\"messages\":[{\"role\":\"user\",\"content\":\"hi\"}],\"stream\":true}\n";
    let outs = run_session(&cfg, script);
    assert_eq!(outs[0].status, 502);
    assert!(outs[0].trace_lines.contains(&"charge tokens=4 used=4 limit=100".to_string()));
}

#[test]
fn loop_guard_ignores_case_and_user() {
    let cfg = format!("{CONFIG}option loop_limit 2\noption loop_window_ms 1000\noption cache_ttl_ms 0\n");
    let script = format!("{}at 0 k1 {}\nat 1 k1 {}\nat 2 k1 {}\nat 3 k2 {}\n", ups(3), req("Hi", r#""user":"a""#), req("hi", r#""user":"b""#), req("HI", ""), req("hi", ""));
    let outs = run_session(&cfg, &script);
    assert_eq!(outs[2].status, 429);
    assert!(outs[2].body_json.contains("loop_detected"));
    assert_eq!(outs[3].status, 200);
}

#[test]
fn config_lines_apply_to_later_requests() {
    let script = format!("{}at 0 k1 {}\nconfig option cache_ttl_ms 0\nat 1 k1 {}\n", ups(2), req("hi", ""), req("hi", ""));
    let outs = run_session(CONFIG, &script);
    assert_eq!(outs[1].trace_lines.len(), 5, "no cache records: {:?}", outs[1].trace_lines);
}
