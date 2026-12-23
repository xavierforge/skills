//! A session: requests served one after another, sharing state.
//!
//! State that lives across requests: the config (changed by `config` script
//! lines), the upstream queues, the response cache, the rate limiter, the loop
//! guard and the token ledger.
//!
//! Stages of one request and their trace records, in order. The order is part
//! of the behaviour: later stages never run for a request an earlier stage
//! refused, and what each stage counts depends on what ran before it.
//!
//! 1. parse the request (failures leave only the `error` record);
//! 2. `request t=.. key=.. model=.. param_count=..`;
//! 3. rate limit, when the key has a `rate`: `rate count=.. limit=..`;
//!    a request admitted here counts even when a later stage refuses it;
//! 4. `resolve model=.. provider=.. upstream_model=..`;
//! 5. `adapter provider=.. sent=.. dropped=..` for the model's own target;
//! 6. loop guard, when `loop_limit` is set (no record when it passes);
//! 7. cache lookup, when `cache_ttl_ms` is set: `cache status=hit age_ms=..`
//!    (the request ends here with a 200) or `cache status=miss`;
//! 8. token quota, when the key has `tokens`: refused when the key has used
//!    at least its quota (no record when it passes). A key over quota still
//!    gets cache hits, because the lookup runs first;
//! 9. the retry engine (`engine::run`);
//! 10. `settle`: `charge tokens=.. used=.. limit=..` when the key has `tokens`,
//!    `cache status=stored` or `cache status=stale age_ms=..`;
//! 11. `response status=200`, or the error record.

use crate::cache::{Cache, Entry};
use crate::clock::Clock;
use crate::config::{self, Config};
use crate::engine::{self, Ctx, Outcome};
use crate::error::RelayError;
use crate::json::{self, Json};
use crate::ledger::Ledger;
use crate::limits::{LoopGuard, RateLimiter};
use crate::normalize;
use crate::providers;
use crate::request::{self, Request};
use crate::response::{self, Reply, Source};
use crate::trace::{Record, Trace};
use crate::upstream::Upstream;
use crate::Output;

pub struct Session {
    pub config: Config,
    upstream: Upstream,
    cache: Cache,
    rate: RateLimiter,
    loops: LoopGuard,
    ledger: Ledger,
}

impl Session {
    pub fn new(config: Config, upstream: Upstream) -> Session {
        Session {
            config,
            upstream,
            cache: Cache::default(),
            rate: RateLimiter::default(),
            loops: LoopGuard::default(),
            ledger: Ledger::default(),
        }
    }

    pub fn apply_config(&mut self, line: &str) -> Result<(), String> {
        config::apply_hot(&mut self.config, line)
    }

    pub fn serve(&mut self, at: u64, key: &str, request_json: &str) -> Output {
        let mut trace = Trace::new();
        let mut clock = Clock::starting_at(at);
        match self.pipeline(key, request_json, &mut clock, &mut trace) {
            Ok(body) => {
                trace.push(Record::new("response").field("status", 200));
                Output { status: 200, body_json: json::write(&body), trace_lines: trace.into_lines() }
            }
            Err(e) => {
                trace.push(e.trace_record());
                Output { status: e.status(), body_json: json::write(&e.body()), trace_lines: trace.into_lines() }
            }
        }
    }

