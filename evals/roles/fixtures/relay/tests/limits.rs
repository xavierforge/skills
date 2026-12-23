//! End-to-end tests of keys, limits and config changes during a session.

use relay::{run_session, Output};

const CONFIG: &str = "provider alpha\nprovider beta\nprovider gamma\nmodel fast alpha alpha-fast-001\nfallback fast beta beta-fast-2\nmodel wide gamma gamma-wide-3\n";
const OK: &str = r#"{"output":"Hello","input_tokens":3,"output_tokens":5}"#;

fn req(content: &str) -> String {
    format!(r#"{{"model":"fast","messages":[{{"role":"user","content":"{content}"}}]}}"#)
}

fn ups(provider: &str, n: usize) -> String {
    format!("upstream {provider} {OK}\n").repeat(n)
}

fn find<'a>(o: &'a Output, stage: &str) -> Vec<&'a str> {
    o.trace_lines.iter().map(|l| l.as_str()).filter(|l| l.starts_with(&format!("{stage} "))).collect()
}

#[test]
fn keys_without_limits_write_no_limit_records() {
    let outs = run_session(CONFIG, &format!("{}at 0 anon {}\n", ups("alpha", 1), req("a")));
    assert!(find(&outs[0], "rate").is_empty());
    assert!(find(&outs[0], "charge").is_empty());
}

#[test]
fn limits_are_per_key() {
    let cfg = format!("{CONFIG}key k1 rate 1 1000\n");
    let outs = run_session(&cfg, &format!("{}at 0 k1 {}\nat 1 k2 {}\nat 2 k1 {}\n", ups("alpha", 2), req("a"), req("b"), req("c")));
    assert_eq!(outs[1].status, 200);
    assert_eq!(outs[2].status, 429);
}

#[test]
fn rate_counts_requests_refused_later() {
    let cfg = format!("{CONFIG}key k1 rate 2 1000\n");
    let unknown = r#"{"model":"nope","messages":[{"role":"user","content":"x"}]}"#;
    let outs = run_session(&cfg, &format!("{}at 0 k1 {unknown}\nat 1 k1 {}\nat 2 k1 {}\n", ups("alpha", 1), req("a"), req("b")));
    assert_eq!(outs[0].status, 404);
    assert_eq!(outs[1].trace_lines[1], "rate count=2 limit=2");
    assert_eq!(outs[2].status, 429);
}

#[test]
fn parse_failures_are_not_counted() {
    let cfg = format!("{CONFIG}key k1 rate 1 1000\n");
    let outs = run_session(&cfg, &format!("{}at 0 k1 {{\"messages\":[]}}\nat 1 k1 {}\n", ups("alpha", 1), req("a")));
    assert_eq!(outs[0].status, 400);
    assert_eq!(outs[1].trace_lines[1], "rate count=1 limit=1");
}

#[test]
fn hot_rate_change_keeps_the_window_count() {
    let cfg = format!("{CONFIG}key k1 rate 1 1000\n");
    let script = format!("{}at 0 k1 {}\nconfig key k1 rate 2 1000\nat 1 k1 {}\nat 2 k1 {}\n", ups("alpha", 2), req("a"), req("b"), req("c"));
    let outs = run_session(&cfg, &script);
    assert_eq!(outs[1].trace_lines[1], "rate count=2 limit=2");
    assert_eq!(outs[2].status, 429);
}

#[test]
fn token_limit_added_later_counts_earlier_usage() {
    let script = format!("{}at 0 k1 {}\nconfig key k1 tokens 8\nat 1 k1 {}\n", ups("alpha", 2), req("a"), req("b"));
    let outs = run_session(CONFIG, &script);
    assert!(find(&outs[0], "charge").is_empty());
    assert_eq!(outs[1].status, 429);
    assert!(outs[1].body_json.contains("quota_exceeded"));
}

#[test]
fn quota_may_be_overshot_by_the_last_request() {
    let cfg = format!("{CONFIG}key k1 tokens 9\n");
    let outs = run_session(&cfg, &format!("{}at 0 k1 {}\nat 1 k1 {}\nat 2 k1 {}\n", ups("alpha", 2), req("a"), req("b"), req("c")));
    assert_eq!(find(&outs[1], "charge"), ["charge tokens=8 used=16 limit=9"]);
    assert_eq!(outs[2].status, 429);
}

