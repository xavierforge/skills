//! Retry and fallback across a model's targets.
//!
//! Targets are tried in config order: the model's own provider first, then each
//! `fallback` line. A fallback target is translated before its first attempt;
//! when its adapter rejects a parameter (or, in strict mode, would drop one) the
//! target is skipped.
//!
//! A failure is retryable when the upstream status is 429, 500, 502, 503 or
//! 504. A retryable failure is retried on the same target up to `retries` times;
//! the n-th retry waits `backoff_ms * 2^(n-1)` on the logical clock first. Each
//! target gets the full `wait_budget_ms`: moving to a fallback starts a fresh
//! budget. When a wait would exceed the budget, the target is given up and the
//! engine moves on. Any other upstream status ends the request at once.
//!
//! A streaming request whose reply breaks after at least one chunk reached the
//! client is never retried or failed over: the client already holds part of a
//! reply. A non-streaming request sees nothing until the reply is complete, so
//! for it a broken reply is an ordinary failure with the break's status.
//!
//! Trace records written here, per target and attempt:
//! `fallback from=.. to=..`, then `adapter ..` or `skip provider=.. code=.. param=..`,
//! `attempt provider=.. try=.. status=ok|error|interrupted ..`, `wait ms=.. total_ms=..`.

use crate::clock::Clock;
use crate::config::{Config, ModelEntry};
use crate::error::RelayError;
use crate::providers::{self, UpstreamRequest};
use crate::request::Request;
use crate::stream::Assembler;
use crate::trace::{Record, Trace};
use crate::upstream::{Behaviour, Upstream, Usage};

pub const RETRYABLE: &[u16] = &[429, 500, 502, 503, 504];

pub struct Ctx<'a> {
    pub config: &'a Config,
    pub upstream: &'a mut Upstream,
    pub clock: &'a mut Clock,
    pub trace: &'a mut Trace,
}

#[derive(Debug, Clone, PartialEq)]
pub enum Outcome {
    /// A complete reply from `provider`.
    Complete { provider: String, chunks: Vec<String>, usage: Usage, dropped: Vec<String> },
    /// The request failed. `partial` is set when the client received part of a
    /// streamed reply: the usage the broken attempt reported.
    Failed { error: RelayError, partial: Option<Usage> },
}

pub fn adapter_record(provider: &str, translated: &UpstreamRequest) -> Record {
    Record::new("adapter").field("provider", provider).list("sent", &translated.sent).list("dropped", &translated.dropped)
}

/// Runs the attempts of one logical request. `primary` is the translation for
/// the model's own target, already checked and traced by the caller.
pub fn run(ctx: &mut Ctx, entry: &ModelEntry, request: &Request, primary: UpstreamRequest) -> Outcome {
    let targets = entry.targets();
    let mut last_status = 502;
    let mut last_provider = entry.provider.clone();
    let mut waited = 0u64;
    for (index, target) in targets.iter().enumerate() {
        let translated = if index == 0 {
            primary.clone()
        } else {
            ctx.trace.push(Record::new("fallback").field("from", &last_provider).field("to", &target.provider));
            let adapter = match providers::lookup(&target.provider) {
                Some(a) => a,
                None => return Outcome::Failed { error: RelayError::Internal(format!("no adapter {}", target.provider)), partial: None },
            };
            match providers::prepare(adapter, request, &target.upstream_model, ctx.config.strict) {
                Ok(t) => {
                    ctx.trace.push(adapter_record(&target.provider, &t));
                    t
                }
                Err(e) => {
                    let mut skip = Record::new("skip").field("provider", &target.provider).field("code", e.code());
                    if let Some(p) = e.param() {
                        skip = skip.field("param", p);
                    }
                    ctx.trace.push(skip);
                    continue;
                }
            }
        };
        last_provider = target.provider.clone();
        let mut tries = 0u32;
        loop {
            tries += 1;
            let behaviour = match ctx.upstream.next(&target.provider) {
                Some(b) => b,
                None => {
                    let msg = format!("no scripted behaviour left for {}", target.provider);
                    return Outcome::Failed { error: RelayError::Internal(msg), partial: None };
                }
            };
            let attempt = Record::new("attempt").field("provider", &target.provider).field("try", tries);
            let status = match behaviour {
                Behaviour::Reply { chunks, usage } => {
                    let mut asm = Assembler::new();
                    asm.absorb(&chunks, usage);
                    ctx.trace.push(
                        attempt
                            .field("status", "ok")
                            .field("chunk_count", asm.chunks().len())
                            .field("bytes", asm.delivered_len())
                            .field("input_tokens", usage.input_tokens)
                            .field("output_tokens", usage.output_tokens),
                    );
                    return Outcome::Complete {
                        provider: target.provider.clone(),
                        chunks: asm.chunks().to_vec(),
                        usage: asm.usage(),
                        dropped: translated.dropped,
                    };
                }
                Behaviour::Broken { chunks, status, usage } if request.stream => {
                    let mut asm = Assembler::new();
                    asm.absorb(&chunks, usage);
                    ctx.trace.push(
                        attempt
                            .field("status", "interrupted")
                            .field("code", status)
                            .field("chunk_count", asm.chunks().len())
                            .field("bytes", asm.delivered_len()),
                    );
                    return Outcome::Failed { error: RelayError::StreamInterrupted { status }, partial: Some(asm.usage()) };
                }
                Behaviour::Error { status } | Behaviour::Broken { status, .. } => {
                    ctx.trace.push(attempt.field("status", "error").field("code", status));
                    status
                }
            };
            last_status = status;
            if !RETRYABLE.contains(&status) {
                return Outcome::Failed { error: RelayError::Upstream { status }, partial: None };
            }
            if tries > ctx.config.retries {
                break;
            }
            let wait = ctx.config.backoff_ms.saturating_mul(1 << (tries - 1).min(30));
            if waited + wait > ctx.config.wait_budget_ms {
                break;
            }
            waited += wait;
            ctx.clock.advance(wait);
            ctx.trace.push(Record::new("wait").field("ms", wait).field("total_ms", waited));
        }
    }
    Outcome::Failed { error: RelayError::Upstream { status: last_status }, partial: None }
}
