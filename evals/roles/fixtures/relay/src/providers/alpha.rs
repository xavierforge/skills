//! Provider `alpha`: chat-style body, parameters at the top level.

use super::{role_content_messages, Action, Adapter};
use crate::json::Json;
use crate::request::Message;

pub struct Alpha;

impl Adapter for Alpha {
    fn name(&self) -> &'static str {
        "alpha"
    }

    fn action(&self, param: &str, _value: &Json) -> Action {
        match param {
            "temperature" => Action::Send("temperature"),
            "top_p" => Action::Send("top_p"),
            "max_tokens" => Action::Send("max_tokens"),
            "stop" => Action::Send("stop"),
            "user" => Action::Send("user"),
            // alpha has no seed and no top_k; unknown names are not forwarded.
            _ => Action::Drop,
        }
    }

    fn body(&self, upstream_model: &str, messages: &[Message], params: Vec<(String, Json)>) -> Json {
        let mut pairs = vec![("model".to_string(), Json::str(upstream_model)), ("messages".to_string(), role_content_messages(messages))];
        pairs.extend(params);
        Json::Object(pairs)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn seed_is_dropped() {
        assert_eq!(Alpha.action("seed", &Json::Number(1.0)), Action::Drop);
        assert_eq!(Alpha.action("stop", &Json::str("x")), Action::Send("stop"));
    }
}
