#!/usr/bin/env bash
# Role capability eval: can the model a role is pinned to do that role's job?
# Runs the role headless on fixed Rust tasks with hidden tests and records one
# JSON line per cell. See evals/roles/README.md.
#
# Usage:
#   run_role_eval.sh <role> [--executor claude|codex] [--model <id>] [--effort <level>]
#                    [--tasks T1,T2] [--levels L2,L1] [--smoke] [--dry-run]
#     <role>       too-te | sai-hu (implementers) | kiam-tsa (verifier)
#     --executor   CLI that runs the role (default claude)
#     --model      candidate model id; default is the model pinned in the
#                  role's source file (agents/claude/<role>.md or agents/codex/<role>.toml)
#     --effort     candidate effort; default is the role file's (codex toml), none for claude
#     --tasks      tasks to run (default T1,T2)
#     --levels     brief levels for implementer cells (default L2,L1); a verifier
#                  always gets the brief level named in fixtures/verifier-set.json
#     --smoke      exactly one cell (implementer: T2 at L2; verifier: the first T2 mutant)
#     --dry-run    print the resolved role, the cells and the exact commands; no model call
#
# Environment:
#   ROLE_EVAL_WORK         where working copies go (default ${TMPDIR:-/tmp}/role-eval; must be outside the repo)
#   ROLE_EVAL_RESULTS_DIR  where result files go (default evals/roles/results)
#   ROLE_EVAL_TIMEOUT      seconds per executor call (default 1800)
#   ROLE_EVAL_CLAUDE_BIN, ROLE_EVAL_CODEX_BIN   executor binaries (tests point these at fakes)
#
# Execution discipline (evals/EVALUATION.md "Execution discipline"), enforced
# here: subscription only (the vendor's API key variables must be unset),
# strictly serial, at most MAX_CELLS cells per invocation, stdin closed for
# every CLI call, and an immediate stop with no retry on an auth failure, rate
# limit or usage limit. Run it in the main loop, never inside a subagent.
set -euo pipefail

ROLES_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$ROLES_DIR/../.." && pwd)"
LIB="$ROLES_DIR/roles_lib.py"
MAX_CELLS=12
# A lower cap may be set (tests use it); a higher one is ignored.
if [ -n "${ROLE_EVAL_MAX_CELLS:-}" ] && [ "$ROLE_EVAL_MAX_CELLS" -lt "$MAX_CELLS" ]; then MAX_CELLS="$ROLE_EVAL_MAX_CELLS"; fi
EXEC_TIMEOUT="${ROLE_EVAL_TIMEOUT:-1800}"
CLAUDE_BIN="${ROLE_EVAL_CLAUDE_BIN:-claude}"
CODEX_BIN="${ROLE_EVAL_CODEX_BIN:-codex}"

die()  { echo "ABORT: $*" >&2; exit 1; }
note() { echo ">> $*"; }
usage() { sed -n '5,19p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 2; }

# ---------------------------------------------------------------------------
# Executor adapters. Contract, one function per executor, named exec_<name>:
#   exec_<name> <workdir> <model> <effort> <prompt_file> <out_dir>
#   - runs the CLI headless inside <workdir>, all approvals bypassed (the
#     working copy is a throwaway), stdin closed (< /dev/null), wrapped in
#     `timeout $EXEC_TIMEOUT`, with the vendor's API key variables removed;
#   - writes <out_dir>/stream.jsonl (raw stdout), <out_dir>/stderr.log and
#     <out_dir>/final.txt (the closing message);
#   - sets ADAPTER_SCAN to "flagged" when stderr or the stream shows an auth
#     failure, rate limit or usage limit, else "clean";
#   - returns the CLI's exit code;
#   - when DRY=1, prints the exact command instead of running it and returns 0.
# Add a parser branch for the new executor in roles_lib.py (limits, usage,
# final) and its API key variables in guard_vars. Never add an adapter you
# have not run once end to end. Adapters must not toggle `set -e`: the caller
# runs them under `|| rc=$?` and a toggle would leak into the main loop.
# ---------------------------------------------------------------------------
guard_vars() {
  case "$1" in
    claude) echo "ANTHROPIC_API_KEY ANTHROPIC_AUTH_TOKEN ANTHROPIC_BASE_URL" ;;
    codex)  echo "OPENAI_API_KEY OPENAI_BASE_URL" ;;
  esac
}

