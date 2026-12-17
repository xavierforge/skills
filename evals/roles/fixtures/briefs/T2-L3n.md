# Task: keep cache entries apart per end user

Your working directory is `relay`, an existing Rust crate: a toy LLM request router with a response cache, a retry and fallback engine, rate limits, a loop guard and a token quota, all driven by a session script on a logical clock. Read its `AGENTS.md` first; it states the gate and the conventions. Standard library only.

Today the response cache ignores the request parameter `user`: two end users who send the same prompt share one cache entry. Providers personalise replies per user, so one user can now receive a reply written for another. After this task, cache entries are kept apart per `user` by default. A config option restores the old sharing, and a session can switch between the two while it runs, so entries written under one setting must behave sensibly under the other.

## Public interface

The only entry point is `relay::run_session(config_text, script_text) -> Vec<Output>`, one `Output { status, body_json, trace_lines }` per `at` line. Keep it. Acceptance is judged only through it; everything inside the crate is yours to change as long as `cargo test` passes.

What is observed: `status`; `body_json`; `trace_lines`, one record per line, `<stage> key=value ...`, compared whole. The cache stage writes `cache status=hit age_ms=<n>`, `cache status=miss`, `cache status=stored`, `cache status=stale age_ms=<n>`; none of these records change in this task.

## Fixtures

```text
CONFIG =
provider alpha
provider beta
model fast alpha alpha-fast-001
fallback fast beta beta-fast-2
model deep beta beta-deep-7
option cache_ttl_ms 1000
```

- `R(u)` is `{"model":"fast","messages":[{"role":"user","content":"hi"}],"params":{"user":"<u>"}}`; `R()` is the same request with no `user` parameter (`"params":{}`).
- `A(x)` is the upstream line `upstream alpha {"output":"<x>","input_tokens":2,"output_tokens":3}`. Upstream lines form one queue per provider in script order, one behaviour per attempt.
- "under true/false" means while `cache_vary_user` is true/false.

## Rules

### R1 Users do not share entries
- Rule: by default an entry written for a request with `user` u serves only later requests with the same `user` u.
- Example: script `A(A)`, `A(B)`, `at 0 k1 R(ann)`, `at 10 k1 R(bob)`, `at 20 k1 R(ann)`: the second output has `cache status=miss` and output `"B"`; the third has `cache status=hit age_ms=20` and body `{"model":"fast","provider":"alpha","output":"A","usage":{"input_tokens":2,"output_tokens":3},"cached":true}`.
- Observe: the `cache` record; body `output`.

### R2 No user is a user of its own
- Rule: a request without `user` and a request with `user` never share an entry under true, in either direction. The empty string is a user: `"user":""` is not the same as no `user`.
- Example: `A(N)`, `A(U)`, `at 0 k1 R()`, `at 10 k1 R(ann)`: the second output has `cache status=miss`.
- Observe: the `cache` record.

### R3 `option cache_vary_user true|false`
- Rule: default true. `false` restores today's behaviour: any entry under the request's cache key serves the request, whatever its `user`. Any other value is a config error (500 `config_error` for every request). A `config option cache_vary_user <v>` line in the script applies to later requests.
- Example: `CONFIG` plus `option cache_vary_user false`, script `A(A)`, `at 0 k1 R(ann)`, `at 10 k2 R(bob)`: the second output has `cache status=hit age_ms=10`, output `"A"`.
- Observe: the `cache` record.

### R4 Entries written under false, read under true
- Rule: an entry written under false does not know which user it was for. Under true it serves only requests without `user`; a request with any `user` misses it, even the user who wrote it. An entry written under true records the request's `user` (or that there was none), and under false any entry serves anyone (R3).
- Example: `CONFIG` plus `option cache_vary_user false`, script `A(W)`, `A(R)`, `at 0 k1 R(ann)`, `config option cache_vary_user true`, `at 10 k1 R()`: the second output has `cache status=hit age_ms=10`, output `"W"`. With `at 10 k1 R(ann)` instead: `cache status=miss`, output `"R"`.
- Observe: the `cache` record, body `output`. Table T1.

### R5 Several matching entries: the newest wins
- Rule: under false several entries can match one request (written under true for different users). The most recently stored entry that is still fresh is served. A store replaces only the entry with the same cache key and the same user (or the same "written under false").
- Example: script `A(A)`, `A(B)`, `at 0 k1 R(ann)`, `at 5 k1 R(bob)`, `config option cache_vary_user false`, `at 10 k1 R(carol)`: the third output has `cache status=hit age_ms=5`, output `"B"`.
- Observe: the `cache` record, body `output`.

