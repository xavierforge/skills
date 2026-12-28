#!/usr/bin/env bash
# Test for outside-reviewer.sh with a fake codex binary: no model is called.
# Asserts argument refusals, the axis routing exit, the dry run, and the
# report, limit and no-report paths. Usage: test_outside_reviewer.sh
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUN="$HERE/outside-reviewer.sh"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/co"
for f in common axis spec project; do echo "$f" >"$WORK/$f.md"; done
cat >"$WORK/codex" <<'FAKE'
#!/usr/bin/env bash
# Fake codex: records its arguments, then behaves as FAKE_MODE says.
printf '%s\n' "$@" >"$FAKE_ARGS"
out=""; while [ $# -gt 0 ]; do [ "$1" = "-o" ] && out="$2"; shift; done
case "${FAKE_MODE:-ok}" in
  ok)    printf 'Axis: risk\nRequired\nnone\ncommit abc123\n' >"$out" ;;
  limit) echo "error: usage limit reached" >&2; exit 1 ;;
  noisy) printf '%s\n' '{"type":"item.completed","item":{"type":"command_execution","aggregated_output":"HTTP 429 rate limit exceeded"}}'
         printf 'Axis: standards\nRequired\nnone\ncommit abc123\n' >"$out" ;;
  failed) printf '%s\n' '{"type":"item.completed","item":{"type":"command_execution","aggregated_output":"ok"}}' \
            '{"type":"turn.failed","error":{"message":"You have hit your usage limit"}}'; exit 1 ;;
  broken) printf '%s\n' '{"type":"item.completed","item":{"type":"command_execution","aggregated_output":"HTTP 429"}}' \
            '{"type":"turn.failed","error":{"message":"stream disconnected"}}'; exit 1 ;;
  empty) : ;;
esac
FAKE
chmod +x "$WORK/codex"
export OUTSIDE_REVIEWER_CODEX_BIN="$WORK/codex" FAKE_ARGS="$WORK/args" TMPDIR="$WORK"
base=(--common "$WORK/common.md" --axis-file "$WORK/axis.md" --diff 'git diff main...abc123'
      --commit abc123 --spec "$WORK/spec.md" --project "$WORK/project.md" --checkout "$WORK/co")

pass=0; fail=0
check() {
  if [ "$2" = "$3" ]; then printf 'PASS: %s\n' "$1"; pass=$((pass + 1))
  else printf 'FAIL: %s (got=%s want=%s)\n' "$1" "$2" "$3"; fail=$((fail + 1)); fi
}
rc() { "$@" >/dev/null 2>&1; echo $?; }

check "missing --axis is refused" "$(rc "$RUN" "${base[@]}")" 2
check "unknown axis is refused" "$(rc "$RUN" --axis style "${base[@]}")" 2
check "unknown axis in --axes is refused" "$(rc "$RUN" --axes risk,style --axis risk --stage local "${base[@]}")" 2
check "risk without a stage is refused" "$(rc "$RUN" --axis risk "${base[@]}")" 2
check "a missing file is refused" "$(rc "$RUN" --axis spec "${base[@]}" --spec "$WORK/none.md")" 2
check "an axis outside --axes exits 3" "$(rc "$RUN" --axes risk,standards --axis smells "${base[@]}")" 3

rm -f "$FAKE_ARGS"
dry="$("$RUN" --dry-run --axes risk --axis risk --stage local "${base[@]}")"
check "dry run exits 0" "$?" 0
check "dry run calls nothing" "$([ -e "$FAKE_ARGS" ] && echo called || echo not)" not
check "dry run names the sandbox from the role file" "$(grep -c -- '-s workspace-write' <<<"$dry")" 1
check "dry run prompt carries the stage" "$(grep -c 'Stage: local' <<<"$dry")" 1
check "dry run prompt carries the role instructions" "$(grep -c 'You verify and review work you did not write' <<<"$dry")" 1

out="$(FAKE_MODE=ok "$RUN" --axis risk --stage local "${base[@]}" 2>/dev/null)"
check "a report exits 0" "$?" 0
check "the report is printed" "$(head -1 <<<"$out")" "Axis: risk"
check "the checkout is passed with -C" "$(grep -A1 -x -- '-C' "$FAKE_ARGS" | tail -1)" "$WORK/co"
check "no approval bypass is passed" "$(grep -c -- 'bypass' "$FAKE_ARGS")" 0
check "a limit exits 4" "$(FAKE_MODE=limit rc "$RUN" --axis spec "${base[@]}")" 4
check "429 in command output with a good report exits 0" "$(FAKE_MODE=noisy rc "$RUN" --axis standards "${base[@]}")" 0
check "a turn.failed limit event exits 4" "$(FAKE_MODE=failed rc "$RUN" --axis spec "${base[@]}")" 4
check "a failure with 429 only in command output exits 5" "$(FAKE_MODE=broken rc "$RUN" --axis spec "${base[@]}")" 5
check "no report exits 5" "$(FAKE_MODE=empty rc "$RUN" --axis spec "${base[@]}")" 5

printf '%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" = 0 ]
