#!/usr/bin/env bash
# Test for verdict-state.sh: every branch of its `next` decision table, the
# autosquash-rebase case the fix-diff rule exists for, and the exit-2 contract
# (a state that could not be computed is never read as "done").
#
# Builds a throwaway repo per case (main plus a feature branch) and writes the
# verdict by hand, with the patch id computed by the same command cross-check
# step 6 documents. Pure local filesystem, no network. Usage: test_verdict_state.sh
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STATE="$HERE/verdict-state.sh"

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

pass=0
fail=0

check() {
  local desc="$1" got="$2" want="$3"
  if [ "$got" = "$want" ]; then
    printf 'PASS: %s\n' "$desc"
    pass=$((pass + 1))
  else
    printf 'FAIL: %s (got=%s want=%s)\n' "$desc" "$got" "$want"
    fail=$((fail + 1))
  fi
}

has() { case "$1" in *"$2"*) echo yes ;; *) echo no ;; esac; }
line() { printf '%s\n' "$OUT" | grep "^$1: " | sed "s/^$1: //"; }

g() { git -C "$REPO" -c user.email=t@t -c user.name=t "$@"; }

patch_id() {
  (cd "$REPO" && git diff "$1...HEAD" -- ':!*review-verdict.json' ':!*diff-review.*' ':!*diff.patch' ':!*preflight-status.md' ':!*decisions.md' \
    | git patch-id --stable | cut -d' ' -f1)
}

# Fresh repo: main with one file, feature branch with one reviewed commit.
fixture() {
  REPO="$WORK/$1"
  git init --quiet -b main "$REPO"
  printf 'one\n' > "$REPO/a.txt"
  g add a.txt
  g commit -q -m "feat: init"
  g switch -q -c feat/x
  printf 'one\ntwo\n' > "$REPO/a.txt"
  g commit -q -am "feat(a): add two"
}

# verdict <patch_id|-> <reviewed_head|-> <round|-> <findings-json>; "-" omits the field.
verdict() {
  python3 -c '
import json, sys
p, h, r, f = sys.argv[1:5]
v = {"layer": "cross-check", "fixed_point": "main"}
if p != "-": v["patch_id"] = p
if h != "-": v["reviewed_head"] = h
if r != "-": v["round"] = int(r)
v["findings"] = json.loads(f)
print(json.dumps(v, indent=2))' "$@" > "$REPO/review-verdict.json"
}

HARD_OPEN='[{"axis":"spec","title":"t","severity":"hard","actioned":false,"evidence":{"rung":"reproduced","command":"sh check.sh"}}]'
HARD_DONE='[{"axis":"spec","title":"t","severity":"hard","actioned":true},{"axis":"standards","title":"s","severity":"judgement","actioned":false}]'

# Runs verdict-state in $REPO; sets OUT, ERR, RC.
run() {
  set +e
  OUT="$(cd "$REPO" && bash "$STATE" "${1:-review-verdict.json}" 2>"$WORK/stderr")"
  RC=$?
  set -e
  ERR="$(cat "$WORK/stderr")"
}

# ---- Case 1: current, no blocking -> done (committed verdict stays current) --

fixture c1
verdict "$(patch_id main)" "$(g rev-parse HEAD)" 1 "$HARD_DONE"
g add review-verdict.json
g commit -q -m "chore(review): record verdict"
run
check "case 1 (current, 0 blocking): exits 0" "$RC" "0"
check "case 1: committing the verdict keeps the patch current" "$(line patch)" "current"
check "case 1: judgement findings do not block" "$(line blocking)" "0"
check "case 1: fix_diff is none" "$(line fix_diff)" "none"
check "case 1: next is done" "$(line next)" "done"
check "case 1: keys print in fixed order" "$(printf '%s\n' "$OUT" | cut -d: -f1 | tr '\n' ' ')" "patch round blocking fix_diff next "

