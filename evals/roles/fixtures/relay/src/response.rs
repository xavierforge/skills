//! Success response bodies.
//!
//! `{"model":..,"provider":..,"output":..,"usage":{"input_tokens":..,"output_tokens":..}}`
//! then, in this order and only when they apply:
//! - `"chunks":[..]` for a streaming request;
//! - `"dropped_params":[..]` when the target that answered dropped any parameter;
//! - `"cached":true` for a cache hit, `"stale":true` for a stale-if-error reply.
//!
//! Cache hits and stale replies never carry `dropped_params`: nothing was sent
//! upstream for them. Error bodies are rendered by `RelayError::body`, not here.

use crate::json::Json;
use crate::upstream::Usage;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Source {
    Upstream,
    Cached,
    Stale,
}

pub struct Reply<'a> {
    pub model: &'a str,
    pub provider: &'a str,
    pub chunks: &'a [String],
    pub usage: Usage,
    pub dropped: &'a [String],
    pub source: Source,
}

pub fn success(reply: &Reply, stream: bool) -> Json {
    let mut pairs = vec![
        ("model", Json::str(reply.model)),
        ("provider", Json::str(reply.provider)),
        ("output", Json::Str(reply.chunks.concat())),
        (
            "usage",
            Json::object(vec![
                ("input_tokens", Json::Number(reply.usage.input_tokens as f64)),
                ("output_tokens", Json::Number(reply.usage.output_tokens as f64)),
            ]),
        ),
    ];
    if stream {
        pairs.push(("chunks", Json::Array(reply.chunks.iter().map(|c| Json::str(c)).collect())));
    }
    match reply.source {
        Source::Upstream => {
            if !reply.dropped.is_empty() {
                pairs.push(("dropped_params", Json::Array(reply.dropped.iter().map(|d| Json::str(d)).collect())));
            }
        }
        Source::Cached => pairs.push(("cached", Json::Bool(true))),
        Source::Stale => pairs.push(("stale", Json::Bool(true))),
    }
    Json::object(pairs)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::json;

    #[test]
    fn stream_body_lists_chunks() {
        let chunks = vec!["He".to_string(), "llo".to_string()];
        let r = Reply { model: "fast", provider: "alpha", chunks: &chunks, usage: Usage { input_tokens: 3, output_tokens: 5 }, dropped: &[], source: Source::Upstream };
        assert_eq!(
            json::write(&success(&r, true)),
            r#"{"model":"fast","provider":"alpha","output":"Hello","usage":{"input_tokens":3,"output_tokens":5},"chunks":["He","llo"]}"#
        );
    }

    #[test]
    fn cached_body_has_no_dropped_params() {
        let chunks = vec!["x".to_string()];
        let dropped = vec!["seed".to_string()];
        let r = Reply { model: "fast", provider: "alpha", chunks: &chunks, usage: Usage::default(), dropped: &dropped, source: Source::Cached };
        assert!(json::write(&success(&r, false)).ends_with(r#""output_tokens":0},"cached":true}"#));
    }
}
