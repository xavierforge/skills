#!/usr/bin/env bash
# Runs one axis of an `inspect` review as kiam-tsa on the other vendor's CLI
# (codex exec), for the `## Reviewer` line of a project's specs/project.md.
# The owner writes that line; it permits this reviewer to read the project's
# source and spec. The model, effort, sandbox and role instructions come from
# agents/codex/kiam-tsa.toml beside this script, never from the command line.
#
# Usage:
#   outside-reviewer.sh [--axes <a,b>] [--dry-run] --axis <spec|standards|smells|risk>
#       --common <reviewer-common.md> --axis-file <axis-*.md> --diff '<diff command>'
#       --commit <sha> --spec <spec.md> --project <project.md> [--stage <stage>]
#       [--checkout <dir>]
#
#   --axes      the axes sent outside (default: all four). Put it on the
#               `## Reviewer` line; an --axis outside the list exits 3, which
#               inspect treats as "did not start" and reviews locally.
#   --dry-run   print the exact command and the prompt, call no model.
#   --checkout  the checkout to review (default: the current directory).
#   --stage     required for the risk axis.
#
# Output: the report on stdout, in the shape reviewer-common.md asks for.
# A review can take more than 10 minutes: run it in the background and wait
# for it, never under a short foreground timeout.
# Exit: 0 report printed; 2 bad arguments; 3 axis not routed outside;
#       4 auth failure, rate limit or usage limit (do not retry);
#       5 the CLI failed or returned no report.
# Environment: OUTSIDE_REVIEWER_TIMEOUT seconds (default 1800),
#   OUTSIDE_REVIEWER_CODEX_BIN (tests point it at a fake).
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROLE_FILE="$HERE/codex/kiam-tsa.toml"
CODEX_BIN="${OUTSIDE_REVIEWER_CODEX_BIN:-codex}"
TIMEOUT="${OUTSIDE_REVIEWER_TIMEOUT:-1800}"
ALL_AXES="spec standards smells risk"
LIMIT_PAT='rate.?limit|usage limit|quota|unauthor|\b(401|429)\b'

bad() { echo "outside-reviewer: $*" >&2; exit 2; }

AXES="spec,standards,smells,risk"; DRY=0
AXIS=""; COMMON=""; AXIS_FILE=""; DIFF=""; COMMIT=""; SPEC=""; PROJECT=""; STAGE=""; CHECKOUT="$PWD"
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY=1; shift ;;
    --axes|--axis|--common|--axis-file|--diff|--commit|--spec|--project|--stage|--checkout)
      [ $# -ge 2 ] || bad "$1 needs a value"
      case "$1" in
        --axes) AXES="$2" ;; --axis) AXIS="$2" ;; --common) COMMON="$2" ;;
        --axis-file) AXIS_FILE="$2" ;; --diff) DIFF="$2" ;; --commit) COMMIT="$2" ;;
        --spec) SPEC="$2" ;; --project) PROJECT="$2" ;; --stage) STAGE="$2" ;;
        --checkout) CHECKOUT="$2" ;;
      esac
      shift 2 ;;
    -h|--help) sed -n '2,28p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) bad "unknown argument: $1" ;;
  esac
done

known() { case " $ALL_AXES " in *" $1 "*) return 0 ;; esac; return 1; }
[ -n "$AXIS" ] || bad "--axis is required"
known "$AXIS" || bad "unknown axis '$AXIS' (known: $ALL_AXES)"
for a in ${AXES//,/ }; do known "$a" || bad "unknown axis '$a' in --axes"; done
case ",$AXES," in
  *",$AXIS,"*) ;;
  *) echo "outside-reviewer: axis '$AXIS' is not routed outside (--axes $AXES): review it with the local role" >&2; exit 3 ;;
esac
for pair in "--common:$COMMON" "--axis-file:$AXIS_FILE" "--spec:$SPEC" "--project:$PROJECT"; do
  [ -n "${pair#*:}" ] || bad "${pair%%:*} is required"
  [ -f "${pair#*:}" ] || bad "${pair%%:*} is not a file: ${pair#*:}"
done
[ -n "$DIFF" ] || bad "--diff is required"
[ -n "$COMMIT" ] || bad "--commit is required"
[ "$AXIS" != risk ] || [ -n "$STAGE" ] || bad "--stage is required for the risk axis"
[ -d "$CHECKOUT" ] || bad "--checkout is not a directory: $CHECKOUT"
[ -f "$ROLE_FILE" ] || bad "role file missing: $ROLE_FILE"