# ---- Case 2: current, blocking, round 1 -> fix -----------------------------

fixture c2
verdict "$(patch_id main)" "$(g rev-parse HEAD)" 1 "$HARD_OPEN"
run
check "case 2 (current, blocking, round 1): blocking is 1" "$(line blocking)" "1"
check "case 2: next is fix" "$(line next)" "fix"

# ---- Case 3: current, blocking, round 2 -> user ----------------------------

fixture c3
verdict "$(patch_id main)" "$(g rev-parse HEAD)" 2 "$HARD_OPEN"
run
check "case 3 (current, blocking, round 2): next is user" "$(line next)" "user (blocking findings remain after round 2)"

# ---- Case 4: stale after a fixup commit, round 1 -> follow-up --------------

fixture c4
REVIEWED="$(g rev-parse HEAD)"
verdict "$(patch_id main)" "$REVIEWED" 1 "$HARD_OPEN"
printf 'one\ntwo\nthree\n' > "$REPO/a.txt"
g commit -q -am "fixup! feat(a): add two"
run
check "case 4 (fixup on top): patch is stale" "$(line patch)" "stale"
check "case 4: fix_diff is reviewed_head..HEAD" "$(line fix_diff)" "${REVIEWED}..HEAD"
check "case 4: next is follow-up" "$(line next)" "follow-up"

# ---- Case 5: autosquash rebase, reviewed_head no longer an ancestor --------

fixture c5
REVIEWED="$(g rev-parse HEAD)"
verdict "$(patch_id main)" "$REVIEWED" 1 "$HARD_OPEN"
printf 'one\ntwo\nthree\n' > "$REPO/a.txt"
g commit -q -am "fixup! feat(a): add two"
GIT_SEQUENCE_EDITOR=: g rebase -q -i --autosquash main
ANCESTOR="$(g merge-base --is-ancestor "$REVIEWED" HEAD && echo yes || echo no)"
check "case 5 (autosquash): reviewed_head is no longer an ancestor" "$ANCESTOR" "no"
run
check "case 5: patch is stale" "$(line patch)" "stale"
check "case 5: fix_diff is still isolatable" "$(line fix_diff)" "${REVIEWED}..HEAD"
check "case 5: the isolated range is exactly the fix" "$(g diff "$REVIEWED" HEAD | grep -c '^+three$')" "1"
check "case 5: next is follow-up" "$(line next)" "follow-up"

# ---- Case 6: stale, round 1, branch rebased onto a moved base -> user ------

fixture c6
REVIEWED="$(g rev-parse HEAD)"
verdict "$(patch_id main)" "$REVIEWED" 1 "$HARD_OPEN"
g switch -q main
printf 'base\n' > "$REPO/b.txt"
g add b.txt
g commit -q -m "feat(b): upstream change"
g switch -q feat/x
g rebase -q main
run
check "case 6: a pure rebase onto the new base keeps the patch current" "$(line patch)" "current"
printf 'one\ntwo\nthree\n' > "$REPO/a.txt"
g commit -q -am "fixup! feat(a): add two"
run
check "case 6 (base moved): patch is stale" "$(line patch)" "stale"
check "case 6: fix_diff is unavailable" "$(has "$(line fix_diff)" 'unavailable (the branch base moved')" "yes"
check "case 6: next names the isolation failure" "$(line next)" "user (fix diff cannot be isolated: the branch base moved since the review)"

# ---- Case 7: stale, round 1, no reviewed_head -> user ----------------------

fixture c7
verdict "$(patch_id main)" - 1 "$HARD_OPEN"
printf 'one\ntwo\nthree\n' > "$REPO/a.txt"
g commit -q -am "fixup! feat(a): add two"
run
check "case 7 (no reviewed_head): next is user" "$(line next)" "user (fix diff cannot be isolated: verdict has no reviewed_head)"

# ---- Case 8: stale after round 2 -> user -----------------------------------

