//! Router config, a line-based text format.
//!
//! ```text
//! # comment
//! provider alpha
//! provider beta
//! model fast alpha alpha-fast-001
//! fallback fast beta beta-fast-2
//! key k1 rate 5 1000
//! key k1 tokens 500
//! option cache_ttl_ms 60000
//! ```
//!
//! - `provider <name>`: enables a provider; the name must be a registered adapter.
//! - `model <name> <provider> <upstream_model>`: the provider must be enabled above.
//! - `fallback <model> <provider> <upstream_model>`: appends a fallback target to a
//!   model declared above; targets are tried in the order of these lines.
//! - `key <name> rate <count> <window_ms>`: at most `count` admitted requests per
//!   fixed window of `window_ms` (windows start at multiples of `window_ms`).
//! - `key <name> tokens <count>`: token quota of the key for the whole session.
//! - `option <key> <value>`: every key is handled in `apply_option`; unknown keys are errors.
//!
//! Blank lines and lines starting with `#` are ignored. Every problem is a
//! `RelayError::Config` naming the line number.
//!
//! A session script may change `option` and `key` lines while it runs
//! (`apply_hot`); providers, models and fallbacks are fixed for the session.

use crate::error::RelayError;
use crate::providers;

#[derive(Debug, Clone, PartialEq)]
pub struct Target {
    pub provider: String,
    pub upstream_model: String,
}

#[derive(Debug, Clone, PartialEq)]
pub struct ModelEntry {
    pub name: String,
    pub provider: String,
    pub upstream_model: String,
    /// Fallback targets in config order.
    pub fallbacks: Vec<Target>,
}

impl ModelEntry {
    /// The model's own target, then its fallbacks in config order.
    pub fn targets(&self) -> Vec<Target> {
        let mut all = vec![Target { provider: self.provider.clone(), upstream_model: self.upstream_model.clone() }];
        all.extend(self.fallbacks.iter().cloned());
        all
    }
}

#[derive(Debug, Clone, PartialEq, Default)]
pub struct KeyLimits {
    /// `(count, window_ms)`.
    pub rate: Option<(u32, u64)>,
    pub tokens: Option<u64>,
}

#[derive(Debug, Clone, PartialEq)]
pub struct Config {
    pub providers: Vec<String>,
    pub models: Vec<ModelEntry>,
    pub keys: Vec<(String, KeyLimits)>,
    /// Model used when the request names none.
    pub default_model: Option<String>,
    /// Upper bound on distinct request parameters; `None` means no limit.
    pub max_params: Option<usize>,
    /// When true, a parameter that would be dropped fails the request instead.
    pub strict: bool,
    /// Retries per target after a retryable failure.
    pub retries: u32,
    /// Wait before the first retry; doubles for each further retry.
    pub backoff_ms: u64,
    /// Upper bound on the total wait of one logical request.
    pub wait_budget_ms: u64,
    /// 0 disables the cache.
    pub cache_ttl_ms: u64,
    /// How long after expiry an entry may still be served when the upstream fails; 0 is off.
    pub stale_if_error_ms: u64,
    /// 0 disables the loop guard.
    pub loop_limit: u32,
    pub loop_window_ms: u64,
}

impl Default for Config {
    fn default() -> Config {
        Config {
            providers: Vec::new(),
            models: Vec::new(),
            keys: Vec::new(),
            default_model: None,
            max_params: None,
            strict: false,
            retries: 1,
            backoff_ms: 100,
            wait_budget_ms: 1000,
            cache_ttl_ms: 0,
            stale_if_error_ms: 0,
            loop_limit: 0,
            loop_window_ms: 10_000,
        }
    }
}

impl Config {
    pub fn model(&self, name: &str) -> Option<&ModelEntry> {
        self.models.iter().find(|m| m.name == name)
    }

    pub fn limits(&self, key: &str) -> Option<&KeyLimits> {
        self.keys.iter().find(|(k, _)| k == key).map(|(_, l)| l)
    }

    fn limits_mut(&mut self, key: &str) -> &mut KeyLimits {
        if let Some(i) = self.keys.iter().position(|(k, _)| k == key) {
            return &mut self.keys[i].1;
        }
        self.keys.push((key.to_string(), KeyLimits::default()));
        &mut self.keys.last_mut().unwrap().1
    }
}

pub fn parse(text: &str) -> Result<Config, RelayError> {
    let mut cfg = Config::default();
    for (idx, raw) in text.lines().enumerate() {
        let line = raw.trim();
        if line.is_empty() || line.starts_with('#') {
            continue;
        }
        apply_line(&mut cfg, line, false).map_err(|m| RelayError::Config(format!("line {}: {m}", idx + 1)))?;
    }
    Ok(cfg)
}

/// Applies one `option` or `key` line to a running config.
pub fn apply_hot(cfg: &mut Config, line: &str) -> Result<(), String> {
    apply_line(cfg, line.trim(), true)
}