scan_limits() { # <executor> <out_dir> -> sets ADAPTER_SCAN
  local ex="$1" out="$2" msg="" wrc
  ADAPTER_SCAN="clean"
  if grep -qiE '(rate.?limit|usage limit|quota|unauthor)|\b(401|429)\b' "$out/stderr.log"; then
    ADAPTER_SCAN="flagged"; return
  fi
  wrc=0; msg="$(python3 "$LIB" limits "$ex" "$out/stream.jsonl")" || wrc=$?
  if [ $wrc -eq 0 ]; then ADAPTER_SCAN="flagged"; note "stream limit/auth event: $msg"
  elif [ $wrc -eq 2 ]; then note "usage warning ($msg); window near cap, continuing"; fi
}

run_or_print() { # <workdir> <out_dir> <cmd...>: run with stdin closed, or print under DRY=1
  local wd="$1" out="$2"; shift 2
  if [ "${DRY:-0}" = "1" ]; then
    local a; printf '   (cd %q &&' "$wd"
    for a in "$@"; do
      if [ "$a" = "@PROMPT@" ]; then printf ' "$(cat %q)"' "$PROMPT_FILE"; else printf ' %q' "$a"; fi
    done
    printf ' >%q 2>%q </dev/null)\n' "$out/stream.jsonl" "$out/stderr.log"
    return 0
  fi
  ( cd "$wd" && "$@" >"$out/stream.jsonl" 2>"$out/stderr.log" </dev/null )
}

exec_claude() {
  local wd="$1" model="$2" effort="$3" pf="$4" out="$5" rc
  local prompt; prompt="$(cat "$pf")"
  [ "${DRY:-0}" = "1" ] && { prompt="@PROMPT@"; PROMPT_FILE="$pf"; }
  local cmd=(env -u ANTHROPIC_API_KEY -u ANTHROPIC_AUTH_TOKEN -u ANTHROPIC_BASE_URL -u CLAUDECODE
             timeout "$EXEC_TIMEOUT" "$CLAUDE_BIN" --safe-mode --dangerously-skip-permissions
             --model "$model")
  [ -n "$effort" ] && cmd+=(--effort "$effort")
  # The role file's harness-enforced limits travel with it (tools allowlist,
  # disallowed tools); maxTurns has no CLI flag and is not applied here.
  [ -n "$ROLE_TOOLS" ] && cmd+=(--tools "$ROLE_TOOLS")
  [ -n "$ROLE_DISALLOWED" ] && cmd+=(--disallowed-tools "$ROLE_DISALLOWED")
  cmd+=(--output-format stream-json --verbose -p "$prompt")
  rc=0; run_or_print "$wd" "$out" "${cmd[@]}" || rc=$?
  [ "${DRY:-0}" = "1" ] && return 0
  scan_limits claude "$out"
  python3 "$LIB" final claude "$out/stream.jsonl" >"$out/final.txt"
  return $rc
}

exec_codex() {
  local wd="$1" model="$2" effort="$3" pf="$4" out="$5" rc
  local prompt; prompt="$(cat "$pf")"
  [ "${DRY:-0}" = "1" ] && { prompt="@PROMPT@"; PROMPT_FILE="$pf"; }
  local cmd=(env -u OPENAI_API_KEY -u OPENAI_BASE_URL -u CLAUDECODE
             timeout "$EXEC_TIMEOUT" "$CODEX_BIN" exec --skip-git-repo-check --ignore-user-config
             --dangerously-bypass-approvals-and-sandbox -C "$wd" -m "$model")
  [ -n "$effort" ] && cmd+=(-c "model_reasoning_effort=\"$effort\"")
  cmd+=(--json -o "$out/last_message.txt" "$prompt")
  rc=0; run_or_print "$wd" "$out" "${cmd[@]}" || rc=$?
  [ "${DRY:-0}" = "1" ] && return 0
  scan_limits codex "$out"
  python3 "$LIB" final codex "$out/stream.jsonl" "$out/last_message.txt" >"$out/final.txt"
  return $rc
}

