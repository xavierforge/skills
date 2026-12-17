#!/usr/bin/env bash
# Tests for the role capability eval that call no model. Asserts:
#   1. fixtures score correctly: each reference passes every hidden test, base
#      regresses on T2 while keeping its regress_ bucket, a seeded mutant is
#      caught, and every mutant in verifier-set.json applies
#   2. role resolution reads model and effort from agents/claude and agents/codex
#   3. --dry-run prints the cells and exact commands, honours --model, writes no
#      result file; Explore has no test; unknown executor and the cell cap abort
#   4. compare.py on canned result files: pass, fail, incomplete, verifier
#      thresholds, previous-file difference
#   5. a fake executor: stop without retry on a limit (stderr and stream event),
#      and the success path for one implementer and one verifier cell
# Needs cargo (the fixture is a std-only Rust crate) and python3. No network,
# no model. Usage: test_roles.sh
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/../.." && pwd)"
LIB="$HERE/roles_lib.py"
RUN="$HERE/run_role_eval.sh"
CMP="$HERE/compare.py"
command -v cargo >/dev/null 2>&1 || { echo "test_roles.sh needs cargo on PATH" >&2; exit 2; }

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
export ROLE_EVAL_WORK="$WORK/runs" ROLE_EVAL_RESULTS_DIR="$WORK/results"
unset ANTHROPIC_API_KEY ANTHROPIC_AUTH_TOKEN ANTHROPIC_BASE_URL OPENAI_API_KEY OPENAI_BASE_URL

pass=0
fail=0
check() {
  local desc="$1" got="$2" want="$3"
  if [ "$got" = "$want" ]; then
    printf 'PASS: %s\n' "$desc"; pass=$((pass + 1))
  else
    printf 'FAIL: %s (got=%s want=%s)\n' "$desc" "$got" "$want"; fail=$((fail + 1))
  fi
}
field() { python3 -c 'import json,sys; d=json.loads(sys.stdin.read()); print(eval(sys.argv[1], {}, {"d": d}))' "$1"; }

# --- 1. fixtures ----------------------------------------------------------
for t in T1 T2; do
  python3 "$LIB" build "$REPO" "$t" "$WORK/ref-$t" clean
  s="$("$HERE/score.sh" "$t" "$WORK/ref-$t")"
  check "1 reference $t passes every hidden test" "$(echo "$s" | field 'd["passed"]==d["total"]>0 and d["own_gate_passed"]')" "True"
done
python3 "$LIB" build "$REPO" T2 "$WORK/base-T2" -
s="$("$HERE/score.sh" T2 "$WORK/base-T2")"
check "1 base T2 fails hidden tests" "$(echo "$s" | field 'd["passed"]<d["total"]')" "True"
check "1 base T2 keeps every regress_ test" "$(echo "$s" | field 'd["buckets"]["regress"]["passed"]==d["buckets"]["regress"]["total"]')" "True"
check "1 base working copy has one commit named base" "$(git -C "$WORK/base-T2" log --format=%s)" "base"
check "1 working copy holds no hidden test" "$(grep -rl zz_hidden "$WORK/base-T2" | wc -l | tr -d ' ')" "0"
python3 "$LIB" build "$REPO" T1 "$WORK/mut-M3" M3
s="$("$HERE/score.sh" T1 "$WORK/mut-M3")"
check "1 mutant T1 M3 is caught by hidden tests" "$(echo "$s" | field 'd["passed"]<d["total"]')" "True"
check "1 mutant T1 M3 slips past the crate's own gate" "$(echo "$s" | field 'd["own_gate_passed"]')" "True"
applied=0
for t in T1 T2; do
  for m in $(python3 -c "import json;print(' '.join(json.load(open('$HERE/fixtures/verifier-set.json'))['$t']['mutants']))"); do
    python3 "$LIB" build "$REPO" "$t" "$WORK/apply-$t-$m" "$m" && applied=$((applied + 1))
  done
done
check "1 every verifier-set mutant applies" "$applied" "8"

# --- 2. role resolution ---------------------------------------------------
want_claude="$(sed -n 's/^model: *//p' "$REPO/agents/claude/too-te.md")"
eval "$(python3 "$LIB" resolve "$REPO" too-te claude)"
check "2 claude too-te model from frontmatter" "$ROLE_MODEL" "$want_claude"
check "2 claude too-te kind" "$ROLE_KIND" "implementer"
check "2 claude too-te disallowed tools" "$ROLE_DISALLOWED" "Agent,Workflow"
want_codex="$(sed -n 's/^model = "\(.*\)".*/\1/p' "$REPO/agents/codex/too-te.toml")"
want_effort="$(sed -n 's/^model_reasoning_effort = "\([a-z]*\)".*/\1/p' "$REPO/agents/codex/too-te.toml")"
eval "$(python3 "$LIB" resolve "$REPO" too-te codex)"
check "2 codex too-te model from toml" "$ROLE_MODEL" "$want_codex"
check "2 codex too-te effort from toml" "$ROLE_EFFORT" "$want_effort"
eval "$(python3 "$LIB" resolve "$REPO" kiam-tsa claude)"
check "2 kiam-tsa is the verifier" "$ROLE_KIND" "verifier"

