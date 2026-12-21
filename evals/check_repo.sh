#!/usr/bin/env bash
# Checks the repository rules in AGENTS.md that a program can decide, over
# tracked files only. Run from anywhere: evals/check_repo.sh. Exit 1 on a miss.
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)" || exit 2
fail=0
miss() { echo "FAIL $1"; shift; printf '  %s\n' "$@" | head -20; fail=1; }

# Text files only: grep -I skips binaries.
mapfile -t files < <(git ls-files)

out="$(grep -InP '[\x{2013}\x{2014}]' "${files[@]}" 2>/dev/null)"
[ -z "$out" ] || miss "en or em dash in a tracked file" "$out"

mapfile -t skill_files < <(git ls-files 'skills/*' | grep -v '^skills/spec-viewer/')
out="$(grep -InEi '\b(opus|sonnet|haiku|fable|mythos)\b|gpt-[0-9]|claude-[a-z]+-[0-9]' "${skill_files[@]}" 2>/dev/null)"
[ -z "$out" ] || miss "model name in a skill file (route by role)" "$out"

mapfile -t portable < <(git ls-files 'skills/*' 'agents/*' '*.md' | grep -v '^evals/')
out="$(grep -InE '(/home|/Users)/[A-Za-z0-9_-]+' "${portable[@]}" 2>/dev/null)"
[ -z "$out" ] || miss "personal absolute path" "$out"

for s in skills/*/SKILL.md; do
  d="$(dirname "$s")"
  [ -f "$d/agents/openai.yaml" ] || miss "skill without a Codex descriptor" "$d"
  name="$(sed -n 's/^name: *//p' "$s" | head -1)"
  [ "$name" = "$(basename "$d")" ] || miss "skill name differs from its folder" "$d: $name"
done

while IFS= read -r zh; do
  en="${zh%.zh-TW.md}.md"
  # A record of the retired evals, no longer maintained: its mirror lacks one section.
  [ "$zh" = evals/EVALUATION.zh-TW.md ] && continue
  if [ ! -f "$en" ]; then miss "mirror without its source" "$zh"; continue; fi
  a="$(grep -c '^#' "$en")"; b="$(grep -c '^#' "$zh")"
  [ "$a" = "$b" ] || miss "mirror pair with a different number of headings" "$en: $a, $zh: $b"
done < <(git ls-files '*.zh-TW.md')

[ "$fail" = 0 ] && echo "repo conventions: ok"
exit "$fail"
