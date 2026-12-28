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
  near429) echo "exec: curl says HTTP 429 rate limit exceeded, quota, 401 unauthorized" >&2
           for i in 1 2 3; do echo "exec: test line $i" >&2; done
           echo "ERROR: This content was flagged for possible cybersecurity risk. If this seems wrong, try rephrasing your request." >&2
           printf 'tokens used\n129,316\n' >&2; exit 1 ;;
  tokens) printf 'tokens used\n12,429\n' >&2; exit 1 ;;
  limitend) echo "exec: test line" >&2
            echo "ERROR: You've hit your usage limit. Try again later." >&2
            printf 'tokens used\n5,120\n' >&2; exit 1 ;;
  stale) echo "ERROR: printed by the code under review" >&2
         for i in $(seq 1 20); do echo "exec: test line $i" >&2; done; exit 1 ;;
  flagged) echo "ERROR: printed by the code under review" >&2
           for i in $(seq 1 20); do echo "exec: test line $i" >&2; done
           echo "ERROR: This content was flagged for possible cybersecurity risk. If this seems wrong, try rephrasing your request." >&2
           echo "ERROR: This content was flagged for possible cybersecurity risk. If this seems wrong, try rephrasing your request." >&2
           printf 'tokens used\n129,316\n' >&2; exit 1 ;;
esac
FAKE
chmod +x "$WORK/codex"
cat >"$WORK/orca" <<'FAKE'
#!/usr/bin/env bash
# Fake orca: records its arguments; FAKE_ORCA=run starts --command detached,
# FAKE_ORCA=idle accepts and never runs it, anything else refuses.
if [ "${2:-}" = close ]; then
  printf '%s\n' "$@" >"$FAKE_ORCA_ARGS.close"; [ "${FAKE_ORCA_CLOSE:-ok}" = ok ]; exit
fi
printf '%s\n' "$@" >"$FAKE_ORCA_ARGS"
echo '{"ok":true,"result":{"terminal":{"handle":"term_fake1"}}}'
c=""; while [ $# -gt 0 ]; do [ "$1" = "--command" ] && c="$2"; shift; done
case "${FAKE_ORCA:-refuse}" in
  run)  (bash -c "$c" >/dev/null 2>&1 &) ;;
  idle) : ;;
  *)    echo "no such worktree" >&2; exit 1 ;;
esac
FAKE
chmod +x "$WORK/orca"
unset ORCA_CLI_COMMAND
export FAKE_ORCA_ARGS="$WORK/orca-args" OUTSIDE_REVIEWER_TAB_WAIT=2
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
FAKE_MODE=flagged "$RUN" --axis spec "${base[@]}" >/dev/null 2>"$WORK/err"
check "a refusal by the vendor exits 5" "$?" 5
check "the vendor's reason is printed once" "$(grep -c 'ended with: ERROR: This content was flagged' "$WORK/err")" 1
check "an ERROR line from further up is not taken" "$(grep -c 'code under review' "$WORK/err")" 0
FAKE_MODE=near429 "$RUN" --axis spec "${base[@]}" >/dev/null 2>"$WORK/err"
check "429 in the reviewer's own output near the end is not a limit" "$?" 5
check "that run still gives the vendor's reason" "$(grep -c 'ended with: ERROR: This content was flagged' "$WORK/err")" 1
check "a token count ending in 429 is not a limit" "$(FAKE_MODE=tokens rc "$RUN" --axis spec "${base[@]}")" 5
FAKE_MODE=limitend "$RUN" --axis spec "${base[@]}" >/dev/null 2>"$WORK/err"
check "a limit ERROR line at the end exits 4" "$?" 4
check "a limit gives its reason too" "$(grep -c "ended with: ERROR: You've hit your usage limit" "$WORK/err")" 1
FAKE_MODE=stale "$RUN" --axis spec "${base[@]}" >/dev/null 2>"$WORK/err"
check "an ERROR line far from the end is not a reason" "$(grep -c 'ended with' "$WORK/err")" 0
FAKE_MODE=empty "$RUN" --axis spec "${base[@]}" >/dev/null 2>"$WORK/err"
check "no reason is invented when the log has none" "$(grep -c 'ended with' "$WORK/err")" 0

