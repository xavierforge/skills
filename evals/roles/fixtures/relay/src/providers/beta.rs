//! Provider `beta`: system prompt split out, parameters under `options`.

use super::{Action, Adapter};
use crate::json::Json;
use crate::request::Message;

pub struct Beta;

/// beta refuses `max_tokens` above this value.
const MAX_TOKENS_LIMIT: i64 = 4096;

impl Adapter for Beta {
    fn name(&self) -> &'static str {
        "beta"
    }

    fn action(&self, param: &str, value: &Json) -> Action {
        match param {
            "temperature" => Action::Send("temperature"),
            "top_p" => Action::Send("top_p"),
            "max_tokens" => match value.as_i64() {
                Some(n) if n > MAX_TOKENS_LIMIT => Action::Reject,
                _ => Action::Send("max_tokens_to_sample"),
            },
            "stop" => Action::Send("stop_sequences"),
            "seed" => Action::Send("seed"),
            "top_k" => Action::Send("top_k"),
            // beta has no `user`; unknown names are not forwarded.
            _ => Action::Drop,
        }
    }

    fn body(&self, upstream_model: &str, messages: &[Message], params: Vec<(String, Json)>) -> Json {
        let system: Vec<&str> = messages.iter().filter(|m| m.role == "system").map(|m| m.content.as_str()).collect();
        let turns = messages
            .iter()
            .filter(|m| m.role != "system")
            .map(|m| Json::object(vec![("speaker", Json::str(&m.role)), ("text", Json::str(&m.content))]))
            .collect();
        let mut pairs = vec![("model", Json::str(upstream_model))];
        if !system.is_empty() {
            pairs.push(("system", Json::Str(system.join("\n"))));
        }
        pairs.push(("turns", Json::Array(turns)));
        pairs.push(("options", Json::Object(params)));
        Json::object(pairs)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn max_tokens_is_renamed_or_rejected() {
        assert_eq!(Beta.action("max_tokens", &Json::Number(4096.0)), Action::Send("max_tokens_to_sample"));
        assert_eq!(Beta.action("max_tokens", &Json::Number(4097.0)), Action::Reject);
    }
}
