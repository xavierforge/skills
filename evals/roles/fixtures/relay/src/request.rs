//! Incoming request parsing and validation.
//!
//! ```json
//! {"model":"fast","messages":[{"role":"user","content":"hi"}],"params":{"temperature":0.5},"stream":true}
//! ```
//!
//! `params` and `stream` are optional. When a parameter name occurs more than
//! once, the request keeps one entry for it: the value of the last occurrence,
//! at the position of the first occurrence. Known parameters are type-checked
//! here; unknown names are kept with any value and left to the adapters.

use crate::error::RelayError;
use crate::json::Json;

/// Parameter names the router knows and validates.
pub const KNOWN_PARAMS: &[&str] = &["temperature", "top_p", "max_tokens", "stop", "seed", "top_k", "user"];

#[derive(Debug, Clone, PartialEq)]
pub struct Message {
    pub role: String,
    pub content: String,
}

#[derive(Debug, Clone, PartialEq)]
pub struct Request {
    /// `None` when the request names no model (the config default applies).
    pub model: Option<String>,
    pub messages: Vec<Message>,
    /// Distinct parameters in first-occurrence order, each with its last value.
    pub params: Vec<(String, Json)>,
    /// The client reads the reply as a stream of chunks.
    pub stream: bool,
}

impl Request {
    pub fn param(&self, name: &str) -> Option<&Json> {
        self.params.iter().find(|(n, _)| n == name).map(|(_, v)| v)
    }
}

pub fn parse(text: &str) -> Result<Request, RelayError> {
    let root = crate::json::parse(text).map_err(RelayError::InvalidRequest)?;
    if root.as_object().is_none() {
        return Err(RelayError::InvalidRequest("body must be an object".to_string()));
    }
    let model = match root.get("model") {
        None => None,
        Some(Json::Str(s)) => Some(s.clone()),
        Some(_) => return Err(RelayError::InvalidRequest("model must be a string".to_string())),
    };
    let messages = parse_messages(root.get("messages"))?;
    let params = match root.get("params") {
        None => Vec::new(),
        Some(Json::Object(pairs)) => collapse(pairs),
        Some(_) => return Err(RelayError::InvalidRequest("params must be an object".to_string())),
    };
    let stream = match root.get("stream") {
        None => false,
        Some(Json::Bool(b)) => *b,
        Some(_) => return Err(RelayError::InvalidRequest("stream must be true or false".to_string())),
    };
    for (name, value) in &params {
        validate_param(name, value)?;
    }
    Ok(Request { model, messages, params, stream })
}

fn parse_messages(value: Option<&Json>) -> Result<Vec<Message>, RelayError> {
    let bad = |m: &str| RelayError::InvalidRequest(m.to_string());
    let items = value.and_then(Json::as_array).ok_or_else(|| bad("messages must be an array"))?;
    if items.is_empty() {
        return Err(bad("messages must not be empty"));
    }
    items
        .iter()
        .map(|item| {
            let role = item.get("role").and_then(Json::as_str).ok_or_else(|| bad("message role missing"))?;
            if !matches!(role, "system" | "user" | "assistant") {
                return Err(bad("message role must be system, user or assistant"));
            }
            let content = item.get("content").and_then(Json::as_str).ok_or_else(|| bad("message content missing"))?;
            Ok(Message { role: role.to_string(), content: content.to_string() })
        })
        .collect()
}

/// Last value wins, at the position of the first occurrence.
fn collapse(pairs: &[(String, Json)]) -> Vec<(String, Json)> {
    let mut out: Vec<(String, Json)> = Vec::new();
    for (name, value) in pairs {
        match out.iter_mut().find(|(n, _)| n == name) {
            Some(slot) => slot.1 = value.clone(),
            None => out.push((name.clone(), value.clone())),
        }
    }
    out
}

fn validate_param(name: &str, value: &Json) -> Result<(), RelayError> {
    let fail = |reason: &str| Err(RelayError::InvalidParam { param: name.to_string(), reason: reason.to_string() });
    match name {
        "temperature" => match value.as_f64() {
            Some(t) if (0.0..=2.0).contains(&t) => Ok(()),
            _ => fail("must be a number from 0 to 2"),
        },
        "top_p" => match value.as_f64() {
            Some(p) if (0.0..=1.0).contains(&p) => Ok(()),
            _ => fail("must be a number from 0 to 1"),
        },
        "max_tokens" | "top_k" => match value.as_i64() {
            Some(n) if n >= 1 => Ok(()),
            _ => fail("must be an integer of at least 1"),
        },
        "seed" => match value.as_i64() {
            Some(_) => Ok(()),
            None => fail("must be an integer"),
        },
        "stop" => match value {
            Json::Str(_) => Ok(()),
            Json::Array(items) if items.iter().all(|i| i.as_str().is_some()) => Ok(()),
            _ => fail("must be a string or an array of strings"),
        },
        "user" => match value {
            Json::Str(_) => Ok(()),
            _ => fail("must be a string"),
        },
        _ => Ok(()),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const MSG: &str = r#""messages":[{"role":"user","content":"hi"}]"#;

    #[test]
    fn parses_model_messages_params() {
        let r = parse(&format!(r#"{{"model":"fast",{MSG},"params":{{"temperature":0.5}}}}"#)).unwrap();
        assert_eq!(r.model.as_deref(), Some("fast"));
        assert_eq!(r.messages.len(), 1);
        assert_eq!(r.params, vec![("temperature".to_string(), Json::Number(0.5))]);
        assert!(!r.stream);
    }

    #[test]
    fn stream_flag() {
        assert!(parse(&format!(r#"{{{MSG},"stream":true}}"#)).unwrap().stream);
        assert_eq!(parse(&format!(r#"{{{MSG},"stream":1}}"#)).unwrap_err().code(), "invalid_request");
    }

    #[test]
    fn duplicate_param_keeps_first_position_last_value() {
        let r = parse(&format!(r#"{{{MSG},"params":{{"seed":1,"top_k":2,"seed":3}}}}"#)).unwrap();
        let names: Vec<&str> = r.params.iter().map(|(n, _)| n.as_str()).collect();
        assert_eq!(names, ["seed", "top_k"]);
        assert_eq!(r.param("seed"), Some(&Json::Number(3.0)));
    }

    #[test]
    fn wrong_param_type_is_invalid_param() {
        let e = parse(&format!(r#"{{{MSG},"params":{{"seed":"x"}}}}"#)).unwrap_err();
        assert_eq!(e.code(), "invalid_param");
        assert_eq!(e.param(), Some("seed"));
    }

    #[test]
    fn unknown_param_accepts_any_value() {
        assert!(parse(&format!(r#"{{{MSG},"params":{{"mood":[1,{{}}]}}}}"#)).is_ok());
    }

    #[test]
    fn empty_messages_is_invalid_request() {
        assert_eq!(parse(r#"{"messages":[]}"#).unwrap_err().code(), "invalid_request");
    }
}
