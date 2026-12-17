#!/usr/bin/env bash
# Score a relay working copy against the hidden tests of one task and print one
# JSON line: task, compiled, timed_out, passed, total, buckets, failed (names),
# own_tests, own_gate_passed, src_lines, seconds.
#
# Usage: score.sh <T1|T2> <working_copy>
#
# Never writes to the working copy: it is copied to a temp dir with its own
# target dir, and the hidden test file is added only to that copy, so no
# candidate ever sees it. Needs cargo (offline, standard library only).
set -uo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
task="${1:?usage: score.sh <task> <working_copy>}"
hidden="$here/fixtures/hidden/$task.rs"
[ -f "$hidden" ] || { echo "no hidden tests for task $task" >&2; exit 2; }
cand="${2:?usage: score.sh <task> <working_copy>}"
cand="$(cd "$cand" && pwd)" || exit 2
[ -f "$cand/Cargo.toml" ] || { echo "no Cargo.toml in $cand" >&2; exit 2; }
command -v cargo >/dev/null 2>&1 || { echo "cargo is not on PATH" >&2; exit 2; }

work="$(mktemp -d "${TMPDIR:-/tmp}/role-score-XXXXXX")"
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/crate"

own_tests=$( { grep -rhoE '#\[(tokio::)?test\]' --include='*.rs' "$cand/src" "$cand/tests" 2>/dev/null || true; } | wc -l)
src_lines=$( { find "$cand/src" -name '*.rs' -print0 2>/dev/null | xargs -0 cat 2>/dev/null || true; } | wc -l)

tar -C "$cand" --exclude=./target --exclude=./.git -cf - . | tar -C "$work/crate" -xf -
export CARGO_TARGET_DIR="$work/target" CARGO_NET_OFFLINE=true
start=$(date +%s)

# 1. The copy's own gate, without the hidden file.
( cd "$work/crate" && timeout 300 cargo test --offline --no-fail-fast ) >"$work/own.log" 2>&1
own_rc=$?

# 2. The hidden tests, under a name no candidate file is likely to use.
mkdir -p "$work/crate/tests"
cp "$hidden" "$work/crate/tests/zz_hidden_acceptance.rs"
( cd "$work/crate" && timeout 300 cargo test --offline --test zz_hidden_acceptance --no-fail-fast -- --test-threads=4 ) >"$work/test.log" 2>&1
rc=$?
secs=$(( $(date +%s) - start ))

python3 - "$task" "$hidden" "$work/test.log" "$rc" "$own_rc" "$own_tests" "$src_lines" "$secs" <<'PY'
import json, re, sys
task, hidden, log, rc, own_rc, own, lines, secs = sys.argv[1:]
names = re.findall(r'#\[test\]\s*fn\s+([a-z0-9_]+)', open(hidden).read())
out = open(log, errors='replace').read()
status = dict(re.findall(r'^test ([a-z0-9_]+) \.\.\. (ok|FAILED)', out, re.M))
compiled = bool(re.search(r'^running \d+ tests?', out, re.M)) or bool(status)
passed = [n for n in names if status.get(n) == 'ok']
failed = [n for n in names if status.get(n) != 'ok']
buckets = {}
for n in names:
    d = buckets.setdefault(n.split('_', 1)[0], {'passed': 0, 'total': 0})
    d['total'] += 1
    d['passed'] += n in passed
print(json.dumps({
    'task': task, 'compiled': compiled, 'timed_out': rc == '124',
    'passed': len(passed), 'total': len(names), 'buckets': buckets,
    'failed': failed, 'own_tests': int(own), 'own_gate_passed': own_rc == '0',
    'src_lines': int(lines), 'seconds': int(secs),
}))
PY
