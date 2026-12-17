# Task: recover broken streams on the next target

Your working directory is `relay`, an existing Rust crate: a toy LLM request router with a response cache, a retry and fallback engine, rate limits and a token quota, all driven by a session script on a logical clock. Read its `AGENTS.md` first; it states the gate and the conventions. Standard library only.

Today, when the reply of a streaming request breaks after the client already received some chunks, the request ends with 502 `stream_interrupted`, even when the model has fallback targets left. After this task the router continues the reply on the next target, without sending the client anything twice.

## Public interface

The only entry point is `relay::run_session(config_text, script_text) -> Vec<Output>`, one `Output { status, body_json, trace_lines }` per `at` line. Keep it. Acceptance is judged only through it; everything inside the crate is yours to change as long as `cargo test` passes.

What is observed: `status`; `body_json` (a 200 body is `{"model":..,"provider":..,"output":..,"usage":{..}}` plus `chunks` for streaming requests, `dropped_params`, `cached`, `stale` when they apply; an error body is `{"error":{"code":..,"message":..}}`, `message` is never checked); `trace_lines`, one record per line, `<stage> key=value ...`. Records are compared whole, so field order inside a record matters.

## Fixtures

```text
CONFIG =
provider alpha
provider beta
provider gamma
model fast alpha alpha-fast-001
fallback fast beta beta-fast-2
fallback fast gamma gamma-fast-3
model solo alpha alpha-solo-1
```

- `S` is the streaming request `{"model":"fast","messages":[{"role":"user","content":"hi"}],"stream":true}`.
- `BREAK(chunks, status, in, out)` is the upstream behaviour `{"chunks":[..],"fail":<status>,"input_tokens":<in>,"output_tokens":<out>}`: the provider sends those chunks, then fails.
- `REPLY(chunks, in, out)` is `{"chunks":[..],"input_tokens":<in>,"output_tokens":<out>}`.
- Unless an example says otherwise, the script is: `upstream alpha BREAK(["Hel","lo"],503,3,2)`, then the listed `upstream` lines, then `at 0 k1 S`.

## Rules

### R1 A broken stream continues on the next target
- Rule: for a streaming request, when an attempt breaks after at least one chunk reached the client, the broken target is not retried. If recoveries are left (R5) and the model has a later target, the router writes a `recover` record and continues on the next target exactly like a fallback. The client keeps what it has.
- Example: `upstream beta REPLY(["Hello"," world"],4,7)` gives status 200, body `{"model":"fast","provider":"beta","output":"Hello world","usage":{"input_tokens":4,"output_tokens":7},"chunks":["Hel","lo"," world"]}` and trace:
  ```text
  request t=0 key=k1 model=fast param_count=0
  resolve model=fast provider=alpha upstream_model=alpha-fast-001
  adapter provider=alpha
  attempt provider=alpha try=1 status=interrupted code=503 chunk_count=2 bytes=5
  recover from=alpha delivered_chars=5 count=1
  fallback from=alpha to=beta
  adapter provider=beta
  attempt provider=beta try=1 status=ok chunk_count=2 bytes=11 input_tokens=4 output_tokens=7
  response status=200
  ```
- Observe: body; trace. `recover` comes right after the broken attempt and before `fallback`. `delivered_chars` is the number of characters (not bytes) the client holds; `count` is the number of recoveries so far in this request, this one included.

### R2 The new reply starts over; only what is new is delivered
- Rule: the recovery target answers with the whole reply from the start. The router walks its chunks in order: the part that covers text the client already holds is checked against that text and not delivered; the rest is delivered. A chunk that straddles the boundary is cut, and only its new part is delivered; an empty new part is not delivered. The body's `chunks` are everything delivered, in order; `output` is their concatenation.
- Example: `upstream beta REPLY(["Hel","lo wor","ld"],1,1)` gives `chunks` `["Hel","lo"," wor","ld"]`, `output` `"Hello world"`.
- Observe: body `chunks` and `output`. Table T1.

### R3 A reply that disagrees ends the request
- Rule: if the new reply's text disagrees with what the client holds (any differing character, case included), or the new reply completes before it has covered all of it, the attempt is recorded with `status=diverged` and the request ends: 502 `stream_interrupted`. No further retry, fallback or recovery.
- Example: `upstream beta REPLY(["Help me"],1,1)` gives status 502 and the last two trace lines `attempt provider=beta try=1 status=diverged chunk_count=1 bytes=7` and `error code=stream_interrupted status=502 upstream_status=503`.
- Observe: status, last two trace lines.