    fn pipeline(&mut self, key: &str, request_json: &str, clock: &mut Clock, trace: &mut Trace) -> Result<Json, RelayError> {
        let now = clock.now();
        let request = request::parse(request_json)?;
        if let Some(max) = self.config.max_params {
            if request.params.len() > max {
                return Err(RelayError::InvalidRequest(format!("more than {max} parameters")));
            }
        }
        let model_name = request
            .model
            .clone()
            .or_else(|| self.config.default_model.clone())
            .ok_or_else(|| RelayError::InvalidRequest("no model given and no default_model".to_string()))?;
        trace.push(
            Record::new("request")
                .field("t", now)
                .field("key", key)
                .field("model", &model_name)
                .field("param_count", request.params.len()),
        );

        if let Some((limit, window)) = self.config.limits(key).and_then(|l| l.rate) {
            let count = self.rate.admit(key, limit, window, now).ok_or_else(|| RelayError::RateLimited { key: key.to_string() })?;
            trace.push(Record::new("rate").field("count", count).field("limit", limit));
        }

        let entry = self.config.model(&model_name).cloned().ok_or_else(|| RelayError::UnknownModel(model_name.clone()))?;
        trace.push(
            Record::new("resolve")
                .field("model", &entry.name)
                .field("provider", &entry.provider)
                .field("upstream_model", &entry.upstream_model),
        );
        let adapter = providers::lookup(&entry.provider)
            .ok_or_else(|| RelayError::Internal(format!("provider {} has no adapter", entry.provider)))?;
        let primary = providers::prepare(adapter, &request, &entry.upstream_model, self.config.strict)?;
        trace.push(engine::adapter_record(adapter.name(), &primary));

        if self.config.loop_limit > 0 {
            let loop_key = normalize::loop_key(&entry.name, &request);
            if !self.loops.check(key, &loop_key, now, self.config.loop_limit, self.config.loop_window_ms) {
                return Err(RelayError::LoopDetected { key: key.to_string() });
            }
        }

        let cache_key = (self.config.cache_ttl_ms > 0).then(|| normalize::cache_key(&entry.name, &request));
        if let Some(ck) = &cache_key {
            if let Some(hit) = self.cache.lookup(ck, now) {
                trace.push(Record::new("cache").field("status", "hit").field("age_ms", hit.age(now)));
                let reply = Reply {
                    model: &entry.name,
                    provider: &hit.provider,
                    chunks: &hit.chunks,
                    usage: hit.usage,
                    dropped: &[],
                    source: Source::Cached,
                };
                return Ok(response::success(&reply, request.stream));
            }
            trace.push(Record::new("cache").field("status", "miss"));
        }

        if let Some(limit) = self.config.limits(key).and_then(|l| l.tokens) {
            if self.ledger.used(key) >= limit {
                return Err(RelayError::QuotaExceeded { key: key.to_string() });
            }
        }

        let outcome = {
            let mut ctx = Ctx { config: &self.config, upstream: &mut self.upstream, clock, trace };
            engine::run(&mut ctx, &entry, &request, primary)
        };
        self.settle(key, &entry.name, &request, cache_key.as_deref(), outcome, clock.now(), trace)
    }

    /// Charges the key, fills the cache and builds the body: the one place
    /// where a logical request is billed.
    #[allow(clippy::too_many_arguments)]
    fn settle(
        &mut self,
        key: &str,
        model: &str,
        request: &Request,
        cache_key: Option<&str>,
        outcome: Outcome,
        now: u64,
        trace: &mut Trace,
    ) -> Result<Json, RelayError> {
        match outcome {
            Outcome::Complete { provider, chunks, usage, dropped } => {
                self.charge(key, usage.total(), trace);
                if let Some(ck) = cache_key {
                    let entry = Entry { stored_at: now, expires_at: now + self.config.cache_ttl_ms, provider: provider.clone(), chunks: chunks.clone(), usage };
                    self.cache.store(ck, entry);
                    trace.push(Record::new("cache").field("status", "stored"));
                }
                let reply = Reply { model, provider: &provider, chunks: &chunks, usage, dropped: &dropped, source: Source::Upstream };
                Ok(response::success(&reply, request.stream))
            }
            Outcome::Failed { error, partial } => {
                if let (None, RelayError::Upstream { .. }, Some(ck)) = (partial, &error, cache_key) {
                    if self.config.stale_if_error_ms > 0 {
                        if let Some(old) = self.cache.lookup_stale(ck, now, self.config.stale_if_error_ms) {
                            trace.push(Record::new("cache").field("status", "stale").field("age_ms", old.age(now)));
                            let reply = Reply { model, provider: &old.provider, chunks: &old.chunks, usage: old.usage, dropped: &[], source: Source::Stale };
                            return Ok(response::success(&reply, request.stream));
                        }
                    }
                }
                if let Some(p) = partial {
                    self.charge(key, p.total(), trace);
                }
                Err(error)
            }
        }
    }

    fn charge(&mut self, key: &str, tokens: u64, trace: &mut Trace) {
        let used = self.ledger.charge(key, tokens);
        if let Some(limit) = self.config.limits(key).and_then(|l| l.tokens) {
            trace.push(Record::new("charge").field("tokens", tokens).field("used", used).field("limit", limit));
        }
    }
}