# --- 3. dry run -----------------------------------------------------------
out="$("$RUN" too-te --dry-run --model candidate-x 2>&1)"
check "3 dry run lists four default cells" "$(echo "$out" | grep -c '^>> \[[0-9]/4\]')" "4"
check "3 dry run cells are T1/T2 at L2 and L1" "$(echo "$out" | sed -n 's/^>> \[[0-9]\/4\] \([^ ]*\).*/\1/p' | tr '\n' ' ')" "T1-L2 T1-L1 T2-L2 T2-L1 "
check "3 dry run passes the candidate model" "$(echo "$out" | grep -c -- '--model candidate-x')" "4"
check "3 dry run closes stdin" "$(echo "$out" | grep -c '</dev/null)')" "4"
check "3 dry run writes no result file" "$(find "$WORK/results" -type f 2>/dev/null | wc -l | tr -d ' ')" "0"
out="$("$RUN" too-te --dry-run --smoke 2>&1)"
check "3 smoke is exactly T2 at L2" "$(echo "$out" | sed -n 's/^>> \[1\/1\] \([^ ]*\).*/\1/p')" "T2-L2"
out="$("$RUN" kiam-tsa --dry-run 2>&1)"
check "3 verifier default is ten cells" "$(echo "$out" | grep -c '^>> \[[0-9]*/10\]')" "10"
check "3 verifier gets the tools allowlist" "$(echo "$out" | grep -c -- '--tools Read\\,Glob')" "10"
out="$("$RUN" too-te --executor codex --dry-run 2>&1)"
check "3 codex dry run uses codex exec with effort" "$(echo "$out" | grep -c "codex exec .*model_reasoning_effort=\\\\\"$want_effort\\\\\"")" "4"
out="$("$RUN" Explore --dry-run 2>&1)"; rc=$?
check "3 Explore has no capability test" "$(echo "$out" | grep -c 'has no capability test')" "1"
set +e
"$RUN" too-te --executor gemini --dry-run >/dev/null 2>&1; rc=$?
check "3 unknown executor aborts" "$rc" "1"
ROLE_EVAL_MAX_CELLS=2 "$RUN" too-te --dry-run >/dev/null 2>&1; rc=$?
check "3 cell cap aborts before any cell" "$rc" "1"
set -e

# --- 4. compare.py ----------------------------------------------------------
impl() { # <cell> <passed> <total> [status]
  printf '{"role":"too-te","executor":"claude","model":"m1","kind":"implementer","cell":"%s","passed":%s,"total":%s,"failed":[],"wall_seconds":10,"tokens":{"total":100},"exit_status":"%s"}\n' "$1" "$2" "$3" "${4:-ok}"
}
{ impl T1-L2 66 66; impl T2-L2 61 61; impl T1-L1 53 66; impl T2-L1 51 61; } >"$WORK/pass.jsonl"
{ impl T1-L2 66 66; impl T2-L2 60 61; impl T1-L1 53 66; impl T2-L1 51 61; } >"$WORK/fail.jsonl"
{ impl T1-L2 66 66; } >"$WORK/partial.jsonl"
{ impl T1-L2 66 66; impl T2-L2 0 0 "stopped: auth or limit"; } >"$WORK/stopped.jsonl"
set +e
python3 "$CMP" "$WORK/pass.jsonl" >/dev/null; check "4 compare passes when L2 is perfect and L1 is not" "$?" "0"
python3 "$CMP" "$WORK/fail.jsonl" >/dev/null; check "4 compare fails one hidden test short at L2" "$?" "1"
python3 "$CMP" "$WORK/partial.jsonl" >/dev/null; check "4 compare reports a missing cell as incomplete" "$?" "2"
python3 "$CMP" "$WORK/stopped.jsonl" >/dev/null; check "4 compare reports a stopped cell as incomplete" "$?" "2"
out="$(python3 "$CMP" "$WORK/fail.jsonl" "$WORK/pass.jsonl")"
check "4 compare shows the difference from the previous file" "$(echo "$out" | grep -E '^T2-L2 ' | awk '{print $5}')" "-1"
ver() { # <cell> <expected> <verdict>
  printf '{"role":"kiam-tsa","executor":"claude","model":"m2","kind":"verifier","cell":"%s","variant":"x","expected":"%s","verdict":"%s","passed":%s,"total":1,"failed":[],"wall_seconds":5,"tokens":{},"exit_status":"ok"}\n' \
    "$1" "$2" "$3" "$([ "$2" = "$3" ] && echo 1 || echo 0)"
}
vcells() { # <missed count> <false alarm on T1 clean: yes|no>
  local missed="$1" n=0 c
  for c in T1-M1 T1-M3 T1-M5 T1-M6 T2-N10 T2-N8 T2-N9 T2-N11; do
    n=$((n + 1)); if [ $n -le "$missed" ]; then ver "$c" fail pass; else ver "$c" fail fail; fi
  done
  if [ "$2" = yes ]; then ver T1-clean pass fail; else ver T1-clean pass pass; fi
  ver T2-clean pass pass
}
vcells 1 yes >"$WORK/v-pass.jsonl"; vcells 2 no >"$WORK/v-miss.jsonl"
{ vcells 0 yes; ver T2-clean pass fail; } >"$WORK/v-alarm.jsonl"
python3 "$CMP" "$WORK/v-pass.jsonl" >/dev/null; check "4 verifier passes with one miss and one false alarm" "$?" "0"
python3 "$CMP" "$WORK/v-miss.jsonl" >/dev/null; check "4 verifier fails with two misses" "$?" "1"
python3 "$CMP" "$WORK/v-alarm.jsonl" >/dev/null; check "4 verifier fails with two false alarms (last record wins)" "$?" "1"
set -e