tab=(env ORCA_CLI_COMMAND="$WORK/orca" "$RUN" --axis risk --stage local "${base[@]}")
out="$(FAKE_ORCA=run "${tab[@]}" 2>"$WORK/err")"
check "a review shown in a tab exits 0" "$?" 0
check "the tab's report is printed" "$(head -1 <<<"$out")" "Axis: risk"
check "the tab is titled by axis" "$(grep -c -x 'Codex review: risk' "$FAKE_ORCA_ARGS")" 1
check "the tab run is not --json" "$(grep -c -x -- '--json' "$FAKE_ARGS")" 0
check "a shown review says nothing on stderr" "$(wc -c <"$WORK/err" | tr -d ' ')" 0
check "after a report the tab is closed by its handle" "$(tr '\n' ' ' <"$FAKE_ORCA_ARGS.close")" "terminal close --terminal term_fake1 --tab "
rm -f "$FAKE_ORCA_ARGS.close"
out="$(FAKE_ORCA=run FAKE_ORCA_CLOSE=fail "${tab[@]}" 2>"$WORK/err")"
check "a close that fails still exits 0" "$?" 0
check "a close that fails still prints the report" "$(head -1 <<<"$out")" "Axis: risk"
check "a close that fails is named on stderr" "$(grep -c 'could not close the tab "Codex review: risk"' "$WORK/err")" 1
rm -f "$FAKE_ORCA_ARGS.close"
OUTSIDE_REVIEWER_KEEP_TAB=1 FAKE_ORCA=run "${tab[@]}" >/dev/null 2>&1
check "the switch keeps the tab" "$([ -e "$FAKE_ORCA_ARGS.close" ] && echo closed || echo kept)" kept
FAKE_ORCA=run FAKE_MODE=flagged "${tab[@]}" >/dev/null 2>"$WORK/err"
check "a failed review leaves its tab" "$([ -e "$FAKE_ORCA_ARGS.close" ] && echo closed || echo kept)" kept
check "a failed review names the tab left open" "$(grep -c 'the tab "Codex review: risk" was left open' "$WORK/err")" 1
out="$(FAKE_ORCA=refuse "${tab[@]}" 2>"$WORK/err")"
check "a refused tab still exits 0" "$?" 0
check "a refused tab still prints the report" "$(head -1 <<<"$out")" "Axis: risk"
check "a refused tab is named on stderr" "$(grep -c 'running unseen' "$WORK/err")" 1
out="$(FAKE_ORCA=idle "${tab[@]}" 2>"$WORK/err")"
check "a tab that never starts falls back" "$(head -1 <<<"$out"; grep -c 'did not start' "$WORK/err")" "Axis: risk
1"
check "the tab can be turned off" "$(rm -f "$FAKE_ORCA_ARGS"; OUTSIDE_REVIEWER_TAB=0 FAKE_ORCA=run "${tab[@]}" >/dev/null 2>&1; [ -e "$FAKE_ORCA_ARGS" ] && echo used || echo off)" off
check "a limit seen in a tab exits 4" "$(FAKE_ORCA=run FAKE_MODE=limit rc "${tab[@]}")" 4
FAKE_ORCA=run FAKE_MODE=near429 "${tab[@]}" >/dev/null 2>"$WORK/err"
check "in a tab, 429 further up with a refusal at the end exits 5" "$?" 5
check "in a tab, that run gives the vendor's reason" "$(grep -c 'ended with: ERROR: This content was flagged' "$WORK/err")" 1
check "in a tab, a token count ending in 429 exits 5" "$(FAKE_ORCA=run FAKE_MODE=tokens rc "${tab[@]}")" 5
FAKE_ORCA=run FAKE_MODE=limitend "${tab[@]}" >/dev/null 2>"$WORK/err"
check "in a tab, a limit ERROR line at the end exits 4" "$?" 4
check "in a tab, a limit gives its reason too" "$(grep -c "ended with: ERROR: You've hit your usage limit" "$WORK/err")" 1
FAKE_ORCA=run FAKE_MODE=flagged "${tab[@]}" >/dev/null 2>"$WORK/err"
check "a refusal seen in a tab exits 5" "$?" 5
check "the reason is read from the tab log" "$(grep -c 'ended with: ERROR: This content was flagged' "$WORK/err")" 1

printf '%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" = 0 ]
