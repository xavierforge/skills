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
#       5 the CLI failed or returned no report. On 4 and 5 the CLI's last
#         ERROR line, when it gave one, is printed on stderr first.
# Inside Orca (ORCA_CLI_COMMAND is set) the run is shown in a terminal tab
# titled "Codex review: <axis>" so the owner can watch it; the script still
# waits and prints the report. If the tab cannot be opened it runs unseen and
# says so on stderr. OUTSIDE_REVIEWER_TAB=0 turns the tab off.
# After a report: the script closes the tab it opened and removes its log
# folder; what remains is the report it printed and the CLI's own session
# file. After a failure: the tab stays open and the log folder is kept, both
# named on stderr. OUTSIDE_REVIEWER_KEEP_TAB=1 keeps the tab after a report.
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
    -h|--help) sed -n '2,37p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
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
cmd+=(-o "$OUT/report.txt")
ORCA="${ORCA_CLI_COMMAND:-}"; [ "${OUTSIDE_REVIEWER_TAB:-1}" = 0 ] && ORCA=""

if [ "$DRY" = 1 ]; then
  printf 'command:\n  '; printf '%q ' "${cmd[@]}" --json; printf '"$(cat %q)" </dev/null\n' "$OUT/prompt.txt"
  [ -n "$ORCA" ] && printf 'shown in an Orca terminal tab "Codex review: %s" (without --json); unseen if the tab cannot open\n' "$AXIS"
  printf 'logs: %s\nprompt:\n' "$OUT"; sed 's/^/  /' "$OUT/prompt.txt"
  exit 0
fi

rc=0; shown=0; HANDLE=""
: >"$OUT/stream.jsonl"; : >"$OUT/stderr.log"
if [ -n "$ORCA" ]; then
  # The tab runs this file; whichever side makes the lock folder first owns the
  # run, so a tab that starts late never runs a second review.
  {
    printf '#!/usr/bin/env bash\nmkdir %q 2>/dev/null || exit 0\n' "$OUT/lock"
    printf '%q ' "${cmd[@]}"; printf '"$(cat %q)" </dev/null 2>&1 | tee %q\n' "$OUT/prompt.txt" "$OUT/tab.log"
    printf 'echo "${PIPESTATUS[0]}" >%q\n' "$OUT/exit"
  } >"$OUT/run.sh"
  if "$ORCA" terminal create --worktree "path:$CHECKOUT" --title "Codex review: $AXIS" \
       --command "bash $(printf '%q' "$OUT/run.sh")" --json >"$OUT/orca.log" 2>&1 </dev/null; then
    # The handle of the tab this run created: the only tab it will ever close.
    HANDLE="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["result"]["terminal"]["handle"])' "$OUT/orca.log" 2>/dev/null)"
    for _ in $(seq 1 "${OUTSIDE_REVIEWER_TAB_WAIT:-30}"); do [ -d "$OUT/lock" ] && break; sleep 1; done
    if ! mkdir "$OUT/lock" 2>/dev/null; then
      shown=1; waited=0
      while [ ! -s "$OUT/exit" ] && [ "$waited" -lt $((TIMEOUT + 60)) ]; do sleep 2; waited=$((waited + 2)); done
      rc="$(cat "$OUT/exit" 2>/dev/null || echo 124)"
      tail -n 15 "$OUT/tab.log" >"$OUT/stderr.log" 2>/dev/null
    else
      echo "outside-reviewer: the Orca tab did not start the review, running unseen" >&2
    fi
  else
    mkdir "$OUT/lock" 2>/dev/null
    echo "outside-reviewer: no Orca tab ($(head -c 200 "$OUT/orca.log" | tr '\n' ' ')), running unseen" >&2
  fi
fi
if [ "$shown" = 0 ]; then
  "${cmd[@]}" --json "$(cat "$OUT/prompt.txt")" >"$OUT/stream.jsonl" 2>"$OUT/stderr.log" </dev/null || rc=$?
fi
# Judge by outcome first: the logs hold what the reviewer read and ran, and a
# project's own code may be full of 429. Only a failed run is searched, and
# only in the CLI's own words: the lines starting with ERROR: among the last 15
# of the log, and the stream's own error events. A token count such as 12,429
# on the log's last line is not one of them.
if [ $rc -eq 0 ] && [ -s "$OUT/report.txt" ]; then
  cat "$OUT/report.txt"
  if [ "$shown" = 1 ] && [ "${OUTSIDE_REVIEWER_KEEP_TAB:-0}" != 1 ]; then
    if [ -z "$HANDLE" ] || ! "$ORCA" terminal close --terminal "$HANDLE" --tab >/dev/null 2>&1; then
      echo "outside-reviewer: could not close the tab \"Codex review: $AXIS\", it was left open" >&2
    fi
  fi
  rm -rf "$OUT"; exit 0
fi
[ "$shown" = 1 ] && echo "outside-reviewer: the tab \"Codex review: $AXIS\" was left open for reading" >&2
errs="$(tail -n 15 "$OUT/stderr.log" 2>/dev/null | grep -iE '^error:')"
events="$(python3 - "$OUT/stream.jsonl" <<'PY'
import json, sys
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    try:
        o = json.loads(line)
    except Exception:
        continue
    if not isinstance(o, dict):
        continue
    item = o.get("item") if isinstance(o.get("item"), dict) else {}
    if o.get("type") in ("error", "turn.failed") or (o.get("type") == "item.completed" and item.get("type") == "error"):
        print(json.dumps(o))
PY
)"
reason="$(printf '%s\n' "$errs" | tail -n 1 | cut -c1-300)"
[ -z "$reason" ] && reason="$(printf '%s\n' "$events" | tail -n 1 | cut -c1-300)"
[ -n "$reason" ] && echo "outside-reviewer: the reviewer's CLI ended with: $reason" >&2
if printf '%s\n%s\n' "$errs" "$events" | grep -qiE "$LIMIT_PAT"; then
  echo "outside-reviewer: auth failure or limit, see $OUT; do not retry" >&2; exit 4
fi
echo "outside-reviewer: no report for axis '$AXIS' (exit $rc), see $OUT: review it with the local role" >&2; exit 5
