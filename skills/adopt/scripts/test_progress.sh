#!/usr/bin/env bash
# Test for progress.py: the contract's own example data must produce the
# contract's example progress block, and every validation rule must stop the
# rewrite with a file:line message while leaving README.md untouched.
#
# Fixtures are built in a temp dir; the spec.md, record.md and progress block
# examples are read straight from the contract documents, so a contract edit
# that breaks the round trip fails here. Pure local filesystem, no network.
# Usage: test_progress.sh
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export SPECS_DATE=2026-12-16
PROGRESS="$HERE/progress.py"
CONTRACTS="$HERE/../references/contracts"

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

# Prints the Nth ```markdown fence of a contract file (1-based).
fence() {
  awk -v want="$2" '/^```markdown$/ { n++; inside = (n == want); next }
    /^```$/ { inside = 0; next } inside' "$1"
}

# Runs progress.py on $ROOT; sets OUT, ERR, RC.
run() {
  set +e
  OUT="$(python3 "$PROGRESS" --root "$ROOT" "$@" 2>"$WORK/stderr")"
  RC=$?
  set -e
  ERR="$(cat "$WORK/stderr")"
}

# task <id> <box> <status> [covers] [depends] [title] [files]: one task in the
# contract's shape; a verified task gets Evidence, any other an empty one.
task() {
  local evidence=''
  [ "$3" = verified ] && evidence=' 7c21e0a, verification/phase-1.md'
  printf -- '- [%s] **%s** %s\n  - Behavior: b\n  - Depends: %s\n  - Covers: %s\n  - Files: %s\n  - Status: %s\n  - Evidence:%s\n\n' \
    "$2" "$1" "${6:-Title of $1}" "${5:-none}" "${4:-E1}" "${7:-src/a.rs}" "$3" "$evidence"
}

# ---- Fixture: the contract's example change -------------------------------

ROOT="$WORK/repo"
CH="$ROOT/specs/changes/drop-unsupported-params"
mkdir -p "$CH"
# The tasks.md example reviews E3, which the spec.md example lacks; the
# fixture adds an E3 so the cross-file checks pass on the contract data.
fence "$CONTRACTS/spec.md" 2 | awk '/^## Variations$/ {
    print "### E3 Dropped parameter is reported on a stream"
    print "- Rule: A streamed response reports dropped parameters too."
    print "- Example: streamed request with `temperature` -> header `x-router-dropped-params: temperature`."
    print "- Observe: response header."
    print "- Precondition: none" } 1' > "$CH/spec.md"
cp "$CH/spec.md" "$WORK/spec.good"
# The record.md example lacks an Outcome row and an assumption; the fixture
# adds both so the handoff example shows a goal and an open assumption.
{
  printf '| Outcome | Every dropped parameter leaves a visible record |\n'
  fence "$CONTRACTS/record.md" 3
  printf '### R13 | assumption | open\n- Date: 2026-12-16 | Task: T4\n- Assumed: Gemini ignores `n` above 1 without an error, as its API reference says\n- Basis: provider docs\n- Evidence: docs/gemini-notes.md\n'
} > "$CH/record.md"
{
  printf 'Baseline: 4b8e2d1c9a7f3e6b5d0c2a1f8e7d6c5b4a3f2e1d\nBranch: feat/drop-unsupported-params\n## Phase 1: Thinnest path\n\n'
  task T1 x verified 'E1, INV-1' none 'Drop one parameter end to end' 'src/adapters/anthropic.rs, src/trace.rs'
  task T2 x verified E1 T1 'Report drops in the trace' src/trace.rs
  printf 'Review at phase end: E1\n## Phase 2: Every provider\n\n'
  task T3 ' ' 'blocked (R12)' 'E2, V1, INV-1, INV-3' T1 'Anthropic adapter parameter translation' src/adapters/anthropic.rs
  task T4 ' ' implemented E2 'T1, T3' 'Gemini adapter parameter translation' src/adapters/gemini.rs
  task T5 ' ' pending E3 T3 'Report drops on a stream' src/stream.rs
  task T6 ' ' pending E3 none 'Stream trace span' 'src/stream.rs, src/trace.rs'
  printf 'Review at phase end: E2\n'
} > "$CH/tasks.md"
cp "$CH/tasks.md" "$WORK/tasks.good"
# handoff.md: only the hand-written Notes of the contract example; the script
# must regenerate everything above it and keep the Notes.
fence "$CONTRACTS/handoff.md" 2 | sed -n '/^## Notes$/,$p' > "$CH/handoff.md"
HANDOFF="$CH/handoff.md"

# README: the contract example's Coverage with a stale block.
fence "$CONTRACTS/specs-readme.md" 2 | sed '/<!-- progress:begin -->/q' > "$ROOT/specs/README.md"
printf 'No active changes.\n<!-- progress:end -->\n' >> "$ROOT/specs/README.md"

# ---- Case 1: contract example data gives the contract example block --------

run --check
check "case 1 (stale block): --check exits 1" "$RC" "1"
check "case 1: --check names the stale block" "$(has "$ERR" 'progress block is stale')" "yes"
run
check "case 1: rewrite exits 0" "$RC" "0"
check "case 1: README equals the contract example" \
  "$(cmp -s "$ROOT/specs/README.md" <(fence "$CONTRACTS/specs-readme.md" 2) && echo same || echo differs)" "same"
check "case 1: handoff.md equals the contract example (HEAD line aside: no git here)" \
  "$(cmp -s "$HANDOFF" <(fence "$CONTRACTS/handoff.md" 2 | grep -v '^- HEAD: ') && echo same || echo differs)" "same"
run --check
check "case 1: --check after rewrite exits 0" "$RC" "0"

# ---- Case 2: a status change makes the block stale -------------------------

sed -i 's/^- \[ \] \*\*T4\*\*/- [x] **T4**/; /T4/,/Evidence/ { s/Status: implemented/Status: verified/; s/Evidence:$/Evidence: 9a1b2c3/; }' "$CH/tasks.md"
cp "$ROOT/specs/README.md" "$WORK/readme.before"
run --check
check "case 2 (T4 verified): --check exits 1" "$RC" "1"
check "case 2: --check wrote nothing" "$(cmp -s "$ROOT/specs/README.md" "$WORK/readme.before" && echo same)" "same"
check "case 2: --check names the stale handoff.md" \
  "$(has "$ERR" 'specs/changes/drop-unsupported-params/handoff.md: is stale')" "yes"
run
check "case 2: rewrite counts the new verified task" \
  "$(has "$(cat "$ROOT/specs/README.md")" '| 2: Every provider | 4 | 0 | 1 | 1 | E2 |')" "yes"

# ---- Case 3: validation failures leave README untouched --------------------

cp "$ROOT/specs/README.md" "$WORK/readme.before"
cp "$HANDOFF" "$WORK/handoff.before"
cp "$WORK/tasks.good" "$CH/tasks.md"
invalid() {
  local desc="$1" want="$2"
  run
  check "$desc: exits 1" "$RC" "1"
  check "$desc: stderr says '$want'" "$(has "$ERR" "$want")" "yes"
  check "$desc: README and handoff.md untouched" \
    "$(cmp -s "$ROOT/specs/README.md" "$WORK/readme.before" && cmp -s "$HANDOFF" "$WORK/handoff.before" && echo same)" "same"
  cp "$WORK/tasks.good" "$CH/tasks.md"
  cp "$WORK/spec.good" "$CH/spec.md"
}

sed -i 's/^- \[ \] \*\*T4\*\*/- [x] **T4**/' "$CH/tasks.md"
invalid "case 3a (checkbox [x], Status implemented)" "tasks.md:32: T4 checkbox is [x] but Status is 'implemented'"
sed -i 's/^- \[x\] \*\*T2\*\*/- [ ] **T2**/' "$CH/tasks.md"
invalid "case 3b (checkbox [ ], Status verified)" "T2 checkbox is [ ] but Status is 'verified'"
sed -i 's/Status: blocked (R12)/Status: blocked (R99)/' "$CH/tasks.md"
invalid "case 3c (blocked by a missing record entry)" "T3 is blocked by R99, which record.md does not have"
sed -i 's/Status: pending/Status: done/' "$CH/tasks.md"
invalid "case 3d (unknown Status)" "unknown Status 'done'"
sed -i 's/\*\*T6\*\*/**T5**/' "$CH/tasks.md"
invalid "case 3e (duplicate id)" "duplicate task id T5"
sed -i '/Review at phase end: E1/d' "$CH/tasks.md"
invalid "case 3f (phase without review line)" "Phase 1 has no 'Review at phase end:' line"
sed -i '0,/  - Covers: E1/{/  - Covers: E1/d}' "$CH/tasks.md"
invalid "case 3g (missing field)" "tasks.md:5: T1 is missing Covers"

# ---- Case 5: tasks.md checked against spec.md ------------------------------

sed -i 's/Covers: E2, V1, INV-1, INV-3/Covers: E2, V1, INV-1, INV-3, E9/' "$CH/tasks.md"
invalid "case 5a (Covers names an id the spec lacks)" "tasks.md:27: T3 covers E9, which spec.md does not have"
sed -i 's/Covers: E2, V1, INV-1, INV-3/Covers: E2, INV-1, INV-3/' "$CH/tasks.md"
invalid "case 5b (spec variation covered by no task)" "spec.md:18: V1 is not in any task's Covers"
sed -i 's/Covers: E2, V1, INV-1, INV-3/Covers: E2, V1, INV-1/' "$CH/tasks.md"
invalid "case 5b (new invariant covered by no task)" "INV-3 is not in any task's Covers"
sed -i 's/Depends: T1, T3/Depends: T1, T5/' "$CH/tasks.md"
invalid "case 5c (Depends on a later task)" "tasks.md:34: T4 depends on T5, which is not an earlier task"
sed -i 's/Depends: T1, T3/Depends: T1, T42/' "$CH/tasks.md"
invalid "case 5c (Depends on a missing task)" "T4 depends on T42, which is not an earlier task"
sed -i 's/Review at phase end: E2$/Review at phase end: E2, E4/' "$CH/tasks.md"
invalid "case 5d (review line names an id the spec lacks)" "tasks.md:56: Phase 2 reviews E4, which spec.md does not have"
sed -i 's/^### Phase 2$/### Unassigned/' "$CH/spec.md"
invalid "case 5e (block left under Unassigned)" "block 'Parameter support per provider' is still under Unassigned"
printf '## Phase 3: Later\n\n' >> "$CH/tasks.md"
task T7 ' ' pending E1 >> "$CH/tasks.md"
printf 'Review at phase end: E1\n' >> "$CH/tasks.md"
invalid "case 5f (phase without a Detail phase)" "tasks.md:57: Phase 3 has no '### Phase 3' under Detail in spec.md"

# ---- Case 6: shared validator rules ------------------------------------------

sed -i '/\*\*T2\*\*/,/Evidence/ s/Evidence: .*/Evidence:/' "$CH/tasks.md"
invalid "case 6a (verified task with empty Evidence)" "tasks.md:19: T2 is verified but its Evidence is empty"
sed -i 's/^## Phase 2: Every provider$/## Phase 1: Every provider/' "$CH/tasks.md"
invalid "case 6b (duplicate tasks phase)" "tasks.md:22: duplicate Phase 1 (first at line 3)"
sed -i 's/^## Phase 1: Thinnest path$/## Phase 3: Thinnest path/' "$CH/tasks.md"
invalid "case 6c (tasks phases not ascending)" "tasks.md:22: Phase 2 comes after Phase 3; phase numbers must ascend"
sed -i 's/^### Phase 2$/### Phase 1/' "$CH/spec.md"
invalid "case 6d (duplicate Detail phase)" "duplicate '### Phase 1' under Detail"
printf '### Phase 3\n#### current/routing.md | Add | Later\nx\n' >> "$CH/spec.md"
invalid "case 6e (Detail phase with no tasks phase)" "'### Phase 3' under Detail has no '## Phase 3' in tasks.md"
sed -i 's/^#### current\/routing.md | Add | Parameter support per provider$/#### current\/routing.md | Append | Parameter support per provider/' "$CH/spec.md"
L="$(grep -n '| Append |' "$CH/spec.md" | cut -d: -f1)"
invalid "case 6f (malformed block line)" "spec.md:$L: malformed or misplaced block heading"
sed -i '/^## Detail$/a #### current/routing.md | Add | Stray' "$CH/spec.md"
L="$(grep -n '| Stray$' "$CH/spec.md" | cut -d: -f1)"
invalid "case 6g (block outside a phase)" "spec.md:$L: malformed or misplaced block heading"

# Baseline example: current behaviour the change replaces, never covered.
baseline() {
  awk -v title="$1" '/^## Variations$/ { print "### E4 " title
    print "- Rule: A request with `temperature` to an Anthropic model is rejected."
    print "- Example: request with `temperature` -> 400."
    print "- Observe: response status."
    print "- Precondition: none" } 1' "$WORK/spec.good" > "$CH/spec.md"
}
baseline 'Temperature is rejected (baseline)'
run
check "case 6h (uncovered baseline example): exits 0" "$RC" "0"
cp "$ROOT/specs/README.md" "$WORK/readme.before"
cp "$HANDOFF" "$WORK/handoff.before"
baseline 'Temperature is rejected (baseline)'
sed -i 's/Covers: E2, V1, INV-1, INV-3/Covers: E2, V1, INV-1, INV-3, E4/' "$CH/tasks.md"
invalid "case 6h (Covers names a baseline example)" "tasks.md:27: T3 covers E4, which is a baseline example (spec.md:"
baseline 'Temperature is rejected (baseline)'
sed -i 's/Review at phase end: E2$/Review at phase end: E2, E4/' "$CH/tasks.md"
invalid "case 6h (review line names a baseline example)" "tasks.md:56: Phase 2 reviews E4, which is a baseline example"
baseline 'Temperature is rejected (existing)'
invalid "case 6i (uncovered existing example)" "E4 is not in any task's Covers"

# ---- Case 7: handoff.md staleness and Notes ----------------------------------

run
sed -i 's/^- Date: .*/- Date: 2026-01-01/; /^- Date: /a - HEAD: deadbee' "$HANDOFF"
cp "$HANDOFF" "$WORK/handoff.before"
run --check
check "case 7a (only Date and HEAD differ): --check exits 0" "$RC" "0"
run
check "case 7a: rerun leaves handoff.md untouched" "$(cmp -s "$HANDOFF" "$WORK/handoff.before" && echo same)" "same"
printf 'A second note line.\n' >> "$HANDOFF"
run --check
check "case 7b (Notes edited): --check exits 0" "$RC" "0"
sed -i 's/^- Goal: .*/- Goal: something else/' "$HANDOFF"
run --check
check "case 7c (generated line edited): --check exits 1" "$RC" "1"
check "case 7c: --check names handoff.md" "$(has "$ERR" 'handoff.md: is stale')" "yes"
run
check "case 7c: rerun restores the generated line" "$(grep -c '^- Goal: Every dropped parameter leaves a visible record$' "$HANDOFF")" "1"
check "case 7c: rerun keeps the Notes verbatim" "$(sed -n '/^## Notes$/,$p' "$HANDOFF")" \
  "$(fence "$CONTRACTS/handoff.md" 2 | sed -n '/^## Notes$/,$p'; printf 'A second note line.')"

# ---- Case 4: no active change; missing markers append the block ------------

ROOT="$WORK/empty"
mkdir -p "$ROOT/specs/changes"
printf '# Specs\nA router.\n' > "$ROOT/specs/README.md"
run
check "case 4 (no change, no markers): exits 0" "$RC" "0"
check "case 4: block appended after the hand part" "$(cat "$ROOT/specs/README.md")" \
  "$(printf '# Specs\nA router.\n<!-- progress:begin -->\nNo active changes.\n<!-- progress:end -->')"
run --check
check "case 4: --check is clean afterwards" "$RC" "0"

# ---- Case 8: next step from state, HEAD in a git repository ------------------

ROOT="$WORK/steps"
CH="$ROOT/specs/changes/one"
HANDOFF="$CH/handoff.md"
mkdir -p "$CH"
git init --quiet "$ROOT"
g() { git -C "$ROOT" -c user.email=t@t -c user.name=t "$@"; }
step() { run; sed -n 's/^- Next step: //p' "$HANDOFF"; }
one_task() {
  local box=' '
  [ "$1" = verified ] && box=x
  { printf 'Baseline: 4b8e2d1c9a7f3e6b5d0c2a1f8e7d6c5b4a3f2e1d\nBranch: feat/one\n## Phase 1: Only\n\n'
    task T1 "$box" "$1"
    printf 'Review at phase end: E1\n'; } > "$CH/tasks.md"
}
check "case 8a (no spec.md): next step" "$(step)" "spec"
printf '# Spec: one\n## Examples\n### E1 One\n- Rule: r\n## Detail\n### Phase 1\n#### current/a.md | Add | A\nx\n' > "$CH/spec.md"
check "case 8b (no tasks.md): next step" "$(step)" "plan"
one_task pending
check "case 8c (runnable task): next step" "$(step)" "build"
check "case 8c: runnable lists T1" "$(grep -c '^- Runnable: T1 Title of T1$' "$HANDOFF")" "1"
check "case 8c: HEAD line absent before the first commit" "$(grep -c '^- HEAD: ' "$HANDOFF")" "0"
printf '# Record: one\n## Entries\n### R1 | decision | pending\n- Found: f\n- Acted: no, blocked T1\n' > "$CH/record.md"
one_task 'blocked (R1)'
check "case 8d (task blocked by an Acted: no decision): next step" "$(step)" "answer decisions, then build"
check "case 8d: decision listed with Acted" "$(grep -c '^- Pending decisions: R1 (Acted: no) f$' "$HANDOFF")" "1"
rm "$CH/record.md"
one_task implemented
check "case 8e (all implemented): next step" "$(step)" "verify"
one_task verified
check "case 8f (all verified, no review): next step" "$(step)" "review"
mkdir -p "$CH/review" "$CH/verification"
printf '# Review: one phase 1\nOutcome: open\n' > "$CH/review/phase-1.md"
printf '# Verification: phase 1\n\nVerified head: abc1234\n' > "$CH/verification/phase-1.md"
check "case 8g (review open): next step" "$(step)" "review"
check "case 8g: phase line shows state, verified head and review" \
  "$(grep -c '^- Current phase: 1 (Only), verified | Verified head: abc1234 | Review: open$' "$HANDOFF")" "1"
sed -i 's/^Outcome: open/Outcome: clean/' "$CH/review/phase-1.md"
check "case 8h (reviewed): next step" "$(step)" "land"
printf '# Record: one\n## Entries\n### R2 | decision | pending\n- Found: f\n- Acted: no, blocked landing of phase 1\n' > "$CH/record.md"
check "case 8i (decision blocks landing): next step" "$(step)" "answer decisions, then land"
rm "$CH/record.md"
sed -i 's/^### Phase 1$/### Phase 1 (landed 2026-12-16)/' "$CH/spec.md"
check "case 8j (every phase landed): next step" "$(step)" "land"
check "case 8j: current phase says every phase landed" "$(grep -c '^- Current phase: none, every phase landed$' "$HANDOFF")" "1"
g add -A && g commit -q -m one
run
check "case 8k (git, content unchanged): rerun does not add a HEAD line" "$(grep -c '^- HEAD: ' "$HANDOFF")" "0"
printf '# Record: one\n## Execution contract\n| Field | Value |\n| --- | --- |\n| Outcome | o |\n' > "$CH/record.md"
run
check "case 8k (git, content changed): HEAD line is the short HEAD" "$(sed -n 's/^- HEAD: //p' "$HANDOFF")" "$(g rev-parse --short HEAD)"
g add -A && g commit -q -m handoff
g commit -q --allow-empty -m later
run --check
check "case 8k: a new commit alone does not make handoff.md stale" "$RC" "0"

# ---- Case 9: a landed phase may still wait on its merge ---------------------

ROOT="$WORK/merge-wait"
CH="$ROOT/specs/changes/two"
HANDOFF="$CH/handoff.md"
mkdir -p "$CH"
printf '# Spec: two\n## Examples\n### E1 One\n- Rule: r\n### E2 Two\n- Rule: r\n## Detail\n### Phase 1 (landed 2026-12-16)\n#### current/a.md | Add | A\nx\n### Phase 2\n#### current/b.md | Add | B\ny\n' > "$CH/spec.md"
two_phases() {
  { printf 'Baseline: 4b8e2d1c9a7f3e6b5d0c2a1f8e7d6c5b4a3f2e1d\nBranch: feat/two\n## Phase 1: First\n\n'
    task T1 x verified E1
    printf 'Review at phase end: E1\n## Phase 2: Second\n\n'
    task T2 "$1" "$2" E2
    task T3 ' ' pending E2 T2
    printf 'Review at phase end: E2\n'; } > "$CH/tasks.md"
}
two_phases ' ' pending
check "case 9a (phase 1 landed, phase 2 not started): next step confirms the merge first" \
  "$(step)" "confirm phase 1 is merged (land 1), then build 2"
check "case 9a: current phase is phase 2" "$(grep -c '^- Current phase: 2 (Second), in progress' "$HANDOFF")" "1"
two_phases ' ' implemented
check "case 9b (phase 2 started): next step is build" "$(step)" "build"

# ---- Case 10: code changed after verification sends the phase back --------

ROOT="$WORK/fresh"
CH="$ROOT/specs/changes/one"
HANDOFF="$CH/handoff.md"
mkdir -p "$CH/review" "$CH/verification" "$ROOT/src"
git init --quiet "$ROOT"
echo a > "$ROOT/src/a.rs"
printf '# Spec: one\n## Examples\n### E1 One\n- Rule: r\n## Detail\n### Phase 1\n#### current/a.md | Add | A\nx\n' > "$CH/spec.md"
one_task verified
printf '# Review: one phase 1\nOutcome: clean\n' > "$CH/review/phase-1.md"
g add -A && g commit -q -m code
printf '# Verification: phase 1\n\nVerified head: %s\n' "$(g rev-parse HEAD)" > "$CH/verification/phase-1.md"
g add -A && g commit -q -m verified
check "case 10a (verified head covers the code): next step" "$(step)" "land"
echo note >> "$CH/review/phase-1.md"
g add -A && g commit -q -m specs-only
check "case 10b (only specs/ changed since): next step" "$(step)" "land"
echo b > "$ROOT/src/a.rs"
g add -A && g commit -q -m fix
check "case 10c (code changed since the verified head): next step" "$(step)" "verify 1"
sed -i 's/^Outcome: clean/Outcome: open/' "$CH/review/phase-1.md"
check "case 10d (stale and review open): next step" "$(step)" "verify 1"

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