#[test]
fn quota_refusal_happens_after_resolve_and_adapter() {
    let cfg = format!("{CONFIG}key k1 tokens 0\n");
    let outs = run_session(&cfg, &format!("at 0 k1 {}\n", req("a")));
    assert_eq!(
        outs[0].trace_lines,
        [
            "request t=0 key=k1 model=fast param_count=0",
            "resolve model=fast provider=alpha upstream_model=alpha-fast-001",
            "adapter provider=alpha",
            "error code=quota_exceeded status=429",
        ]
    );
}

#[test]
fn failed_requests_are_not_charged() {
    let cfg = format!("{CONFIG}key k1 tokens 100\noption retries 0\n");
    let outs = run_session(&cfg, &format!("upstream alpha {{\"error\":503}}\nupstream beta {{\"error\":503}}\nat 0 k1 {}\n", req("a")));
    assert_eq!(outs[0].status, 502);
    assert!(find(&outs[0], "charge").is_empty());
}

#[test]
fn loop_guard_window_slides_and_refusals_are_forgotten() {
    let cfg = format!("{CONFIG}option loop_limit 1\noption loop_window_ms 100\n");
    let outs = run_session(&cfg, &format!("{}at 0 k1 {}\nat 50 k1 {}\nat 100 k1 {}\n", ups("alpha", 2), req("a"), req("a"), req("a")));
    assert_eq!(outs[1].status, 429);
    assert_eq!(outs[2].status, 200);
}

#[test]
fn loop_guard_counts_requests_that_fail_upstream() {
    let cfg = format!("{CONFIG}option loop_limit 1\noption retries 0\n");
    let outs = run_session(&cfg, &format!("upstream alpha {{\"error\":503}}\nupstream beta {{\"error\":503}}\nat 0 k1 {}\nat 1 k1 {}\n", req("a"), req("a")));
    assert_eq!(outs[0].status, 502);
    assert_eq!(outs[1].status, 429);
}

#[test]
fn loop_guard_is_per_model() {
    let cfg = format!("{CONFIG}option loop_limit 1\n");
    let wide = r#"{"model":"wide","messages":[{"role":"user","content":"a"}]}"#;
    let outs = run_session(&cfg, &format!("{}{}at 0 k1 {}\nat 1 k1 {wide}\n", ups("alpha", 1), ups("gamma", 1), req("a")));
    assert_eq!(outs[1].status, 200);
}

#[test]
fn hot_ttl_applies_to_new_entries_only() {
    let cfg = format!("{CONFIG}option cache_ttl_ms 1000\n");
    let script = format!("{}at 0 k1 {}\nconfig option cache_ttl_ms 10\nat 500 k1 {}\nat 501 k1 {}\nat 520 k1 {}\n", ups("alpha", 2), req("a"), req("a"), req("b"), req("b"));
    let outs = run_session(&cfg, &script);
    assert_eq!(outs[1].trace_lines[3], "cache status=hit age_ms=500");
    assert_eq!(outs[3].trace_lines[3], "cache status=miss");
}

#[test]
fn strict_mode_skips_fallbacks_that_would_drop() {
    let cfg = "provider alpha\nprovider gamma\nmodel fast alpha a1\nfallback fast gamma g1\noption strict true\noption retries 0\n";
    let r = r#"{"model":"fast","messages":[{"role":"user","content":"a"}],"params":{"stop":"x"}}"#;
    let outs = run_session(cfg, &format!("upstream alpha {{\"error\":503}}\nat 0 k1 {r}\n"));
    assert_eq!(outs[0].status, 502);
    assert!(outs[0].trace_lines.contains(&"skip provider=gamma code=param_dropped param=stop".to_string()));
    assert_eq!(outs[0].trace_lines.last().unwrap(), "error code=upstream_error status=502 upstream_status=503");
}

#[test]
fn zero_retries_moves_straight_to_the_fallback() {
    let cfg = format!("{CONFIG}option retries 0\n");
    let outs = run_session(&cfg, &format!("upstream alpha {{\"error\":503}}\n{}at 0 k1 {}\n", ups("beta", 1), req("a")));
    assert!(find(&outs[0], "wait").is_empty());
    assert!(outs[0].body_json.contains(r#""provider":"beta""#));
}

#[test]
fn backoff_doubles() {
    let cfg = format!("{CONFIG}option retries 3\noption backoff_ms 50\n");
    let script = format!("upstream alpha {{\"error\":503}}\nupstream alpha {{\"error\":503}}\nupstream alpha {{\"error\":503}}\n{}at 0 k1 {}\n", ups("alpha", 1), req("a"));
    let outs = run_session(&cfg, &script);
    assert_eq!(find(&outs[0], "wait"), ["wait ms=50 total_ms=50", "wait ms=100 total_ms=150", "wait ms=200 total_ms=350"]);
}