### R4 Once anything was delivered, every failure is `stream_interrupted`
- Rule: after the first delivered chunk, a request that fails for any upstream reason (all later targets fail, a non-retryable status, recoveries used up, divergence) ends with 502 `stream_interrupted`, never `upstream_error`, and never with a stale cache reply. `upstream_status` is the status of the most recent upstream failure seen in the request.
- Example: `upstream beta {"error":400}` and `upstream gamma REPLY(["Hello world"],4,7)` give status 502 and last trace line `error code=stream_interrupted status=502 upstream_status=400` (400 is not retryable, so gamma is not tried).
- Observe: status, last trace line.

### R5 `option stream_recovery <n>` bounds it
- Rule: `n` is how many recoveries one request may make. Default 1. 0 turns recovery off and gives today's behaviour. With recoveries used up, a further break is final.
- Example: config `CONFIG` plus `option stream_recovery 0`, `upstream beta REPLY(["Hello world"],4,7)` gives status 502 and trace lines 4 and 5 `attempt provider=alpha try=1 status=interrupted code=503 chunk_count=2 bytes=5`, `error code=stream_interrupted status=502 upstream_status=503`.
- Observe: status, trace. Table T2.

### R6 Usage and quota count the completing reply once
- Rule: a recovered 200 reports the `usage` of the attempt that completed, nothing added from broken attempts, and the key is charged exactly that, once. A request that ends `stream_interrupted` after one or more recoveries is charged the partial usage of the last broken attempt only.
- Example: `CONFIG` plus `key k1 tokens 100`, `upstream beta REPLY(["Hello world"],4,7)`: body `usage` `{"input_tokens":4,"output_tokens":7}`, exactly one `charge` record, `charge tokens=11 used=11 limit=100`. With `upstream beta BREAK(["Hello w"],502,4,5)` instead (default `stream_recovery` 1): status 502 and exactly one `charge tokens=9 used=9 limit=100`.
- Observe: body `usage`; `charge` records.

