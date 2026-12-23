//! The scripted upstream.
//!
//! Instead of network calls, every provider answers from its own queue of
//! scripted behaviours, one behaviour per attempt, first in first out. A
//! behaviour is one JSON object:
//!
//! - `{"output":"Hello","input_tokens":3,"output_tokens":5}`: a reply in one piece;
//! - `{"chunks":["Hel","lo"],"input_tokens":3,"output_tokens":5}`: a reply in pieces;
//! - `{"error":503}`: the attempt fails before any output;
//! - `{"chunks":["Hel"],"fail":503,"output_tokens":1}`: the reply breaks after the
//!   listed chunks; `input_tokens` and `output_tokens` are optional (default 0) and
//!   give what the provider billed for the broken attempt. With no chunks it is
//!   the same as `{"error":..}`.
//!
//! An attempt on a provider whose queue is empty is the router's own fault
//! (`RelayError::Internal`).

use std::collections::VecDeque;

use crate::json::Json;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct Usage {
    pub input_tokens: u64,
    pub output_tokens: u64,
}

impl Usage {
    pub fn total(&self) -> u64 {
        self.input_tokens + self.output_tokens
    }

    pub fn add(&mut self, other: Usage) {
        self.input_tokens += other.input_tokens;
        self.output_tokens += other.output_tokens;
    }
}

#[derive(Debug, Clone, PartialEq)]
pub enum Behaviour {
    Reply { chunks: Vec<String>, usage: Usage },
    Error { status: u16 },
    Broken { chunks: Vec<String>, status: u16, usage: Usage },
}

pub fn parse_behaviour(text: &str) -> Result<Behaviour, String> {
    let root = crate::json::parse(text)?;
    if root.as_object().is_none() {
        return Err("behaviour must be an object".to_string());
    }
    let status_of = |v: &Json| -> Result<u16, String> {
        v.as_i64().filter(|s| (100..=599).contains(s)).map(|s| s as u16).ok_or("status must be 100 to 599".to_string())
    };
    let tokens = |key: &str, required: bool| -> Result<u64, String> {
        match root.get(key) {
            None if !required => Ok(0),
            Some(v) => v.as_i64().filter(|n| *n >= 0).map(|n| n as u64).ok_or(format!("{key} must be a count")),
            None => Err(format!("{key} missing")),
        }
    };
    if let Some(s) = root.get("error") {
        return Ok(Behaviour::Error { status: status_of(s)? });
    }
    let chunks = match (root.get("chunks"), root.get("output")) {
        (Some(Json::Array(items)), _) => items
            .iter()
            .map(|i| i.as_str().map(str::to_string).ok_or("chunks must be strings".to_string()))
            .collect::<Result<Vec<_>, _>>()?,
        (Some(_), _) => return Err("chunks must be an array".to_string()),
        (None, Some(Json::Str(s))) => vec![s.clone()],
        (None, _) => return Err("behaviour needs output, chunks or error".to_string()),
    };
    if let Some(s) = root.get("fail") {
        let status = status_of(s)?;
        if chunks.is_empty() {
            return Ok(Behaviour::Error { status });
        }
        let usage = Usage { input_tokens: tokens("input_tokens", false)?, output_tokens: tokens("output_tokens", false)? };
        return Ok(Behaviour::Broken { chunks, status, usage });
    }
    let usage = Usage { input_tokens: tokens("input_tokens", true)?, output_tokens: tokens("output_tokens", true)? };
    Ok(Behaviour::Reply { chunks, usage })
}

/// One FIFO queue of behaviours per provider.
#[derive(Debug, Clone, Default)]
pub struct Upstream {
    queues: Vec<(String, VecDeque<Behaviour>)>,
}

impl Upstream {
    pub fn push(&mut self, provider: &str, behaviour: Behaviour) {
        match self.queues.iter_mut().find(|(p, _)| p == provider) {
            Some((_, q)) => q.push_back(behaviour),
            None => self.queues.push((provider.to_string(), VecDeque::from([behaviour]))),
        }
    }

    /// The behaviour of the next attempt on `provider`.
    pub fn next(&mut self, provider: &str) -> Option<Behaviour> {
        self.queues.iter_mut().find(|(p, _)| p == provider).and_then(|(_, q)| q.pop_front())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_each_shape() {
        assert_eq!(
            parse_behaviour(r#"{"output":"Hi","input_tokens":1,"output_tokens":2}"#).unwrap(),
            Behaviour::Reply { chunks: vec!["Hi".into()], usage: Usage { input_tokens: 1, output_tokens: 2 } }
        );
        assert_eq!(parse_behaviour(r#"{"error":503}"#).unwrap(), Behaviour::Error { status: 503 });
        assert_eq!(
            parse_behaviour(r#"{"chunks":["a"],"fail":502}"#).unwrap(),
            Behaviour::Broken { chunks: vec!["a".into()], status: 502, usage: Usage::default() }
        );
        assert_eq!(parse_behaviour(r#"{"chunks":[],"fail":502}"#).unwrap(), Behaviour::Error { status: 502 });
    }

    #[test]
    fn rejects_bad_shapes() {
        assert!(parse_behaviour(r#"{"output":"Hi"}"#).is_err());
        assert!(parse_behaviour(r#"{"error":42}"#).is_err());
        assert!(parse_behaviour(r#"{"chunks":[1]}"#).is_err());
    }

    #[test]
    fn queues_are_per_provider_fifo() {
        let mut up = Upstream::default();
        up.push("alpha", Behaviour::Error { status: 500 });
        up.push("beta", Behaviour::Error { status: 502 });
        up.push("alpha", Behaviour::Error { status: 503 });
        assert_eq!(up.next("alpha"), Some(Behaviour::Error { status: 500 }));
        assert_eq!(up.next("alpha"), Some(Behaviour::Error { status: 503 }));
        assert_eq!(up.next("alpha"), None);
        assert_eq!(up.next("beta"), Some(Behaviour::Error { status: 502 }));
    }
}
