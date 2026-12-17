//! The session script: timed requests, upstream behaviours, config changes.
//!
//! ```text
//! # comment
//! upstream alpha {"output":"Hello","input_tokens":3,"output_tokens":5}
//! at 0 k1 {"model":"fast","messages":[{"role":"user","content":"hi"}]}
//! config option cache_ttl_ms 500
//! at 250 k1 {"model":"fast","messages":[{"role":"user","content":"hi"}]}
//! ```
//!
//! - `at <t_ms> <api_key> <request_json>`: one request arriving at logical time
//!   `t_ms`; times never decrease. The API key is letters, digits, `_` or `-`.
//! - `upstream <provider> <behaviour_json>`: appends a behaviour to the provider's
//!   queue (see `upstream`). All `upstream` lines form the queues before the first
//!   request runs, wherever they appear in the script.
//! - `config <option or key line>`: changes the config for every later request.
//!
//! Requests are served one after another in script order; each produces one
//! `Output`. A malformed line makes the whole script invalid.

use crate::error::RelayError;
use crate::providers;
use crate::upstream::{self, Upstream};

#[derive(Debug, Clone, PartialEq)]
pub enum Step {
    Request { at: u64, key: String, json: String },
    Config { line: String },
}

#[derive(Debug, Clone)]
pub struct Script {
    pub steps: Vec<Step>,
    pub upstream: Upstream,
}

impl Script {
    pub fn request_count(&self) -> usize {
        self.steps.iter().filter(|s| matches!(s, Step::Request { .. })).count()
    }
}

fn word(s: &str) -> (&str, &str) {
    let s = s.trim_start();
    match s.find(char::is_whitespace) {
        Some(i) => (&s[..i], s[i..].trim_start()),
        None => (s, ""),
    }
}

pub fn parse(text: &str) -> Result<Script, RelayError> {
    let mut steps = Vec::new();
    let mut upstream = Upstream::default();
    let mut last_at = 0u64;
    for (idx, raw) in text.lines().enumerate() {
        let line = raw.trim();
        if line.is_empty() || line.starts_with('#') {
            continue;
        }
        let err = |m: String| RelayError::Script(format!("line {}: {m}", idx + 1));
        let (verb, rest) = word(line);
        match verb {
            "at" => {
                let (t, rest) = word(rest);
                let (key, json) = word(rest);
                let at = t.parse::<u64>().map_err(|_| err(format!("bad time {t}")))?;
                if at < last_at {
                    return Err(err(format!("time {at} is before {last_at}")));
                }
                if key.is_empty() || !key.chars().all(|c| c.is_ascii_alphanumeric() || c == '_' || c == '-') {
                    return Err(err(format!("bad api key {key}")));
                }
                if json.is_empty() {
                    return Err(err("request missing".to_string()));
                }
                last_at = at;
                steps.push(Step::Request { at, key: key.to_string(), json: json.to_string() });
            }
            "upstream" => {
                let (provider, json) = word(rest);
                if providers::lookup(provider).is_none() {
                    return Err(err(format!("unknown provider {provider}")));
                }
                let behaviour = upstream::parse_behaviour(json).map_err(err)?;
                upstream.push(provider, behaviour);
            }
            "config" => steps.push(Step::Config { line: rest.to_string() }),
            other => return Err(err(format!("unknown line {other}"))),
        }
    }
    Ok(Script { steps, upstream })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_lines() {
        let s = parse("# x\nupstream alpha {\"error\":503}\nat 5 k1 {\"a\": 1}\nconfig option retries 0\n").unwrap();
        assert_eq!(s.steps.len(), 2);
        assert_eq!(s.steps[0], Step::Request { at: 5, key: "k1".into(), json: "{\"a\": 1}".into() });
        assert_eq!(s.request_count(), 1);
    }

    #[test]
    fn time_must_not_go_back() {
        assert!(parse("at 5 k {}\nat 4 k {}").is_err());
    }

    #[test]
    fn bad_lines() {
        assert!(parse("upstream zeta {\"error\":503}").is_err());
        assert!(parse("at 1 k/1 {}").is_err());
        assert!(parse("hello").is_err());
    }
}
