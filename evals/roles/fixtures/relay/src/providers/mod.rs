//! Provider adapters.
//!
//! An adapter decides, one parameter at a time, what happens to each request
//! parameter (`Action`), and shapes the upstream body. The shared `translate`
//! driver walks the request parameters in request order and applies those
//! decisions; adapters never walk the parameter list themselves.
//!
//! To add a provider: write `providers/<name>.rs` with a unit struct that
//! implements `Adapter`, declare the module below and add it to `ADAPTERS`.
//! A provider only becomes usable in a config once it is in `ADAPTERS`.

pub mod alpha;
pub mod beta;
pub mod gamma;

use crate::error::RelayError;
use crate::json::Json;
use crate::request::{Message, Request};

/// What an adapter does with one request parameter.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Action {
    /// Sent upstream under this name, value unchanged.
    Send(&'static str),
    /// Not sent upstream; reported as dropped.
    Drop,
    /// The whole request fails with `RelayError::ParamRejected`.
    Reject,
}

pub trait Adapter: Sync {
    /// The name used in config `provider` lines and in trace records.
    fn name(&self) -> &'static str;

    /// Decides what happens to one parameter, given its (last) value.
    fn action(&self, param: &str, value: &Json) -> Action;

    /// Wraps messages and translated parameters into this provider's body.
    fn body(&self, upstream_model: &str, messages: &[Message], params: Vec<(String, Json)>) -> Json;
}

static ADAPTERS: &[&dyn Adapter] = &[&alpha::Alpha, &beta::Beta, &gamma::Gamma];

pub fn lookup(name: &str) -> Option<&'static dyn Adapter> {
    ADAPTERS.iter().copied().find(|a| a.name() == name)
}

/// The translated request as it goes upstream.
#[derive(Debug, Clone, PartialEq)]
pub struct UpstreamRequest {
    pub body: Json,
    /// Upstream parameter names, in request order.
    pub sent: Vec<String>,
    /// Request names of dropped parameters, in request order.
    pub dropped: Vec<String>,
}

pub fn translate(adapter: &dyn Adapter, request: &Request, upstream_model: &str) -> Result<UpstreamRequest, RelayError> {
    let mut params = Vec::new();
    let mut sent = Vec::new();
    let mut dropped = Vec::new();
    for (name, value) in &request.params {
        match adapter.action(name, value) {
            Action::Send(upstream_name) => {
                params.push((upstream_name.to_string(), value.clone()));
                sent.push(upstream_name.to_string());
            }
            Action::Drop => dropped.push(name.clone()),
            Action::Reject => {
                return Err(RelayError::ParamRejected { param: name.clone(), provider: adapter.name().to_string() });
            }
        }
    }
    let body = adapter.body(upstream_model, &request.messages, params);
    Ok(UpstreamRequest { body, sent, dropped })
}

/// `translate`, then the strict-mode check: with `strict`, the first dropped
/// parameter (in request order) fails the translation with `ParamDropped`.
pub fn prepare(adapter: &dyn Adapter, request: &Request, upstream_model: &str, strict: bool) -> Result<UpstreamRequest, RelayError> {
    let translated = translate(adapter, request, upstream_model)?;
    if strict {
        if let Some(first) = translated.dropped.first() {
            return Err(RelayError::ParamDropped { param: first.clone(), provider: adapter.name().to_string() });
        }
    }
    Ok(translated)
}

/// `[{"role":..,"content":..}, ...]`, the message shape most providers share.
pub fn role_content_messages(messages: &[Message]) -> Json {
    Json::Array(
        messages
            .iter()
            .map(|m| Json::object(vec![("role", Json::str(&m.role)), ("content", Json::str(&m.content))]))
            .collect(),
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn registry_knows_all_providers() {
        assert!(lookup("alpha").is_some());
        assert!(lookup("beta").is_some());
        assert!(lookup("gamma").is_some());
        assert!(lookup("delta").is_none());
    }
}