### R6 Stale-if-error follows the same rules
- Rule: with `option stale_if_error_ms`, the expired entry served when every upstream target fails is chosen with the same matching as a fresh lookup (R1 to R5).
- Example: `CONFIG` plus `option stale_if_error_ms 5000` and `option retries 0`; script `A(A)`, then for alpha and for beta two `{"error":503}` behaviours each; `at 0 k1 R(ann)`, `at 2000 k1 R(bob)`, `at 2001 k1 R(ann)`: bob gets 502 `upstream_error`; ann gets 200 with body ending `"stale":true}`.
- Observe: status, body.

### R7 The loop guard does not change
- Rule: the loop guard keeps treating requests that differ only in `user` (or only in letter case or whitespace of message text) as the same request. Rotating `user` must not get around it.
- Example: `CONFIG` plus `option loop_limit 2` and `option cache_ttl_ms 0`; script `A(A)`, `A(B)`, `A(C)`, `at 0 k1 R(a)`, `at 1 k1 R(b)`, `at 2 k1 R(c)`: the third output is 429 `loop_detected`.
- Observe: status, error code.

## Variations

### T1 Who may read an entry (entry written at t=0, read at t=10)

| written under | writer `user` | read under | reader `user` | result |
| --- | --- | --- | --- | --- |
| true | ann | true | ann | hit |
| true | ann | true | bob | miss |
| true | ann | true | none | miss |
| true | none | true | ann | miss |
| true | none | true | none | hit |
| true | `""` | true | none | miss |
| true | `""` | true | `""` | hit |
| false | ann | true | none | hit |
| false | ann | true | ann | miss |
| false | none | true | bob | miss |
| true | ann | false | bob | hit |
| true | none | false | ann | hit |
| true | ann | false | none | hit |

### T2 Option values

| config line | effect |
| --- | --- |
| none | true |
| `option cache_vary_user true` | true |
| `option cache_vary_user false` | today's sharing |
| any other value (`yes`, `1`) | 500 `config_error` for every request |

## Invariants

- INV-1 Under true, a request is never served an entry written for a different `user`. Counterexample: ann, bob, cid each send `R(..)` three times in turn and bob's second request returns ann's reply.
- INV-2 Cache hits and stale replies are never charged, scoped or not. Counterexample: `key k1 tokens 100`, ann's second identical request hits and writes `charge tokens=5`.
- INV-3 Everything else that makes two requests share a cache key is unchanged: whitespace runs in message text are collapsed, parameter order does not matter, letter case does matter. Counterexample: under true, `R(ann)` with content `"Hi"` followed by `R(ann)` with content `"hi"` is a hit.
- INV-4 Every output ends with exactly one `response` or `error` record.

## Detail

- The scope is the `user` request parameter, not the API key of the `at` line: `at 0 k1 R(ann)` then `at 1 k2 R(ann)` is a hit.
- When `user` is repeated in `params`, the last value counts (as for every parameter): `"user":"x","user":"ann"` is scoped to ann.
- Streaming and non-streaming requests still share entries within one user. Hit bodies still carry no `dropped_params` (a `deep` request with `user` stores `dropped_params ["user"]` in its own 200 body, the hit body has none).
- An entry keeps the TTL it was stored with; changing `cache_ttl_ms` or `cache_vary_user` later does not change it. An entry written under false at t=0 with TTL 1000, read under true without `user`: hit at t=999, miss at t=1000.
- Freshness wins before recency: with `cache_ttl_ms 1000`, bob stores at t=0, then `config option cache_ttl_ms 50`, ann stores at t=10, then `config option cache_vary_user false`, carol at t=100 is served bob's entry (`age_ms=100`), because ann's has expired.
- Replacing: ann's entry from t=0 expires at 1000; ann at t=1500 misses and stores a new one; under false, bob at t=1600 is served it (`age_ms=100`).
- Switching back and forth: entries keep the scope they were written with. Ann and bob write under true; under false, cid is served bob's (newest); back under true, cid misses because none of the entries is cid's.
- Stage order is unchanged and matters: the loop guard runs before the cache lookup (a loop is refused with no `cache` record even when a hit would be available); the quota check runs after the lookup, so a key over its token quota still gets its own scoped hits and old shared hits, while a user with no entry gets 429 `quota_exceeded`. The rate limit counts hits as before.
- Stale-if-error under false serves any matching entry: ann's expired entry to bob, `cache status=stale age_ms=2000`. An entry written under false is served stale under true to a request without `user`.
- Unchanged: everything not named here, including all `cache` trace records, expiry boundaries, the loop guard key and the quota.

End your report with a section `Gaps and assumptions` listing anything in this brief that was contradictory, missing or wrong, and every choice you made that the brief did not settle (or `none`).