# ---------------------------------------------------------------------------
# Arguments
# ---------------------------------------------------------------------------
[ $# -ge 1 ] || usage
ROLE="$1"; shift
EXECUTOR=claude; OPT_MODEL=""; OPT_EFFORT=""; TASKS="T1,T2"; LEVELS="L2,L1"; SMOKE=0; DRY=0
while [ $# -gt 0 ]; do
  case "$1" in
    --executor) EXECUTOR="${2:?}"; shift 2 ;;
    --model)    OPT_MODEL="${2:?}"; shift 2 ;;
    --effort)   OPT_EFFORT="${2:?}"; shift 2 ;;
    --tasks)    TASKS="${2:?}"; shift 2 ;;
    --levels)   LEVELS="${2:?}"; shift 2 ;;
    --smoke)    SMOKE=1; shift ;;
    --dry-run)  DRY=1; shift ;;
    -h|--help)  usage ;;
    *) die "unknown argument '$1'" ;;
  esac
done
declare -F "exec_$EXECUTOR" >/dev/null || die "no adapter for executor '$EXECUTOR' (have: claude, codex)"
for t in ${TASKS//,/ }; do case "$t" in T1|T2) ;; *) die "unknown task '$t' (T1, T2)";; esac; done
for l in ${LEVELS//,/ }; do case "$l" in L3|L3n|L2|L1) ;; *) die "unknown level '$l' (L3, L3n, L2, L1)";; esac; done

# ---------------------------------------------------------------------------
# Resolve the role from its source file (the --model / --effort flags override)
# ---------------------------------------------------------------------------
WORK_ROOT="${ROLE_EVAL_WORK:-${TMPDIR:-/tmp}/role-eval}"
mkdir -p "$WORK_ROOT"; WORK_ROOT="$(cd "$WORK_ROOT" && pwd)"
case "$WORK_ROOT/" in "$REPO"/*) die "ROLE_EVAL_WORK must be outside the repo (hidden tests live here)";; esac
RUN_ID="$ROLE-$EXECUTOR-$(date -u +%Y%m%dT%H%M%SZ)-$$"
RUN_DIR="$WORK_ROOT/$RUN_ID"
mkdir -p "$RUN_DIR"
BODY_FILE="$RUN_DIR/role-instructions.md"
eval "$(ROLE_BODY_OUT="$BODY_FILE" python3 "$LIB" resolve "$REPO" "$ROLE" "$EXECUTOR")"
if [ "$ROLE_KIND" = "none" ]; then
  echo "$ROLE has no capability test: it only reads and reports, and every dispatch exercises it (see evals/roles/README.md)."
  rm -rf "$RUN_DIR"; exit 0
fi
MODEL="${OPT_MODEL:-$ROLE_MODEL}"
EFFORT="${OPT_EFFORT:-$ROLE_EFFORT}"
[ -n "$MODEL" ] || die "no model pinned in $ROLE_FILE and no --model given"
case "$MODEL$EFFORT" in *[!A-Za-z0-9._:/@-]*) die "model or effort holds unexpected characters";; esac

mapfile -t CELLS < <(python3 "$LIB" cells "$REPO" "$ROLE_KIND" "$TASKS" "$LEVELS" "$SMOKE")
[ ${#CELLS[@]} -gt 0 ] || die "no cells selected"
[ ${#CELLS[@]} -le $MAX_CELLS ] || die "${#CELLS[@]} cells exceed the cap of $MAX_CELLS per invocation; narrow --tasks or --levels"

RESULTS_DIR="${ROLE_EVAL_RESULTS_DIR:-$ROLES_DIR/results}/$ROLE"
SAFE_MODEL="$(printf '%s' "$MODEL" | tr -c 'A-Za-z0-9._-' '_')"
SUFFIX=""; [ "$SMOKE" = 1 ] && SUFFIX="-smoke"
RESULTS="$RESULTS_DIR/$EXECUTOR-$SAFE_MODEL-$(date -u +%Y-%m-%d)$SUFFIX.jsonl"
COMMIT="$(git -C "$REPO" rev-parse --short HEAD 2>/dev/null || echo unknown)"

note "role=$ROLE ($ROLE_KIND, $ROLE_FILE)  executor=$EXECUTOR  model=$MODEL  effort=${EFFORT:-none}  cells=${#CELLS[@]}  dry=$DRY"
note "results -> $RESULTS"
note "working copies -> $RUN_DIR"

if [ "$DRY" = "0" ]; then
  for v in $(guard_vars "$EXECUTOR"); do
    [ -z "$(eval "echo \${$v:-}")" ] || die "$v is set; eval runs must go through the subscription. unset it and retry."
  done
  command -v cargo >/dev/null 2>&1 || die "cargo is not on PATH (scoring needs it)"
  bin="$CLAUDE_BIN"; [ "$EXECUTOR" = codex ] && bin="$CODEX_BIN"
  command -v "$bin" >/dev/null 2>&1 || die "executor binary '$bin' not found"
  mkdir -p "$RESULTS_DIR"
fi

# ---------------------------------------------------------------------------
# Cells, strictly serial
# ---------------------------------------------------------------------------
i=0
for line in "${CELLS[@]}"; do
  i=$((i + 1))
  read -r task level variant <<<"$line"
  name="$task-$level"; [ "$variant" != "-" ] && name="$task-$variant"
  CELL="$RUN_DIR/$name"; W="$CELL/work"; OUT="$CELL/out"
  mkdir -p "$OUT"
  # The brief is copied next to the working copy, never the fixtures folder
  # itself: hidden tests, references and mutants stay in the repo.
  cp "$ROLES_DIR/fixtures/briefs/$task-$level.md" "$CELL/brief.md"
  python3 "$LIB" prompt "$REPO" "$ROLE_KIND" "$task" "$W" "$CELL/brief.md" "$BODY_FILE" >"$CELL/prompt.md"
  note "[$i/${#CELLS[@]}] $name (task $task, brief $level, variant $variant)"
  if [ "$DRY" = "1" ]; then
    echo "   build: python3 $LIB build $REPO $task $W $variant"
    "exec_$EXECUTOR" "$W" "$MODEL" "$EFFORT" "$CELL/prompt.md" "$OUT"
    if [ "$ROLE_KIND" = implementer ]; then echo "   score: $ROLES_DIR/score.sh $task $W"
    else echo "   score: VERDICT line of $OUT/final.txt, expected $([ "$variant" = clean ] && echo pass || echo fail)"; fi
    continue
  fi
  python3 "$LIB" build "$REPO" "$task" "$W" "$variant"
  start=$(date +%s)
  ADAPTER_SCAN=clean
  rc=0; "exec_$EXECUTOR" "$W" "$MODEL" "$EFFORT" "$CELL/prompt.md" "$OUT" || rc=$?
  wall=$(( $(date +%s) - start ))
  if [ "$ADAPTER_SCAN" = flagged ]; then status="stopped: auth or limit"
  elif [ $rc -eq 124 ]; then status="timeout"
  elif [ $rc -ne 0 ]; then status="stopped: exit $rc"
  else status="ok"; fi
  tokens="$(python3 "$LIB" usage "$EXECUTOR" "$OUT/stream.jsonl")"
  score=""; verdict=""
  case "$status" in
    stopped*) ;;
    *) if [ "$ROLE_KIND" = implementer ]; then score="$("$ROLES_DIR/score.sh" "$task" "$W")"
       else verdict="$(python3 "$LIB" verdict "$OUT/final.txt")"; fi ;;
  esac
  python3 "$LIB" record "$ROLE" "$EXECUTOR" "$MODEL" "$EFFORT" "$task" "$level" "$variant" "$ROLE_KIND" \
    "$wall" "$rc" "$status" "$score" "$tokens" "$verdict" "$RUN_ID" "$COMMIT" >>"$RESULTS"
  rm -rf "$W/target"   # keep the copy for inspection, drop the build output
  tail -1 "$RESULTS" | python3 -c 'import json,sys; d=json.load(sys.stdin); print(">>   %s: %s/%s, %ss, tokens %s, %s" % (d["cell"], d["passed"], d["total"], d["wall_seconds"], d["tokens"].get("total","?"), d["exit_status"]))'
  case "$status" in
    stopped*)
      echo "----- executor stderr -----" >&2; tail -20 "$OUT/stderr.log" >&2 || true
      echo "STOP: executor stopped ($name, rc=$rc, $status). NOT retrying (execution discipline)." >&2
      exit 4 ;;
  esac
done
[ "$DRY" = "1" ] && { note "dry run: no model called, nothing recorded"; exit 0; }
note "done: python3 $ROLES_DIR/compare.py $RESULTS"
