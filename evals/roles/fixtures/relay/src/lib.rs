//! relay: a toy LLM request router.
//!
//! `run_session` is the only entry point. It reads a config and a session
//! script (timed requests plus scripted upstream behaviour) and serves the
//! requests in order, with state shared across them: response cache, retry and
//! fallback engine, rate limits, loop guard and token quota, all on a logical
//! clock. It returns one `Output` per request.

pub mod cache;
pub mod clock;
pub mod config;
pub mod engine;
pub mod error;
pub mod json;
pub mod ledger;
pub mod limits;
pub mod normalize;
pub mod providers;
pub mod request;
pub mod response;
pub mod script;
pub mod session;
pub mod stream;
pub mod trace;
pub mod upstream;

use error::RelayError;
use script::Step;
use session::Session;

#[derive(Debug, Clone, PartialEq)]
pub struct Output {
    pub status: u16,
    pub body_json: String,
    pub trace_lines: Vec<String>,
}

impl Output {
    fn from_error(e: &RelayError) -> Output {
        Output { status: e.status(), body_json: json::write(&e.body()), trace_lines: vec![e.trace_record().render()] }
    }
}

/// Serves every request of `script_text` under `config_text`.
///
/// - An invalid script (including a `config` line that does not apply) gives a
///   single `script_error` output.
/// - An invalid config gives one `config_error` output per request.
pub fn run_session(config_text: &str, script_text: &str) -> Vec<Output> {
    let script = match script::parse(script_text) {
        Ok(s) => s,
        Err(e) => return vec![Output::from_error(&e)],
    };
    let config = match config::parse(config_text) {
        Ok(c) => c,
        Err(e) => return (0..script.request_count()).map(|_| Output::from_error(&e)).collect(),
    };
    let mut probe = config.clone();
    for step in &script.steps {
        if let Step::Config { line } = step {
            if let Err(m) = config::apply_hot(&mut probe, line) {
                return vec![Output::from_error(&RelayError::Script(format!("config {line}: {m}")))];
            }
        }
    }
    let mut session = Session::new(config, script.upstream);
    let mut outputs = Vec::new();
    for step in script.steps {
        match step {
            Step::Request { at, key, json } => outputs.push(session.serve(at, &key, &json)),
            Step::Config { line } => session.apply_config(&line).expect("checked above"),
        }
    }
    outputs
}
