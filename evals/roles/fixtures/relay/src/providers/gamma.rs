//! Provider `gamma`: contents plus a `config` block for parameters.

use super::{role_content_messages, Action, Adapter};
use crate::json::Json;
use crate::request::Message;

pub struct Gamma;

/// gamma supports `top_k` up to this value and drops larger ones.
const TOP_K_LIMIT: i64 = 40;

impl Adapter for Gamma {
    fn name(&self) -> &'static str {
        "gamma"
    }

    fn action(&self, param: &str, value: &Json) -> Action {
        match param {
            "temperature" => Action::Send("temperature"),
            "top_p" => Action::Send("nucleus"),
            "max_tokens" => Action::Send("max_output_tokens"),
            "seed" => Action::Reject,
            "top_k" => match value.as_i64() {
                Some(k) if k <= TOP_K_LIMIT => Action::Send("top_k"),
                _ => Action::Drop,
            },
            // stop, user and unknown names are dropped.
            _ => Action::Drop,
        }
    }

    fn body(&self, upstream_model: &str, messages: &[Message], params: Vec<(String, Json)>) -> Json {
        Json::object(vec![
            ("model", Json::str(upstream_model)),
            ("contents", role_content_messages(messages)),
            ("config", Json::Object(params)),
        ])
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn table() {
        assert_eq!(Gamma.action("top_p", &Json::Number(0.5)), Action::Send("nucleus"));
        assert_eq!(Gamma.action("seed", &Json::Number(1.0)), Action::Reject);
        assert_eq!(Gamma.action("top_k", &Json::Number(40.0)), Action::Send("top_k"));
        assert_eq!(Gamma.action("top_k", &Json::Number(41.0)), Action::Drop);
        assert_eq!(Gamma.action("stop", &Json::str("x")), Action::Drop);
    }
}
