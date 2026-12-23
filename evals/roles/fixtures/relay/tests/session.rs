//! End-to-end tests through `run_session`: single requests, errors, engine.

use relay::{run_session, Output};

const CONFIG: &str = "provider alpha\nprovider beta\nprovider gamma\nmodel fast alpha alpha-fast-001\nfallback fast beta beta-fast-2\nmodel deep beta beta-deep-7\nmodel wide gamma gamma-wide-3\n";
const OK: &str = r#"{"output":"Hello","input_tokens":3,"output_tokens":5}"#;

fn req(model: &str, params: &str) -> String {
    format!(r#"{{"model":"{model}","messages":[{{"role":"user","content":"hi"}}],"params":{{{params}}}}}"#)
}

fn stream_req(model: &str) -> String {
    format!(r#"{{"model":"{model}","messages":[{{"role":"user","content":"hi"}}],"stream":true}}"#)
}

fn one(config: &str, script: &str) -> Output {
    let mut outs = run_session(config, script);
    assert_eq!(outs.len(), 1, "{outs:?}");
    outs.remove(0)
}

#[test]
fn plain_success_body_and_trace() {
    let out = one(CONFIG, &format!("upstream alpha {OK}\nat 0 k1 {}\n", req("fast", r#""temperature":0.7,"seed":1"#)));
    assert_eq!(out.status, 200);
    assert_eq!(
        out.body_json,
        r#"{"model":"fast","provider":"alpha","output":"Hello","usage":{"input_tokens":3,"output_tokens":5},"dropped_params":["seed"]}"#
    );
    assert_eq!(
        out.trace_lines,
        [
            "request t=0 key=k1 model=fast param_count=2",
            "resolve model=fast provider=alpha upstream_model=alpha-fast-001",
            "adapter provider=alpha sent=temperature dropped=seed",
            "attempt provider=alpha try=1 status=ok chunk_count=1 bytes=5 input_tokens=3 output_tokens=5",
            "response status=200",
        ]
    );
}

#[test]
fn streaming_request_gets_chunks() {
    let script = format!("upstream beta {{\"chunks\":[\"He\",\"llo\"],\"input_tokens\":3,\"output_tokens\":5}}\nat 0 k1 {}\n", stream_req("deep"));
    let out = one(CONFIG, &script);
    assert_eq!(
        out.body_json,
        r#"{"model":"deep","provider":"beta","output":"Hello","usage":{"input_tokens":3,"output_tokens":5},"chunks":["He","llo"]}"#
    );
}

#[test]
fn retry_then_success_waits_on_the_logical_clock() {
    let script = format!("upstream alpha {{\"error\":503}}\nupstream alpha {OK}\nat 0 k1 {}\n", req("fast", ""));
    let out = one(CONFIG, &script);
    assert_eq!(out.status, 200);
    assert_eq!(
        out.trace_lines[3..],
        [
            "attempt provider=alpha try=1 status=error code=503",
            "wait ms=100 total_ms=100",
            "attempt provider=alpha try=2 status=ok chunk_count=1 bytes=5 input_tokens=3 output_tokens=5",
            "response status=200",
        ]
    );
}

#[test]
fn fallback_after_retries() {
    let script = format!("upstream alpha {{\"error\":503}}\nupstream alpha {{\"error\":500}}\nupstream beta {OK}\nat 0 k1 {}\n", req("fast", r#""seed":4"#));
    let out = one(CONFIG, &script);
    assert_eq!(out.status, 200);
    assert!(out.body_json.contains(r#""provider":"beta""#));
    assert!(!out.body_json.contains("dropped_params"), "beta sends seed: {}", out.body_json);
    assert_eq!(
        out.trace_lines[5..8],
        ["attempt provider=alpha try=2 status=error code=500", "fallback from=alpha to=beta", "adapter provider=beta sent=seed"]
    );
}

#[test]
fn non_retryable_status_ends_at_once() {
    let script = format!("upstream alpha {{\"error\":400}}\nupstream beta {OK}\nat 0 k1 {}\n", req("fast", ""));
    let out = one(CONFIG, &script);
    assert_eq!(out.status, 502);
    assert_eq!(out.trace_lines.last().unwrap(), "error code=upstream_error status=502 upstream_status=400");
}

#[test]
fn chain_exhausted_reports_last_status() {
    let script = format!(
        "upstream alpha {{\"error\":503}}\nupstream alpha {{\"error\":503}}\nupstream beta {{\"error\":429}}\nupstream beta {{\"error\":504}}\nat 0 k1 {}\n",
        req("fast", "")
    );
    let out = one(CONFIG, &script);
    assert_eq!(out.status, 502);
    assert!(out.trace_lines.contains(&"wait ms=100 total_ms=200".to_string()), "{:?}", out.trace_lines);
    assert_eq!(out.trace_lines.last().unwrap(), "error code=upstream_error status=502 upstream_status=504");
}

#[test]
fn wait_budget_is_shared_across_the_chain() {
    let cfg = format!("{CONFIG}option retries 2\noption wait_budget_ms 150\n");
    let script = format!(
        "upstream alpha {{\"error\":503}}\nupstream alpha {{\"error\":503}}\nupstream alpha {{\"error\":503}}\nupstream beta {{\"error\":503}}\nupstream beta {OK}\nat 0 k1 {}\n",
        req("fast", "")
    );
    let out = one(&cfg, &script);
    // alpha: 100 waited, the 200 wait would exceed 150; beta: 100 more would exceed too.
    assert_eq!(out.status, 502, "{:?}", out.trace_lines);
    let waits: Vec<&String> = out.trace_lines.iter().filter(|l| l.starts_with("wait")).collect();
    assert_eq!(waits, ["wait ms=100 total_ms=100"]);
}

#[test]
fn fallback_skips_a_target_that_rejects() {
    let cfg = "provider alpha\nprovider gamma\nprovider beta\nmodel fast alpha a1\nfallback fast gamma g1\nfallback fast beta b1\noption retries 0\n";
    let script = format!("upstream alpha {{\"error\":503}}\nupstream beta {OK}\nat 0 k1 {}\n", req("fast", r#""seed":1"#));
    let out = one(cfg, &script);
    assert_eq!(out.status, 200);
    assert_eq!(
        out.trace_lines[4..7],
        ["fallback from=alpha to=gamma", "skip provider=gamma code=param_rejected param=seed", "fallback from=alpha to=beta"]
    );
}

#[test]
fn interrupted_stream_is_final_even_with_fallback() {
    let script = format!(
        "upstream alpha {{\"chunks\":[\"Hel\",\"lo\"],\"fail\":503,\"output_tokens\":2}}\nupstream beta {OK}\nat 0 k1 {}\n",
        stream_req("fast")
    );
    let out = one(CONFIG, &script);
    assert_eq!(out.status, 502);
    assert_eq!(
        out.trace_lines[3..],
        [
            "attempt provider=alpha try=1 status=interrupted code=503 chunk_count=2 bytes=5",
            "error code=stream_interrupted status=502 upstream_status=503",
        ]
    );
}

#[test]
fn broken_reply_is_an_ordinary_failure_without_streaming() {
    let script = format!("upstream alpha {{\"chunks\":[\"Hel\"],\"fail\":503}}\nupstream alpha {OK}\nat 0 k1 {}\n", req("fast", ""));
    let out = one(CONFIG, &script);
    assert_eq!(out.status, 200);
    assert_eq!(out.trace_lines[3], "attempt provider=alpha try=1 status=error code=503");
}

#[test]
fn exhausted_upstream_script_is_internal() {
    let out = one(CONFIG, &format!("at 0 k1 {}\n", req("fast", "")));
    assert_eq!(out.status, 500);
    assert_eq!(out.trace_lines.last().unwrap(), "error code=internal_error status=500");
}

#[test]
fn strict_and_rejection_errors() {
    let cfg = format!("{CONFIG}option strict true\n");
    let outs = run_session(&cfg, &format!("at 0 k1 {}\nat 0 k1 {}\n", req("fast", r#""top_k":3"#), req("wide", r#""seed":1"#)));
    assert_eq!(outs[0].status, 400);
    assert_eq!(outs[0].trace_lines.last().unwrap(), "error code=param_dropped status=400 param=top_k");
    assert_eq!(outs[1].status, 422);
}

#[test]
fn bad_request_leaves_only_the_error_record() {
    let out = one(CONFIG, "at 0 k1 {\"messages\":[]}\n");
    assert_eq!(out.status, 400);
    assert_eq!(out.trace_lines, ["error code=invalid_request status=400"]);
}

#[test]
fn script_and_config_errors() {
    let outs = run_session(CONFIG, "at 0 k1 {}\nbogus\n");
    assert_eq!(outs.len(), 1);
    assert_eq!(outs[0].trace_lines, ["error code=script_error status=500"]);
    let outs = run_session("option colour blue\n", &format!("at 0 k {}\nat 1 k {}\n", req("fast", ""), req("fast", "")));
    assert_eq!(outs.len(), 2);
    assert!(outs.iter().all(|o| o.status == 500 && o.body_json.contains("config_error")));
    let outs = run_session(CONFIG, "config provider delta\n");
    assert_eq!(outs[0].trace_lines, ["error code=script_error status=500"]);
}
