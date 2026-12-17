//! The one error type of the router.
//!
//! Every variant maps to exactly one HTTP status and one stable `code`. The
//! error body and the error trace record are rendered here and nowhere else.

use crate::json::Json;
use crate::trace::Record;

#[derive(Debug, Clone, PartialEq)]
pub enum RelayError {
    /// The request is not valid JSON or misses a required field.
    InvalidRequest(String),
    /// A known parameter has a value of the wrong type or out of range.
    InvalidParam { param: String, reason: String },
    /// The requested model is not in the config.
    UnknownModel(String),
    /// The provider refuses this parameter (or this value of it).
    ParamRejected { param: String, provider: String },
    /// Strict mode: the provider would drop this parameter.
    ParamDropped { param: String, provider: String },
    /// The API key used up its request rate for the current window.
    RateLimited { key: String },
    /// The API key used up its token quota.
    QuotaExceeded { key: String },
    /// The API key keeps sending the same request.
    LoopDetected { key: String },
    /// Every upstream target failed before any output reached the client.
    Upstream { status: u16 },
    /// A streamed reply broke after the client had received part of it.
    StreamInterrupted { status: u16 },
    /// The config text is invalid.
    Config(String),
    /// The session script is invalid.
    Script(String),
    /// Anything that is the router's own fault, such as an exhausted upstream script.
    Internal(String),
}

impl RelayError {
    pub fn status(&self) -> u16 {
        match self {
            RelayError::InvalidRequest(_) | RelayError::InvalidParam { .. } | RelayError::ParamDropped { .. } => 400,
            RelayError::UnknownModel(_) => 404,
            RelayError::ParamRejected { .. } => 422,
            RelayError::RateLimited { .. } | RelayError::QuotaExceeded { .. } | RelayError::LoopDetected { .. } => 429,
            RelayError::Upstream { .. } | RelayError::StreamInterrupted { .. } => 502,
            RelayError::Config(_) | RelayError::Script(_) | RelayError::Internal(_) => 500,
        }
    }

    pub fn code(&self) -> &'static str {
        match self {
            RelayError::InvalidRequest(_) => "invalid_request",
            RelayError::InvalidParam { .. } => "invalid_param",
            RelayError::UnknownModel(_) => "unknown_model",
            RelayError::ParamRejected { .. } => "param_rejected",
            RelayError::ParamDropped { .. } => "param_dropped",
            RelayError::RateLimited { .. } => "rate_limited",
            RelayError::QuotaExceeded { .. } => "quota_exceeded",
            RelayError::LoopDetected { .. } => "loop_detected",
            RelayError::Upstream { .. } => "upstream_error",
            RelayError::StreamInterrupted { .. } => "stream_interrupted",
            RelayError::Config(_) => "config_error",
            RelayError::Script(_) => "script_error",
            RelayError::Internal(_) => "internal_error",
        }
    }

    /// The parameter an error is about, if any.
    pub fn param(&self) -> Option<&str> {
        match self {
            RelayError::InvalidParam { param, .. }
            | RelayError::ParamRejected { param, .. }
            | RelayError::ParamDropped { param, .. } => Some(param),
            _ => None,
        }
    }

    /// The upstream status behind an upstream failure, if any.
    pub fn upstream_status(&self) -> Option<u16> {
        match self {
            RelayError::Upstream { status } | RelayError::StreamInterrupted { status } => Some(*status),
            _ => None,
        }
    }

    pub fn message(&self) -> String {
        match self {
            RelayError::InvalidRequest(m) => format!("invalid request: {m}"),
            RelayError::InvalidParam { param, reason } => format!("parameter {param}: {reason}"),
            RelayError::UnknownModel(m) => format!("unknown model {m}"),
            RelayError::ParamRejected { param, provider } => {
                format!("provider {provider} does not accept parameter {param}")
            }
            RelayError::ParamDropped { param, provider } => {
                format!("provider {provider} would drop parameter {param} (strict mode)")
            }
            RelayError::RateLimited { key } => format!("key {key} is over its request rate"),
            RelayError::QuotaExceeded { key } => format!("key {key} has no tokens left"),
            RelayError::LoopDetected { key } => format!("key {key} repeats the same request"),
            RelayError::Upstream { status } => format!("upstream answered {status}"),
            RelayError::StreamInterrupted { status } => format!("stream broke with upstream status {status}"),
            RelayError::Config(m) => format!("config: {m}"),
            RelayError::Script(m) => format!("script: {m}"),
            RelayError::Internal(m) => format!("internal: {m}"),
        }
    }

    /// `{"error":{"code":..,"message":..}}`, plus `"param"` when there is one.
    pub fn body(&self) -> Json {
        let mut inner = vec![("code", Json::str(self.code())), ("message", Json::Str(self.message()))];
        if let Some(p) = self.param() {
            inner.push(("param", Json::str(p)));
        }
        Json::object(vec![("error", Json::object(inner))])
    }

    /// `error code=.. status=..`, plus `param=..` or `upstream_status=..` when there is one.
    pub fn trace_record(&self) -> Record {
        let mut rec = Record::new("error").field("code", self.code()).field("status", self.status());
        if let Some(p) = self.param() {
            rec = rec.field("param", p);
        }
        if let Some(s) = self.upstream_status() {
            rec = rec.field("upstream_status", s);
        }
        rec
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn statuses_and_codes() {
        assert_eq!(RelayError::RateLimited { key: "k".into() }.status(), 429);
        assert_eq!(RelayError::StreamInterrupted { status: 503 }.code(), "stream_interrupted");
        assert_eq!(RelayError::Script("x".into()).status(), 500);
    }

    #[test]
    fn upstream_record_carries_status() {
        let r = RelayError::Upstream { status: 503 }.trace_record();
        assert_eq!(r.render(), "error code=upstream_error status=502 upstream_status=503");
    }

    #[test]
    fn param_body() {
        let e = RelayError::ParamRejected { param: "seed".into(), provider: "gamma".into() };
        assert!(crate::json::write(&e.body()).ends_with(r#""param":"seed"}}"#));
    }
}