fixture c8
REVIEWED="$(g rev-parse HEAD)"
verdict "$(patch_id main)" "$REVIEWED" 2 '[]'
printf 'one\ntwo\nfour\n' > "$REPO/a.txt"
g commit -q -am "fixup! feat(a): add two"
run
check "case 8 (stale, round 2): fix_diff still named" "$(line fix_diff)" "${REVIEWED}..HEAD"
check "case 8: next is user" "$(line next)" "user (changed after round 2)"

# ---- Case 9: pre-contract verdict, stale -> full ---------------------------

fixture c9
verdict "$(patch_id main)" - - "$HARD_OPEN"
printf 'one\ntwo\nthree\n' > "$REPO/a.txt"
g commit -q -am "fixup! feat(a): add two"
run
check "case 9 (no round, stale): round is unknown" "$(line round)" "unknown"
check "case 9: next is full" "$(line next)" "full"

# ---- Case 10: no patch_id at all -> full -----------------------------------

fixture c10
verdict - - - '[]'
run
check "case 10 (no patch_id): patch is unknown" "$(line patch)" "unknown"
check "case 10: next is full" "$(line next)" "full"

# ---- Case 11: pre-contract verdict whose patch matches -> read as round 1 --

fixture c11
verdict "$(patch_id main)" - - '[]'
run
check "case 11 (no round, current, 0 blocking): next is done" "$(line next)" "done"
verdict "$(patch_id main)" - - "$HARD_OPEN"
run
check "case 11: with a blocking finding, next is fix" "$(line next)" "fix"

# ---- Case 12: empty diff since fixed_point -> user -------------------------

fixture c12
verdict "$(patch_id main)" "$(g rev-parse HEAD)" 1 '[]'
g reset -q --hard main
run
check "case 12 (empty diff): exits 0" "$RC" "0"
check "case 12: next is user" "$(line next)" "user (the diff since main is empty)"

# ---- Exit-2 paths ------------------------------------------------------------

fixture e
run missing.json
check "exit 2 (missing file): exits 2" "$RC" "2"
check "exit 2 (missing file): stderr is one line" "$(printf '%s\n' "$ERR" | wc -l | tr -d ' ')" "1"
check "exit 2 (missing file): stdout is empty" "$OUT" ""

printf '{not json' > "$REPO/review-verdict.json"
run
check "exit 2 (invalid JSON): exits 2" "$RC" "2"
check "exit 2 (invalid JSON): stderr says not computed" "$(has "$ERR" 'state not computed')" "yes"

printf '{"layer": "cross-check", "fixed_point": "no-such-ref", "patch_id": "x", "findings": []}\n' > "$REPO/review-verdict.json"
run
check "exit 2 (fixed_point unresolvable): exits 2" "$RC" "2"
check "exit 2 (fixed_point unresolvable): stderr names it" "$(has "$ERR" "fixed_point 'no-such-ref'")" "yes"

verdict "$(patch_id main)" - 0 '[]'
run
check "exit 2 (round 0): exits 2" "$RC" "2"
check "exit 2 (round 0): stderr names the round" "$(has "$ERR" 'round 0 is not a positive integer')" "yes"

printf '{"layer": "cross-check", "fixed_point": "main"}\n' > "$REPO/review-verdict.json"
run
check "exit 2 (no findings array): exits 2" "$RC" "2"

NOGIT="$WORK/nogit"
mkdir -p "$NOGIT"
cp "$REPO/review-verdict.json" "$NOGIT/"
set +e
OUT="$(cd "$NOGIT" && GIT_CEILING_DIRECTORIES="$WORK" bash "$STATE" review-verdict.json 2>"$WORK/stderr")"
RC=$?
set -e
check "exit 2 (not a git repo): exits 2" "$RC" "2"
check "exit 2 (not a git repo): stderr names it" "$(has "$(cat "$WORK/stderr")" 'not inside a git repository')" "yes"

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