fn apply_line(cfg: &mut Config, line: &str, hot: bool) -> Result<(), String> {
    let words: Vec<&str> = line.split_whitespace().collect();
    match words.as_slice() {
        ["option", key, value] => apply_option(cfg, key, value),
        ["key", name, rest @ ..] => apply_key(cfg, name, rest),
        _ if hot => Err("only option and key lines can change during a session".to_string()),
        ["provider", name] => {
            if providers::lookup(name).is_none() {
                return Err(format!("unknown provider {name}"));
            }
            if cfg.providers.iter().any(|p| p == name) {
                return Err(format!("provider {name} listed twice"));
            }
            cfg.providers.push(name.to_string());
            Ok(())
        }
        ["model", name, provider, upstream] => {
            if !cfg.providers.iter().any(|p| p == provider) {
                return Err(format!("provider {provider} is not enabled"));
            }
            if cfg.model(name).is_some() {
                return Err(format!("model {name} listed twice"));
            }
            cfg.models.push(ModelEntry {
                name: name.to_string(),
                provider: provider.to_string(),
                upstream_model: upstream.to_string(),
                fallbacks: Vec::new(),
            });
            Ok(())
        }
        ["fallback", model, provider, upstream] => {
            if !cfg.providers.iter().any(|p| p == provider) {
                return Err(format!("provider {provider} is not enabled"));
            }
            let entry = cfg.models.iter_mut().find(|m| m.name == *model).ok_or(format!("model {model} is not declared"))?;
            entry.fallbacks.push(Target { provider: provider.to_string(), upstream_model: upstream.to_string() });
            Ok(())
        }
        _ => Err("expected provider, model, fallback, key or option".to_string()),
    }
}

fn number(key: &str, value: &str) -> Result<u64, String> {
    value.parse::<u64>().map_err(|_| format!("{key} must be a number, got {value}"))
}

fn apply_key(cfg: &mut Config, name: &str, rest: &[&str]) -> Result<(), String> {
    match rest {
        ["rate", count, window] => {
            let count = number("rate count", count)?;
            let window = number("rate window", window)?;
            if count == 0 || window == 0 {
                return Err("rate count and window must be at least 1".to_string());
            }
            cfg.limits_mut(name).rate = Some((count as u32, window));
        }
        ["tokens", count] => {
            cfg.limits_mut(name).tokens = Some(number("tokens", count)?);
        }
        _ => return Err(format!("key {name}: expected rate <count> <window_ms> or tokens <count>")),
    }
    Ok(())
}

fn apply_option(cfg: &mut Config, key: &str, value: &str) -> Result<(), String> {
    match key {
        "default_model" => cfg.default_model = Some(value.to_string()),
        "max_params" => cfg.max_params = Some(number(key, value)? as usize),
        "strict" => {
            cfg.strict = match value {
                "true" => true,
                "false" => false,
                _ => return Err(format!("strict must be true or false, got {value}")),
            }
        }
        "retries" => cfg.retries = number(key, value)? as u32,
        "backoff_ms" => cfg.backoff_ms = number(key, value)?,
        "wait_budget_ms" => cfg.wait_budget_ms = number(key, value)?,
        "cache_ttl_ms" => cfg.cache_ttl_ms = number(key, value)?,
        "stale_if_error_ms" => cfg.stale_if_error_ms = number(key, value)?,
        "loop_limit" => cfg.loop_limit = number(key, value)? as u32,
        "loop_window_ms" => {
            let w = number(key, value)?;
            if w == 0 {
                return Err("loop_window_ms must be at least 1".to_string());
            }
            cfg.loop_window_ms = w;
        }
        _ => return Err(format!("unknown option {key}")),
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    const SAMPLE: &str = "# sample\nprovider alpha\nprovider beta\n\nmodel fast alpha alpha-fast-001\nmodel deep beta beta-deep-7\nfallback fast beta beta-fast-2\noption default_model fast\noption max_params 4\nkey k1 rate 2 1000\nkey k1 tokens 50\n";

    #[test]
    fn parses_sample() {
        let cfg = parse(SAMPLE).unwrap();
        assert_eq!(cfg.providers, ["alpha", "beta"]);
        assert_eq!(cfg.model("deep").unwrap().upstream_model, "beta-deep-7");
        assert_eq!(cfg.default_model.as_deref(), Some("fast"));
        assert_eq!(cfg.max_params, Some(4));
        let targets = cfg.model("fast").unwrap().targets();
        assert_eq!(targets.len(), 2);
        assert_eq!(targets[1].provider, "beta");
        assert_eq!(cfg.limits("k1"), Some(&KeyLimits { rate: Some((2, 1000)), tokens: Some(50) }));
    }

    #[test]
    fn defaults() {
        let cfg = parse("").unwrap();
        assert_eq!((cfg.retries, cfg.backoff_ms, cfg.wait_budget_ms), (1, 100, 1000));
        assert_eq!(cfg.cache_ttl_ms, 0);
        assert_eq!(cfg.loop_limit, 0);
    }

    #[test]
    fn unknown_provider_is_an_error() {
        assert!(matches!(parse("provider zeta"), Err(RelayError::Config(_))));
    }

    #[test]
    fn fallback_needs_declared_model() {
        assert!(parse("provider alpha\nfallback fast alpha a1").is_err());
    }

    #[test]
    fn unknown_option_is_an_error() {
        let e = parse("option colour blue").unwrap_err();
        assert_eq!(e, RelayError::Config("line 1: unknown option colour".to_string()));
    }

    #[test]
    fn strict_option() {
        assert!(!parse("").unwrap().strict);
        assert!(parse("option strict true").unwrap().strict);
        assert!(parse("option strict yes").is_err());
    }

    #[test]
    fn hot_lines_are_limited() {
        let mut cfg = parse(SAMPLE).unwrap();
        apply_hot(&mut cfg, "option cache_ttl_ms 5").unwrap();
        apply_hot(&mut cfg, "key k1 tokens 9").unwrap();
        assert_eq!(cfg.cache_ttl_ms, 5);
        assert_eq!(cfg.limits("k1").unwrap().tokens, Some(9));
        assert_eq!(cfg.limits("k1").unwrap().rate, Some((2, 1000)));
        assert!(apply_hot(&mut cfg, "provider gamma").is_err());
    }
}