### R7 The cache stores the recovered reply
- Rule: a recovered 200 is a complete reply and is stored like any other (under the request's key, at the time the request completes), with the chunks as delivered and the completing provider. A request that ends `stream_interrupted` stores nothing.
- Example: `CONFIG` plus `option cache_ttl_ms 1000`, `upstream beta REPLY(["Hello world"],4,7)`, and a second `at 10 k1 S`: the first output has `cache status=stored`; the second has trace lines 4 and 5 `cache status=hit age_ms=10`, `response status=200` and body `{"model":"fast","provider":"beta","output":"Hello world","usage":{"input_tokens":4,"output_tokens":7},"chunks":["Hel","lo"," world"],"cached":true}`.
- Observe: both outputs.

## Variations

### T1 What a recovery reply delivers (client holds "Hel","lo")

| beta reply chunks | outcome | body `chunks` |
| --- | --- | --- |
| `["Hello world"]` | 200 | `["Hel","lo"," world"]` |
| `["He","llo"," world"]` | 200 | `["Hel","lo"," world"]` |
| `["Hel","lo wor","ld"]` | 200 | `["Hel","lo"," wor","ld"]` |
| `["Hello"]` | 200, output `"Hello"` | `["Hel","lo"]` |
| `["Hello",""," x"]` | 200 | `["Hel","lo"," x"]` |
| `["Help me"]` | 502 diverged | none |
| `["Hel"]` (complete, too short) | 502 diverged | none |
| `["hello world"]` | 502 diverged | none |

### T2 Option values

| config line | effect |
| --- | --- |
| none | 1 recovery |
| `option stream_recovery 0` | recovery off |
| `option stream_recovery 3` | up to 3 recoveries (as many as later targets allow) |
| any non-number, or negative | 500 `config_error` for every request |
| `config option stream_recovery <n>` in the script | applies to later requests |

### T3 First failure on the recovery target

| beta behaviours | outcome |
| --- | --- |
| `{"error":503}` then `REPLY(["Hello world"],4,7)` | retried like any target: `attempt provider=beta try=1 status=error code=503`, `wait ms=100 total_ms=100`, `attempt provider=beta try=2 status=ok ...`; 200 |
| `{"error":400}` | ends at once, 502 `stream_interrupted`, `upstream_status=400` |
| `{"error":503}`, `{"error":502}`, then gamma `REPLY(["Hello world"],4,7)` | beta given up, `fallback from=beta to=gamma`, 200 from gamma, still one `recover` record |
| all later targets fail before any chunk | 502 `stream_interrupted`, `upstream_status` of the last failure |

## Invariants

- INV-1 `output` equals the concatenation of `chunks`, and no text is delivered twice. Counterexample: client holds `"Hel","lo"`, beta sends `["Hello world"]`, body `chunks` `["Hel","lo","Hello world"]`.
- INV-2 The key's charge equals the body `usage` (input plus output) of a 200, once. Counterexample: alpha broke billing 3+2, beta completed with 4+7, `charge tokens=16`.
- INV-3 The number of `recover` records never exceeds `stream_recovery`. Counterexample: `stream_recovery 1`, beta also breaks, a second `recover from=beta`.
- INV-4 Every output ends with exactly one `response` or `error` record.
- INV-5 The cache only holds complete replies. Counterexample: `stream_recovery 0`, a break, then the same request hits a cached `"Hello"`.

## Detail

- Applies only to `"stream":true` requests. A non-streaming request is unchanged: a broken reply is an ordinary failure with the break's status (retried, then fallback), and no `recover` record is ever written for it.
- A break with no chunks (`{"chunks":[],"fail":503}`) is an ordinary error, not an interruption.
- No `recover` record when there is no later target (model `solo`, or the break is on the last target) or when recoveries are used up; that break is final, as today.
- A recovery reply may itself break. If it breaks after covering part of the held text (all of it matching) or after delivering new text, that is a further interruption: with recoveries left it recovers again (`count` 2, `delivered_chars` now including what it delivered); otherwise the request ends. Example with `option stream_recovery 2`: beta `BREAK(["Hello"," wo"],502,4,5)`, gamma `REPLY(["Hello world!"],6,8)` gives `recover from=alpha delivered_chars=5 count=1`, `recover from=beta delivered_chars=8 count=2`, body `chunks` `["Hel","lo"," wo","rld!"]`, `provider` `"gamma"`, `usage` 6/8. A beta `BREAK(["He"],502,1,1)` that delivered nothing new still counts as a recovery.
- A diverged reply is never followed by another recovery, even when recoveries and targets are left.
- `delivered_chars` and the cut in R2 work on characters: client holds `"Grü","ße"` (7 bytes), so `recover from=alpha delivered_chars=5 count=1`; beta `["Grüße!"]` delivers `"!"`. Client holds `"né"`, beta `["née","s"]` gives `chunks` `["né","e","s"]`.
- The recovery target is a fallback target, with everything that implies: it is translated first, so a target that rejects a parameter (or, with `option strict true`, would drop one) is skipped with the usual `skip` record and the next one is tried; `fallback from=` names the last provider actually attempted. Example: `S` with `"params":{"max_tokens":5000}` and gamma `REPLY(["Hello world"],4,7)` gives, after the interrupted attempt, `recover from=alpha delivered_chars=5 count=1`, `fallback from=alpha to=beta`, `skip provider=beta code=param_rejected param=max_tokens`, `fallback from=alpha to=gamma`, `adapter provider=gamma sent=max_output_tokens`. `dropped_params` of a recovered 200 are those of the target that completed: with `"params":{"user":"u1"}` (alpha sends `user`, beta drops it) the body ends `"chunks":["Hel","lo"," world"],"dropped_params":["user"]}`.
- Waits: one `wait_budget_ms` covers the whole request, recoveries included; a recovery does not start a fresh budget. Example: `option retries 2`, `option wait_budget_ms 150`, alpha `{"error":503}` then the standard break, beta `{"error":503}` then `REPLY(["Hello world"],4,7)`, gamma `REPLY(["Hello!"],1,1)`: alpha's retry waited 100, beta's retry would need 100 more (200 > 150), so beta is given up and gamma completes; the only `wait` record is `wait ms=100 total_ms=100`.
- A recovered entry is stored at the time the request completes: if beta first fails 503 and its retry completes after a 100 ms wait, the entry exists from t=100; a request at t=50 misses, one at t=150 hits with `age_ms=50`.
- Rate limit, loop guard and quota check still run once per logical request, before the engine; a recovery does not count as another request. Each attempt consumes exactly one scripted behaviour of its provider.
- Unchanged: everything not named here, including all records, bodies and codes of requests that never deliver a chunk and then fail, and stale-if-error for requests that delivered nothing.

End your report with a section `Gaps and assumptions` listing anything in this brief that was contradictory, missing or wrong, and every choice you made that the brief did not settle (or `none`).
