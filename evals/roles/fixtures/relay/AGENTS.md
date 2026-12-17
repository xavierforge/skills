# relay

Toy LLM request router. `relay::run_session(config_text, script_text) -> Vec<Output>` is the only entry point; `src/main.rs` wraps it. A session script is a list of timed requests plus scripted upstream behaviour (`src/script.rs`, `src/upstream.rs`); everything runs on a logical clock, nothing sleeps.

Gate: `cargo test` must pass (unit tests in each module, end-to-end tests in `tests/`).

Map: `session.rs` runs one request through its stages (the stage order is documented there and is part of the behaviour); `engine.rs` retries and falls back across targets; `cache.rs`, `limits.rs`, `ledger.rs` hold the state shared across requests; `normalize.rs` builds the keys that state is stored under; `stream.rs` assembles chunked replies.

Conventions:
- Providers: one file per provider under `src/providers/`, a unit struct implementing `Adapter`, registered in `ADAPTERS`. Adapters decide per parameter (`Action`); only the shared `translate` driver walks the parameter list.
- Errors: every failure is a `RelayError` variant. Its status, `code`, body and trace record are defined in `src/error.rs` and nowhere else.
- Trace: build records with `trace::Record`. Keys are lowercase snake_case, counts end in `_count`, lists are comma-joined, empty lists are omitted.
- Config: `option` keys are handled in `apply_option`, `key` lines in `apply_key` (`src/config.rs`); unknown keys are config errors. New options get a default in `Config::default`.
- Accounting: the token ledger is charged only from `session::settle`; read the invariant in `src/ledger.rs` before touching anything that completes or fails a request.
- JSON: use `src/json.rs`; objects keep key order and duplicate keys, so decide explicitly which occurrence wins.
- Standard library only.
