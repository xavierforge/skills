#!/usr/bin/env bash
# Pin a role to a model in that role's source file for one harness.
#
# Usage: set-role-model.sh <role> <claude|codex> <model> [effort] [--install]
#   <role>     too-te | sai-hu | kiam-tsa | Explore
#   claude     edits `model:` in agents/claude/<role>.md frontmatter (this
#              format has no effort field, so an effort is refused)
#   codex      edits `model` and, when given, `model_reasoning_effort` in
#              agents/codex/<role>.toml (trailing comments are kept)
#   --install  codex only: re-copy agents/codex/*.toml into the user-wide
#              agents folder; without it the copy command is printed
#
# Touches no other field and no other file. Validates that the file still
# parses and that only the target lines changed, then prints the diff. Test a
# candidate first (evals/roles/run_role_eval.sh <role> --model <id>); the
# runbook is "Changing a role's model" in AGENTS.md.
#
# Environment (tests point these at temp copies):
#   ROLE_AGENTS_DIR     source folder (default: this script's folder)
#   CODEX_HOME          codex home (default ~/.codex); install goes to $CODEX_HOME/agents
#   CLAUDE_AGENTS_DIR   installed Claude roles (default ~/.claude/agents), only checked, never written
set -euo pipefail

SRC="${ROLE_AGENTS_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"
die() { echo "ABORT: $*" >&2; exit 1; }

INSTALL=0; ARGS=()
for a in "$@"; do
  case "$a" in --install) INSTALL=1 ;; -h|--help) sed -n '4,20p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;; *) ARGS+=("$a") ;; esac
done
[ ${#ARGS[@]} -ge 3 ] && [ ${#ARGS[@]} -le 4 ] || die "usage: set-role-model.sh <role> <claude|codex> <model> [effort] [--install]"
ROLE="${ARGS[0]}"; HARNESS="${ARGS[1]}"; MODEL="${ARGS[2]}"; EFFORT="${ARGS[3]:-}"

case "$ROLE" in too-te|sai-hu|kiam-tsa) STEM_C="$ROLE"; STEM_X="$ROLE" ;; Explore|explore) STEM_C=Explore; STEM_X=explore ;;
  *) die "unknown role '$ROLE' (too-te, sai-hu, kiam-tsa, Explore)" ;; esac
[[ "$MODEL" =~ ^[A-Za-z0-9._:/@-]+$ ]] || die "model id '$MODEL' holds unexpected characters"
if [ -n "$EFFORT" ]; then
  case "$EFFORT" in minimal|low|medium|high|xhigh|max|ultra) ;; *) die "unknown effort '$EFFORT'" ;; esac
fi
case "$HARNESS" in
  claude) FILE="$SRC/claude/$STEM_C.md"
          [ -z "$EFFORT" ] || die "the Claude role format has no effort field; omit the effort" ;;
  codex)  FILE="$SRC/codex/$STEM_X.toml" ;;
  *) die "unknown harness '$HARNESS' (claude, codex)" ;;
esac
[ -f "$FILE" ] || die "no role file $FILE"
[ "$INSTALL" = 0 ] || [ "$HARNESS" = codex ] || die "--install applies to codex only (Claude roles are symlinked)"

TMP="$(mktemp)"; trap 'rm -f "$TMP"' EXIT
python3 - "$HARNESS" "$FILE" "$TMP" "$MODEL" "$EFFORT" <<'PY'
import re, sys
harness, path, tmp, model, effort = sys.argv[1:]
lines = open(path, encoding="utf-8").read().split("\n")
targets = {}
if harness == "claude":
    if lines[0] != "---":
        sys.exit("ABORT: no frontmatter")
    end = lines.index("---", 1)
    for i in range(1, end):
        if re.match(r"model:\s*\S", lines[i]):
            targets[i] = f"model: {model}"
    if len(targets) != 1:
        sys.exit("ABORT: expected exactly one model: line in the frontmatter")
else:
    first_table = next((i for i, l in enumerate(lines) if l.startswith("[")), len(lines))
    want = {"model": model}
    if effort:
        want["model_reasoning_effort"] = effort
    for key, val in want.items():
        hits = [i for i in range(first_table) if re.match(rf'{key}\s*=\s*"[^"]*"', lines[i])]
        if len(hits) != 1:
            sys.exit(f"ABORT: expected exactly one top-level {key} line")
        i = hits[0]
        targets[i] = re.sub(rf'^({key}\s*=\s*)"[^"]*"', lambda m: f'{m.group(1)}"{val}"', lines[i])
new = list(lines)
for i, v in targets.items():
    new[i] = v
open(tmp, "w", encoding="utf-8").write("\n".join(new))

# Validate: still parses, the new values read back, nothing else moved.
changed = [i for i in range(len(lines)) if lines[i] != new[i]]
assert len(new) == len(lines) and set(changed) <= set(targets), "unexpected change"
if harness == "claude":
    fm = new[1:new.index("---", 1)]
    got = [l.split(":", 1)[1].strip() for l in fm if l.startswith("model:")]
    assert got == [model], got
    keys = lambda ls: [l.split(":", 1)[0] for l in ls if ":" in l and not l.startswith("#")]
    assert keys(fm) == keys(lines[1:lines.index("---", 1)])
else:
    import tomllib
    before = tomllib.loads("\n".join(lines))
    after = tomllib.loads("\n".join(new))
    assert after["model"] == model
    if effort:
        assert after["model_reasoning_effort"] == effort
    for k in set(before) | set(after):
        if k not in ("model", "model_reasoning_effort"):
            assert before.get(k) == after.get(k), k
    if not effort:
        assert before.get("model_reasoning_effort") == after.get("model_reasoning_effort")
PY

if cmp -s "$FILE" "$TMP"; then
  echo "$ROLE ($HARNESS) already pinned as requested; nothing changed."
else
  diff -u --label "a/${FILE#"$SRC"/}" --label "b/${FILE#"$SRC"/}" "$FILE" "$TMP" || true
  cat "$TMP" >"$FILE"
  echo "updated $FILE"
fi

if [ "$HARNESS" = codex ]; then
  DEST="${CODEX_HOME:-$HOME/.codex}/agents"
  if [ "$INSTALL" = 1 ]; then
    mkdir -p "$DEST" && cp "$SRC"/codex/*.toml "$DEST"/
    echo "installed: copied $SRC/codex/*.toml to $DEST (Codex reads copies only)"
  else
    echo "not installed yet; to take effect run: mkdir -p $DEST && cp $SRC/codex/*.toml $DEST/"
  fi
else
  LINK="${CLAUDE_AGENTS_DIR:-$HOME/.claude/agents}/$STEM_C.md"
  if [ -L "$LINK" ] && [ "$(readlink -f "$LINK")" = "$(readlink -f "$FILE")" ]; then
    echo "in effect: $LINK is a symlink to this file"
  else
    echo "warning: $LINK is not a symlink to $FILE; run the Claude roster step of the setup runbook in AGENTS.md"
  fi
fi
