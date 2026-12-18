# `specs/verification.md`
Conventions shared by all contract files are in README.md in this folder.

Purpose: how this project's real interface is operated; each change's examples then only say what to send and what to expect. Writer: `adopt` creates it, `verify` updates it. Readers: `verify`, `build`.
Shape: `# Verification`, then these fixed `##` headings in order: Real interface, Launch, Authorization, Drive, Observe, Evidence, Tests, Cleanup, Gotchas. Tests holds the commands of the project's automated gate (build, lint, test suite), which `build` runs per task and `verify` runs for regression.
Example (excerpt):
```markdown
## Real interface
The router's public HTTP API, calling real providers.
## Launch
cargo build --release && ./target/release/router --config verify.toml --port 18080
Ready when `curl -s localhost:18080/health` prints `ok`. Confirm `curl -s localhost:18080/version` matches `git rev-parse --short HEAD` and the config path printed at startup is verify.toml.
## Authorization
Keys come from `.env.verify` (git-ignored). Spend cap: 2 USD per run, set in verify.toml. Check a key without printing it: `curl -s -o /dev/null -w '%{http_code}' <models endpoint>` expects 200.
## Observe
Every response carries `x-request-id`; grep that id in `logs/trace.jsonl` to get the upstream request and the trace span.
## Evidence
Strip `authorization` and `x-api-key` headers with `scripts/redact.sh` before saving to specs/changes/<name>/verification/phase-<N>/run-<k>/ (git-ignored, never committed).
## Cleanup
Kill the PID written to verification/scratch/router.pid; never kill by process name.
```
Rules: every section holds commands that exist in this repo, no placeholders; where the interface calls an external service the repo has no stand-in for, a small stand-in may be written inline here, labelled as one, with one line naming the real paths it does not exercise (no new file or dependency in the project's source tree). A command deliberately not attempted is stated as such with its reason and what would unblock it. Updated only when the interface changes or a step fails, in the same PR. No project content is ever hard-coded into the skills.