abs() { (cd "$(dirname "$1")" && printf '%s/%s\n' "$PWD" "$(basename "$1")"); }
COMMON="$(abs "$COMMON")"; AXIS_FILE="$(abs "$AXIS_FILE")"; SPEC="$(abs "$SPEC")"; PROJECT="$(abs "$PROJECT")"
CHECKOUT="$(cd "$CHECKOUT" && pwd)"

OUT="$(mktemp -d "${TMPDIR:-/tmp}/outside-reviewer.XXXXXX")" || bad "cannot create a temporary folder"
eval "$(python3 - "$ROLE_FILE" "$OUT/role.txt" <<'PY'
import shlex, sys, tomllib
d = tomllib.load(open(sys.argv[1], "rb"))
open(sys.argv[2], "w", encoding="utf-8").write(d.get("developer_instructions", "").strip() + "\n")
for k in ("model", "model_reasoning_effort", "sandbox_mode"):
    print(f"ROLE_{k.upper()}={shlex.quote(d.get(k, ''))}")
PY
)"
[ -n "${ROLE_MODEL:-}" ] || bad "no model in $ROLE_FILE"

{
  cat "$OUT/role.txt"
  printf '\n---\n\nReview one axis of one change: %s.\n\n' "$AXIS"
  printf 'Read these two files first and follow them:\n- %s\n- %s\n\n' "$COMMON" "$AXIS_FILE"
  printf 'Checkout: %s\nDiff command: %s\nCommit under review: %s\nSpec: %s\nProject notes: %s\n' \
    "$CHECKOUT" "$DIFF" "$COMMIT" "$SPEC" "$PROJECT"
  [ -n "$STAGE" ] && printf 'Stage: %s\n' "$STAGE"
  printf '\nYour final message is the report and nothing else.\n'
} >"$OUT/prompt.txt"

cmd=(env -u OPENAI_API_KEY -u OPENAI_BASE_URL -u CLAUDECODE
     timeout "$TIMEOUT" "$CODEX_BIN" exec --skip-git-repo-check --ignore-user-config
     -s "${ROLE_SANDBOX_MODE:-workspace-write}" -C "$CHECKOUT" -m "$ROLE_MODEL")
[ -n "${ROLE_MODEL_REASONING_EFFORT:-}" ] && cmd+=(-c "model_reasoning_effort=\"$ROLE_MODEL_REASONING_EFFORT\"")
cmd+=(--json -o "$OUT/report.txt")

if [ "$DRY" = 1 ]; then
  printf 'command:\n  '; printf '%q ' "${cmd[@]}"; printf '"$(cat %q)" </dev/null\n' "$OUT/prompt.txt"
  printf 'logs: %s\nprompt:\n' "$OUT"; sed 's/^/  /' "$OUT/prompt.txt"
  exit 0
fi

rc=0
"${cmd[@]}" "$(cat "$OUT/prompt.txt")" >"$OUT/stream.jsonl" 2>"$OUT/stderr.log" </dev/null || rc=$?
# Judge by outcome first: the stream holds everything the reviewer read, and a
# project's own code may be full of 429. Only a failed run is searched for a
# limit, and only in stderr and the stream's own error events.
if [ $rc -eq 0 ] && [ -s "$OUT/report.txt" ]; then
  cat "$OUT/report.txt"; rm -rf "$OUT"; exit 0
fi
if grep -qiE "$LIMIT_PAT" "$OUT/stderr.log" || python3 - "$OUT/stream.jsonl" "$LIMIT_PAT" <<'PY'
import json, re, sys
pat = re.compile(sys.argv[2], re.I)
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    try:
        o = json.loads(line)
    except Exception:
        continue
    if not isinstance(o, dict):
        continue
    item = o.get("item") if isinstance(o.get("item"), dict) else {}
    if o.get("type") in ("error", "turn.failed") or (o.get("type") == "item.completed" and item.get("type") == "error"):
        if pat.search(json.dumps(o)):
            sys.exit(0)
sys.exit(1)
PY
then
  echo "outside-reviewer: auth failure or limit, see $OUT; do not retry" >&2; exit 4
fi
echo "outside-reviewer: no report for axis '$AXIS' (exit $rc), see $OUT: review it with the local role" >&2; exit 5
