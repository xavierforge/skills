#!/usr/bin/env bash
# Test for set-role-model.sh on temp copies of the role files. Asserts:
#   1. claude: only the model: line changes, the diff is printed, an effort is
#      refused, a re-run is a no-op, the symlink check reports
#   2. codex: model and effort change with comments kept, every other line is
#      byte-identical, no install without --install, --install copies all four
#   3. refusals leave the file untouched: unknown role, bad model id, unknown
#      effort, --install with claude
# Pure local filesystem. Usage: test_set_role_model.sh
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SET="$HERE/set-role-model.sh"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/agents"
cp -r "$HERE/claude" "$HERE/codex" "$WORK/agents/"
export ROLE_AGENTS_DIR="$WORK/agents" CODEX_HOME="$WORK/codex-home" CLAUDE_AGENTS_DIR="$WORK/claude-agents"
mkdir -p "$CLAUDE_AGENTS_DIR"
ln -s "$WORK/agents/claude/sai-hu.md" "$CLAUDE_AGENTS_DIR/sai-hu.md"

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
changed_lines() { diff "$1" "$2" | grep -c '^>' || true; }

# --- 1. claude ----------------------------------------------------------
F="$WORK/agents/claude/sai-hu.md"; cp "$F" "$WORK/before.md"
out="$("$SET" sai-hu claude test-model-1)"
check "1 claude model line rewritten" "$(sed -n 's/^model: //p' "$F")" "test-model-1"
check "1 claude exactly one line changed" "$(changed_lines "$WORK/before.md" "$F")" "1"
check "1 claude diff printed" "$(echo "$out" | grep -c '^+model: test-model-1')" "1"
check "1 claude symlink reported in effect" "$(echo "$out" | grep -c 'in effect')" "1"
out="$("$SET" sai-hu claude test-model-1)"
check "1 claude re-run is a no-op" "$(echo "$out" | grep -c 'nothing changed')" "1"
out="$("$SET" too-te claude test-model-2)"
check "1 claude copy (not symlink) warned" "$(echo "$out" | grep -c 'warning: .* is not a symlink')" "1"
cp "$F" "$WORK/mid.md"
set +e
"$SET" sai-hu claude test-model-3 high >/dev/null 2>&1; rc=$?
set -e
check "1 claude effort refused" "$rc" "1"
check "1 claude refusal leaves the file untouched" "$(cmp -s "$WORK/mid.md" "$F" && echo same)" "same"

# --- 2. codex -----------------------------------------------------------
X="$WORK/agents/codex/kiam-tsa.toml"; cp "$X" "$WORK/before.toml"
out="$("$SET" kiam-tsa codex test-model-4 xhigh)"
check "2 codex model rewritten" "$(sed -n 's/^model = "\(.*\)"$/\1/p' "$X")" "test-model-4"
check "2 codex effort rewritten, comment kept" "$(grep -c '^model_reasoning_effort = "xhigh"   # low|medium' "$X")" "1"
check "2 codex exactly two lines changed" "$(changed_lines "$WORK/before.toml" "$X")" "2"
check "2 codex still parses" "$(python3 -c "import tomllib;d=tomllib.load(open('$X','rb'));print(d['model'],d['model_reasoning_effort'],d['agents']['enabled'])")" "test-model-4 xhigh False"
check "2 codex not installed without --install" "$([ -e "$CODEX_HOME/agents" ] && echo yes || echo no)" "no"
check "2 codex prints the install command" "$(echo "$out" | grep -c 'to take effect run: mkdir -p')" "1"
cp "$X" "$WORK/mid.toml"
"$SET" kiam-tsa codex test-model-5 >/dev/null
check "2 codex without effort keeps the effort line" "$(diff "$WORK/mid.toml" "$X" | grep -c '^>.*model_reasoning_effort' || true)" "0"
"$SET" kiam-tsa codex test-model-5 --install >/dev/null
check "2 codex --install copies all four role files" "$(find "$CODEX_HOME/agents" -name '*.toml' | wc -l | tr -d ' ')" "4"
check "2 codex installed copy matches the source" "$(cmp -s "$X" "$CODEX_HOME/agents/kiam-tsa.toml" && echo same)" "same"

# --- 3. refusals ----------------------------------------------------------
snap() { find "$WORK/agents" -type f -exec md5sum {} + | sort; }
s0="$(snap)"
set +e
"$SET" nobody claude m >/dev/null 2>&1; r1=$?
"$SET" too-te codex 'bad"id' >/dev/null 2>&1; r2=$?
"$SET" too-te codex m turbo >/dev/null 2>&1; r3=$?
"$SET" too-te claude m --install >/dev/null 2>&1; r4=$?
set -e
check "3 every refusal exits 1" "$r1$r2$r3$r4" "1111"
check "3 refusals leave every file untouched" "$([ "$(snap)" = "$s0" ] && echo same)" "same"

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
