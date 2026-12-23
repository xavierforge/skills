//! Request normalisation for the keys the router keeps state under.
//!
//! Two requests that differ only in ways that cannot change the reply should
//! share a key. Both keys fold case and collapse whitespace in message text,
//! sort parameters by name and leave out `user`, which only labels the end
//! user and never changes the reply. `stream` is not part of any key: a reply
//! cached from a streaming request serves a plain one and the other way round.
//!
//! - `cache_key`: the response cache (lookups, stores and stale-if-error).
//! - `loop_key`: the loop guard.

use crate::json::{self, Json};
use crate::request::Request;

/// Collapses every whitespace run to one space and trims both ends.
pub fn squash(text: &str) -> String {
    text.split_whitespace().collect::<Vec<_>>().join(" ")
}

/// `squash`, then lowercase.
pub fn fold(text: &str) -> String {
    squash(text).to_lowercase()
}

/// Parameters sorted by name, without `user`, as `name=json` joined by `,`.
pub fn canonical_params(params: &[(String, Json)]) -> String {
    let mut kept: Vec<&(String, Json)> = params.iter().filter(|(n, _)| n != "user").collect();
    kept.sort_by(|a, b| a.0.cmp(&b.0));
    kept.iter().map(|(n, v)| format!("{n}={}", json::write(v))).collect::<Vec<_>>().join(",")
}

fn key_with(model: &str, request: &Request, text: fn(&str) -> String) -> String {
    let mut key = format!("model={model}");
    for m in &request.messages {
        key.push_str(&format!(";{}:{}", m.role, text(&m.content)));
    }
    key.push_str(";params=");
    key.push_str(&canonical_params(&request.params));
    key
}

/// Key of the response cache. `model` is the resolved model name.
pub fn cache_key(model: &str, request: &Request) -> String {
    key_with(model, request, squash)
}

/// Key of the loop guard. `model` is the resolved model name.
pub fn loop_key(model: &str, request: &Request) -> String {
    key_with(model, request, fold)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::request;

    fn req(content: &str, params: &str) -> Request {
        request::parse(&format!(r#"{{"messages":[{{"role":"user","content":"{content}"}}],"params":{{{params}}}}}"#)).unwrap()
    }

    #[test]
    fn whitespace_and_param_order_do_not_matter() {
        assert_eq!(cache_key("m", &req(" hi  there", r#""seed":1,"top_k":2"#)), cache_key("m", &req("hi there", r#""top_k":2,"seed":1"#)));
    }

    #[test]
    fn user_is_left_out() {
        assert_eq!(cache_key("m", &req("hi", r#""user":"a""#)), cache_key("m", &req("hi", "")));
        assert_eq!(loop_key("m", &req("hi", r#""user":"a""#)), loop_key("m", &req("hi", r#""user":"b""#)));
    }

    #[test]
    fn case_matters_for_the_cache_only() {
        assert_ne!(cache_key("m", &req("Hi", "")), cache_key("m", &req("hi", "")));
        assert_eq!(loop_key("m", &req("Hi", "")), loop_key("m", &req("hi", "")));
    }

    #[test]
    fn model_matters() {
        assert_ne!(cache_key("a", &req("hi", "")), cache_key("b", &req("hi", "")));
    }
}
