#!/usr/bin/env bash
# Review convergence state: reads a cross-check review-verdict.json and prints
# where the review loop stands and what the next move is, so "is the review
# done" is a computed line, not a judgement made fresh each session.
#
# Usage: verdict-state.sh <path/to/review-verdict.json>   (repo as cwd)
#
# Stdout, fixed keys in this order:
#   patch: current | stale | unknown
#   round: <n> | unknown
#   blocking: <findings with severity hard and actioned not true>
#   fix_diff: <reviewed_head>..HEAD | none | unavailable (<reason>)
#   next: done | fix | follow-up | full | user (<reason>)
#
# The patch id is recomputed with exactly the command cross-check's SKILL.md
# step 6 documents, against the verdict's own fixed_point. The fix diff is
# isolatable when reviewed_head resolves and shares its merge-base with HEAD
# (relative to fixed_point): that holds across an autosquash rebase on the same
# base, where reviewed_head is no longer an ancestor of HEAD but
# `git diff <reviewed_head> HEAD` is still exactly the fix.
#
# Exit codes: 0 means the state was computed. 2 means it was NOT (missing file,
# invalid JSON, no python3, not a git repo, fixed_point unresolvable, malformed
# round), with a one-line reason on stderr. A non-zero exit is never "done".
set -uo pipefail

die() {
  printf 'verdict-state: state not computed: %s\n' "$1" >&2
  exit 2
}

[ $# -eq 1 ] || die "usage: verdict-state.sh <path/to/review-verdict.json>"
VERDICT="$1"

command -v python3 >/dev/null 2>&1 || die "python3 is not installed"
git rev-parse --git-dir >/dev/null 2>&1 || die "not inside a git repository"
[ -f "$VERDICT" ] || die "no verdict file at '${VERDICT}'"

# Parse once with python3 (stdlib only): "ok" then one field per line (absent
# fields print empty), or "error" then the reason.
PARSED="$(python3 -I - "$VERDICT" <<'PY'
import json, sys

def out(*lines):
    print("\n".join(lines))
    sys.exit(0)

path = sys.argv[1]
try:
    with open(path, encoding="utf-8") as fh:
        v = json.load(fh)
except (OSError, ValueError) as e:
    out("error", f"'{path}' is not valid JSON ({type(e).__name__})")
if not isinstance(v, dict):
    out("error", f"'{path}' is not a JSON object")
findings = v.get("findings")
if not isinstance(findings, list):
    out("error", f"'{path}' has no findings array")
r = v.get("round")
if r is None:
    r = ""
elif isinstance(r, bool) or not isinstance(r, int) or r < 1:
    out("error", f"round {json.dumps(r)} is not a positive integer")

def field(k):
    x = v.get(k)
    return "" if x is None else str(x)

blocking = sum(1 for f in findings
               if isinstance(f, dict) and f.get("severity") == "hard" and f.get("actioned") is not True)
out("ok", field("fixed_point"), field("patch_id"), field("reviewed_head"), str(r), str(blocking))
PY
)" || die "python3 failed to read '${VERDICT}'"

{
  IFS= read -r STATUS
  IFS= read -r FIXED_POINT
  IFS= read -r PATCH_ID
  IFS= read -r REVIEWED_HEAD
  IFS= read -r ROUND
  IFS= read -r BLOCKING
} <<EOF
$PARSED
EOF
[ "$STATUS" = ok ] || die "$FIXED_POINT"
[ -n "$ROUND" ] || ROUND=unknown

[ -n "$FIXED_POINT" ] || die "verdict has no fixed_point"
# The patch-id excludes are cwd-relative pathspecs, so run from the top level.
cd "$(git rev-parse --show-toplevel)" || die "cannot enter the repository top level"
git rev-parse --verify --quiet "${FIXED_POINT}^{commit}" >/dev/null \
  || die "fixed_point '${FIXED_POINT}' does not resolve to a commit"
BASE_NOW="$(git merge-base "$FIXED_POINT" HEAD 2>/dev/null)" \
  || die "no merge-base between '${FIXED_POINT}' and HEAD"

# Exactly cross-check SKILL.md step 6.
CURRENT_ID="$(git diff "${FIXED_POINT}...HEAD" -- ':!*review-verdict.json' ':!*diff-review.*' ':!*diff.patch' ':!*preflight-status.md' ':!*decisions.md' | git patch-id --stable | cut -d' ' -f1)"

if [ -z "$PATCH_ID" ]; then
  PATCH=unknown
elif [ "$PATCH_ID" = "$CURRENT_ID" ]; then
  PATCH=current
else
  PATCH=stale
fi

# Isolate the fix diff (only meaningful once the patch has moved).
ISOLATED=no
case "$PATCH" in
  current) FIX_DIFF=none ;;
  unknown) FIX_DIFF="unavailable (verdict has no patch_id)" ;;
  stale)
    if [ -z "$REVIEWED_HEAD" ]; then
      FIX_DIFF="unavailable (verdict has no reviewed_head)"
    elif ! git rev-parse --verify --quiet "${REVIEWED_HEAD}^{commit}" >/dev/null; then
      FIX_DIFF="unavailable (reviewed_head ${REVIEWED_HEAD} is not a commit here)"
    elif [ "$(git merge-base "$FIXED_POINT" "$REVIEWED_HEAD" 2>/dev/null)" != "$BASE_NOW" ]; then
      FIX_DIFF="unavailable (the branch base moved since the review)"
    else
      FIX_DIFF="${REVIEWED_HEAD}..HEAD"
      ISOLATED=yes
    fi
    ;;
esac

# A pre-contract verdict whose patch still matches is read as round 1.
EFFECTIVE_ROUND="$ROUND"
[ "$ROUND" = unknown ] && EFFECTIVE_ROUND=1

if [ -z "$CURRENT_ID" ]; then
  NEXT="user (the diff since ${FIXED_POINT} is empty)"
elif [ "$PATCH" = unknown ]; then
  NEXT=full
elif [ "$PATCH" = current ]; then
  if [ "$BLOCKING" -eq 0 ]; then
    NEXT=done
  elif [ "$EFFECTIVE_ROUND" -eq 1 ]; then
    NEXT=fix
  else
    NEXT="user (blocking findings remain after round 2)"
  fi
elif [ "$ROUND" = unknown ]; then
  NEXT=full
elif [ "$ROUND" -ge 2 ]; then
  NEXT="user (changed after round 2)"
elif [ "$ISOLATED" = yes ]; then
  NEXT=follow-up
else
  REASON="${FIX_DIFF#unavailable (}"
  NEXT="user (fix diff cannot be isolated: ${REASON%)})"
fi

printf 'patch: %s\nround: %s\nblocking: %s\nfix_diff: %s\nnext: %s\n' \
  "$PATCH" "$ROUND" "$BLOCKING" "$FIX_DIFF" "$NEXT"