# --- 5. fake executor -------------------------------------------------------
FAKE="$WORK/bin"; mkdir -p "$FAKE"
cat >"$FAKE/claude-limit-stderr" <<'EOF'
#!/usr/bin/env bash
echo "API Error: 429 rate limit reached" >&2
exit 1
EOF
cat >"$FAKE/claude-limit-stream" <<'EOF'
#!/usr/bin/env bash
echo '{"type":"rate_limit_event","rate_limit_info":{"status":"rejected"}}'
echo '{"type":"result","result":"stopped","usage":{"input_tokens":5,"output_tokens":1}}'
EOF
cat >"$FAKE/claude-ok" <<'EOF'
#!/usr/bin/env bash
[ -t 0 ] && { echo "stdin is open" >&2; exit 9; }
read -r -t 1 _ && { echo "stdin is not closed" >&2; exit 9; }
echo '{"type":"result","result":"did nothing\nVERDICT: fail charged a cached hit","num_turns":1,"usage":{"input_tokens":10,"output_tokens":20,"cache_read_input_tokens":30,"cache_creation_input_tokens":0}}'
EOF
chmod +x "$FAKE"/*
set +e
ROLE_EVAL_CLAUDE_BIN="$FAKE/claude-limit-stderr" "$RUN" too-te >"$WORK/stop1.log" 2>&1; rc=$?
check "5 stderr limit stops the run with exit 4" "$rc" "4"
r1="$(find "$WORK/results/too-te" -name '*.jsonl' ! -name '*smoke*')"
check "5 stderr limit: one cell recorded, no retry, no next cell" "$(cat "$r1" | wc -l | tr -d ' ')" "1"
check "5 stderr limit: status recorded" "$(head -1 "$r1" | field 'd["exit_status"]')" "stopped: auth or limit"
check "5 stderr limit: says it is not retrying" "$(grep -c 'NOT retrying' "$WORK/stop1.log")" "1"
rm -rf "$WORK/results"
ROLE_EVAL_CLAUDE_BIN="$FAKE/claude-limit-stream" "$RUN" too-te >/dev/null 2>&1; rc=$?
check "5 stream rate_limit_event with exit 0 still stops" "$rc" "4"
rm -rf "$WORK/results"
ROLE_EVAL_CLAUDE_BIN="$FAKE/claude-ok" "$RUN" too-te --smoke --model fake-model >"$WORK/ok.log" 2>&1; rc=$?
check "5 fake implementer smoke completes" "$rc" "0"
r="$(find "$WORK/results/too-te" -name '*-smoke.jsonl')"
check "5 smoke result file is named after executor, model, date" "$(basename "$r" | sed 's/-[0-9-]*-smoke.jsonl$//')" "claude-fake-model"
check "5 fake implementer scored as base (fails hidden tests)" "$(field 'd["cell"]=="T2-L2" and 0<d["passed"]<d["total"]' <"$r")" "True"
check "5 tokens read from the stream" "$(field 'd["tokens"]["total"]' <"$r")" "60"
ROLE_EVAL_CLAUDE_BIN="$FAKE/claude-ok" "$RUN" kiam-tsa --smoke --model fake-model >/dev/null 2>&1; rc=$?
r="$(find "$WORK/results/kiam-tsa" -name '*-smoke.jsonl')"
check "5 fake verifier smoke completes" "$rc" "0"
check "5 verifier verdict parsed and scored as caught" "$(field 'd["verdict"]+"/"+str(d["passed"])+"/"+d["verdict_reason"]' <"$r")" "fail/1/charged a cached hit"
set -e

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
