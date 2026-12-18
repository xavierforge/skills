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
# contract's shape; a verified task gets Evidence ($EVID when set), any other
# an empty one.
task() {
  local evidence=''
  [ "$3" = verified ] && evidence="${EVID:- 7c21e0a, verification/phase-1.md}"
  printf -- '- [%s] **%s** %s\n  - Behavior: b\n  - Depends: %s\n  - Covers: %s\n  - Files: %s\n  - Tests: either order, focused `make test`, imitate tests/a.rs\n  - Status: %s\n  - Evidence:%s\n\n' \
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
check "case 1: a Coverage row pointing into original/ is kept" \
  "$(grep -c '^| auth | original/SPEC.md: Authentication | imported, not verified | src/auth/ | not confirmed |$' "$ROOT/specs/README.md")" "1"
# Documents imported whole into original/ (old task lists, plans) are never
# parsed as changes, whatever they contain.
mkdir -p "$ROOT/specs/original/tasks"
printf '# Todo\n- [ ] **T1** leftover\n  - Status: pending\n' > "$ROOT/specs/original/tasks/todo.md"
printf '# Plan\n## Detail\n### Phase 1\n#### not a block\n' > "$ROOT/specs/original/SPEC.md"
run --check
check "case 1: original/ documents are not read as changes" "$RC" "0"
rm -rf "$ROOT/specs/original"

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
invalid "case 3a (checkbox [x], Status implemented)" "tasks.md:35: T4 checkbox is [x] but Status is 'implemented'"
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
invalid "case 5a (Covers names an id the spec lacks)" "tasks.md:29: T3 covers E9, which spec.md does not have"
sed -i 's/Covers: E2, V1, INV-1, INV-3/Covers: E2, INV-1, INV-3/' "$CH/tasks.md"
invalid "case 5b (spec variation covered by no task)" "spec.md:18: V1 is not in any task's Covers"
sed -i 's/Covers: E2, V1, INV-1, INV-3/Covers: E2, V1, INV-1/' "$CH/tasks.md"
invalid "case 5b (new invariant covered by no task)" "INV-3 is not in any task's Covers"
sed -i 's/Depends: T1, T3/Depends: T1, T5/' "$CH/tasks.md"
invalid "case 5c (Depends on a later task)" "tasks.md:37: T4 depends on T5, which is not an earlier task"
sed -i 's/Depends: T1, T3/Depends: T1, T42/' "$CH/tasks.md"
invalid "case 5c (Depends on a missing task)" "T4 depends on T42, which is not an earlier task"
sed -i 's/Review at phase end: E2$/Review at phase end: E2, E4/' "$CH/tasks.md"
invalid "case 5d (review line names an id the spec lacks)" "tasks.md:62: Phase 2 reviews E4, which spec.md does not have"
sed -i 's/^### Phase 2$/### Unassigned/' "$CH/spec.md"
invalid "case 5e (block left under Unassigned)" "block 'Parameter support per provider' is still under Unassigned"
printf '## Phase 3: Later\n\n' >> "$CH/tasks.md"
task T7 ' ' pending E1 >> "$CH/tasks.md"
printf 'Review at phase end: E1\n' >> "$CH/tasks.md"
invalid "case 5f (phase without a Detail phase)" "tasks.md:63: Phase 3 has no '### Phase 3' under Detail in spec.md"

# ---- Case 6: shared validator rules ------------------------------------------

sed -i '/\*\*T2\*\*/,/Evidence/ s/Evidence: .*/Evidence:/' "$CH/tasks.md"
invalid "case 6a (verified task with empty Evidence)" "tasks.md:21: T2 is verified but its Evidence is empty"
sed -i 's/^## Phase 2: Every provider$/## Phase 1: Every provider/' "$CH/tasks.md"
invalid "case 6b (duplicate tasks phase)" "tasks.md:24: duplicate Phase 1 (first at line 3)"
sed -i 's/^## Phase 1: Thinnest path$/## Phase 3: Thinnest path/' "$CH/tasks.md"
invalid "case 6c (tasks phases not ascending)" "tasks.md:24: Phase 2 comes after Phase 3; phase numbers must ascend"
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
invalid "case 6h (Covers names a baseline example)" "tasks.md:29: T3 covers E4, which is a baseline example (spec.md:"
baseline 'Temperature is rejected (baseline)'
sed -i 's/Review at phase end: E2$/Review at phase end: E2, E4/' "$CH/tasks.md"
invalid "case 6h (review line names a baseline example)" "tasks.md:62: Phase 2 reviews E4, which is a baseline example"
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
check "case 8a (no spec.md): next step" "$(step)" "specify"
printf '# Design: one\n## Decision\n- Choice: undecided\n## Lasting decisions\n' > "$CH/design.md"
check "case 8a (draft design, Choice undecided): next step" "$(step)" "design"
printf '# Design: one\n## Opening\n- Goal: g\n## Decision\n<the option chosen, by whom, on what date, and why>\n## Lasting decisions\n' > "$CH/design.md"
check "case 8a (earlier-shape design, placeholder Decision): next step" "$(step)" "design"
printf '# Design: one\n## Decision\nOption 1, chosen by the owner on 2026-12-01: simplest.\n## Lasting decisions\n' > "$CH/design.md"
check "case 8a (earlier-shape design, decided): next step" "$(step)" "specify"
rm "$CH/design.md"
printf '# Spec: one\n## Examples\n### E1 One\n- Rule: r\n## Detail\n### Phase 1\n#### current/a.md | Add | A\nx\n' > "$CH/spec.md"
check "case 8b (no tasks.md): next step" "$(step)" "sequence"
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
check "case 8f (all verified, no verification file): next step" "$(step)" "verify 1"
mkdir -p "$CH/review" "$CH/verification"
printf '# Review: one phase 1\nOutcome: open\n' > "$CH/review/phase-1.md"
printf '# Verification: phase 1\n\nVerified head: abc1234\n' > "$CH/verification/phase-1.md"
check "case 8g (Verified head not a commit): next step" "$(step)" "verify 1"
check "case 8g: phase line shows state, verified head and review" \
  "$(grep -c '^- Current phase: 1 (Only), verified | Verified head: abc1234 | Review: open$' "$HANDOFF")" "1"
printf '# Record: one\n## Entries\n### R1 | attempt | open\n- Attempt: brief 1, try 2, sai-hu\n' > "$CH/record.md"
one_task 'blocked (R1)'
check "case 8h (task out of tries): next step is the owner's, not build" "$(step)" \
  "owner decides a new approach or a stronger tier (R1), then build"
one_task verified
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

# ---- Case 10: the gate, and next steps that reuse it -----------------------

ROOT="$WORK/fresh"
CH="$ROOT/specs/changes/one"
HANDOFF="$CH/handoff.md"
VF="$CH/verification/phase-1.md"
mkdir -p "$CH/review" "$CH/verification/phase-1/run-1" "$ROOT/src" "$ROOT/specs/archive/2026-01-01-old"
git init --quiet "$ROOT"
echo a > "$ROOT/src/a.rs"
printf '# Verification\n## Launch\nrun it\n' > "$ROOT/specs/verification.md"
printf '# Spec: one\n## Examples\n### E1 One\n- Rule: r\n### V1 Two rows\n| In | Out |\n| --- | --- |\n| a | b |\n| c | d |\n## Detail\n### Phase 1\n#### current/a.md | Add | A\nx\n' > "$CH/spec.md"
one_task implemented
g add -A && g commit -q -m code
CODE="$(g rev-parse HEAD)"
EVID=" ${CODE:0:7}, verification/phase-1.md#E1" one_task verified
sed -i 's/Covers: E1$/Covers: E1, V1/' "$CH/tasks.md"
for f in e1 v1-1 v1-2 suite cx1; do echo ok > "$CH/verification/phase-1/run-1/$f.txt"; done
# hash <what>: the hash progress.py --hashes prints for "phase 1" or "verification.md".
hash() { python3 "$PROGRESS" --root "$ROOT" --hashes one | awk -v w="$1" '($1 " " $2) == w { print $3 } $1 == w { print $2 }'; }
# vfile <head> [run]: a phase file whose every row passed, evidence in run-<run>,
# with the spec hash of the working spec.md as it is now.
vfile() {
  local k="${2:-1}"
  { printf '# Verification: phase 1\n\nVerified head: %s\nSpec hash: %s\nChange kind: behavior change\n## Results\n' "$1" "$(hash 'phase 1')"
    printf '| Example | Precondition held | Result | Evidence |\n| --- | --- | --- | --- |\n'
    printf '| E1 | yes | passed | verification/phase-1/run-%s/e1.txt |\n' "$k"
    printf '| V1#1 | yes | passed | verification/phase-1/run-%s/v1-1.txt |\n' "$k"
    printf '| V1#2 | yes | passed | verification/phase-1/run-%s/v1-2.txt |\n' "$k"
    printf '| suite | n/a | passed | verification/phase-1/run-%s/suite.txt |\n' "$k"
    printf '| counterexample | yes | passed | `a` twice, verification/phase-1/run-%s/cx1.txt |\n' "$k"
    printf 'Verifier: invariant none traced\n'; } > "$VF"
}
vfile "$CODE"
printf '# Review: one phase 1\nReviewed head: %s\nOutcome: clean\n' "$CODE" > "$CH/review/phase-1.md"
g add -A && g commit -q -m verified
gate() { run --gate one --phase 1; }
gate
check "case 10a (every row passed, fresh head): gate exits 0" "$RC" "0"
check "case 10a: next step" "$(step)" "land"
sed -i 's/^- Rule: r$/- Rule: r, answered/' "$CH/spec.md"
check "case 10y (uncommitted answer in the approved spec): next step is verify, not land" "$(step)" "verify 1"
g checkout -q -- "$CH/spec.md"
echo note >> "$CH/review/phase-1.md"
g add -A && g commit -q -m specs-only
check "case 10b (only bookkeeping changed since): next step" "$(step)" "land"
printf '# Record: one\n## Entries\n### R2 | decision | pending\n- Found: f\n- Acted: no, blocked landing of phase 1\n' > "$CH/record.md"
check "case 10c (objection blocks landing): next step routes the answer to build" "$(step)" "answer decisions, then build"
g add -A && g commit -q -m objection
run --check
check "case 10c: objection committed with its regenerated outputs passes --check" "$RC" "0"
g reset -q HEAD~1
printf '### F1 | Optional | asked (R2)\n' >> "$CH/review/phase-1.md"
check "case 10d (inspect asked a decision): next step routes the answer to inspect" "$(step)" "answer decisions, then inspect 1"
sed -i 's/^### R2 | decision | pending$/### R2 | decision | decided/' "$CH/record.md"
sed -i 's/^Outcome: clean$/Outcome: fixed/; s/^### F1 | Optional | asked (R2)$/### F1 | Required | fixed/' "$CH/review/phase-1.md"
printf -- '- Action: answered by R2, no code change\n' >> "$CH/review/phase-1.md"
check "case 10x (Required finding answered with no code change): next step" "$(step)" "land"
g checkout -q -- "$CH/review/phase-1.md" && rm "$CH/record.md"

# gate_case <desc> <want>: the gate fails naming <want>, and the next step is verify 1.
gate_case() {
  gate
  check "$1: gate exits 1" "$RC" "1"
  check "$1: gate says '$2'" "$(has "$ERR" "$2")" "yes"
  check "$1: next step" "$(step)" "verify 1"
  vfile "$CODE"
}
sed -i '/^| E1 |/d' "$VF"
gate_case "case 10e (missing row)" "verification/phase-1.md: no Results row for E1"
sed -i '/^| V1#2 |/d' "$VF"
gate_case "case 10f (variation row missing)" "no Results row for V1#2"
sed -i 's/^| E1 | yes | passed |/| E1 | no | inconclusive |/' "$VF"
gate_case "case 10g (result not passed)" "E1 is inconclusive, not passed"
sed -i 's#run-1/e1.txt#run-1/missing.txt#' "$VF"
gate_case "case 10h (evidence file missing)" "E1: Evidence verification/phase-1/run-1/missing.txt does not exist"
sed -i "s/Evidence: ${CODE:0:7}/Evidence: 1234abc/" "$CH/tasks.md"
gate_case "case 10i (evidence commit missing)" "tasks.md T1: Evidence 1234abc does not exist"
gate_case "case 10i (Baseline unresolved)" "Baseline 4b8e2d1c9a7f3e6b5d0c2a1f8e7d6c5b4a3f2e1d does not resolve"
sed -i "s/^Baseline: .*/Baseline: $CODE/" "$CH/tasks.md"
gate_case "case 10i (stale sha, no Commits: field)" "Evidence 1234abc does not exist and its Commits: entries do not resolve"
sed -i 's/^Baseline: .*/Baseline: 4b8e2d1c9a7f3e6b5d0c2a1f8e7d6c5b4a3f2e1d/' "$CH/tasks.md"
sed -i "s/Evidence: 1234abc/Evidence: ${CODE:0:7}/" "$CH/tasks.md"
sed -i "s/Evidence: ${CODE:0:7}/Evidence: ${CODE:0:7}, deadbeef/" "$CH/tasks.md"
gate_case "case 10z (letters-only commit id in a task's Evidence)" "tasks.md T1: Evidence deadbeef does not exist"
sed -i 's/, deadbeef,/,/' "$CH/tasks.md"
sed -i 's#| `a` twice, #| `a` twice, deadbeef abcdefa, #' "$VF"
gate
check "case 10z (letters-only words in a Results row stay prose): gate exits 0" "$RC" "0"
vfile "$CODE"
sed -i 's#| verification/phase-1/run-1/e1.txt |#| |#' "$VF"
gate_case "case 10t (empty evidence)" "E1 names no evidence file in verification/phase-1/run-1/"
sed -i 's#| verification/phase-1/run-1/e1.txt |#| checked by hand, looked fine |#' "$VF"
gate_case "case 10t (prose evidence)" "E1 names no evidence file"
sed -i 's#| verification/phase-1/run-1/e1.txt |#| e1.txt |#' "$VF"
gate_case "case 10t (bare filename)" "E1 names no evidence file"
mkdir -p "$CH/verification/phase-1/run-2" && echo ok > "$CH/verification/phase-1/run-2/suite.txt"
sed -i 's#run-1/suite.txt#run-2/suite.txt#' "$VF"
gate_case "case 10t (evidence from an earlier run)" "E1 names no evidence file in verification/phase-1/run-2/"
rm -r "$CH/verification/phase-1/run-2"
sed -i 's/^| E1 | yes | passed |/| E1 | no | passed |/' "$VF"
gate_case "case 10u (passed with an unmet precondition)" "E1 is passed although its precondition was not met"
sed -i '/^| [ac] | [bd] |$/d' "$CH/spec.md"
gate_case "case 10u (variation table without data rows)" "spec.md: V1 has no variation table data rows"
g checkout -q -- "$CH/spec.md"
printf '# Record: one\n## Entries\n### R1 | decision | pending\n- Found: f\n- Acted: no, blocked T1\n' > "$CH/record.md"
sed -i 's/^- \[x\] \*\*T1\*\*/- [ ] **T1**/; s/Status: verified/Status: blocked (R1)/' "$CH/tasks.md"
gate
check "case 10v (verifier question blocked a task, rows passed): gate exits 1" "$RC" "1"
check "case 10v: gate names the blocked task" "$(has "$ERR" 'tasks.md T1: Status is blocked (R1), not implemented or verified')" "yes"
check "case 10v: next step" "$(step)" "answer decisions, then build"
g checkout -q -- "$CH/tasks.md" && rm "$CH/record.md"
sed -i '/^Verified head:/d' "$VF"
gate_case "case 10j (no Verified head)" "no Verified head"
BASE="$(g rev-parse HEAD)"
sed -i 's/^- Rule: r$/- Rule: r, changed/' "$CH/spec.md"
g commit -q -am spec
gate_case "case 10k (approved spec text changed)" "is stale"
g reset -q --hard "$BASE"
printf '#### current/b.md | Add | B\ny\n' > "$WORK/b" && sed -i '/^### Phase 1$/r '"$WORK/b" "$CH/spec.md"
sed -i 's/^### Phase 1$/### Phase 1 (landed 2026-12-16)/' "$CH/spec.md"
g commit -q -am spec
gate
check "case 10l (landed mark and an added block): gate exits 1" "$RC" "1"
g reset -q --hard "$BASE"
sed -i 's/^### Phase 1$/### Phase 1 (landed 2026-12-16)/' "$CH/spec.md"
g commit -q -am mark
gate
check "case 10l: the landed mark alone keeps the gate" "$RC" "0"
# Run folders are git-ignored and local: a landed phase in another checkout has none.
rm -r "$CH/verification/phase-1/run-1"
sed -i "s#Evidence: ${CODE:0:7}#Evidence: ${CODE:0:7}, verification/phase-1/run-1/e1.txt#" "$CH/tasks.md"
gate
check "case 10w (landed phase, run files absent as in a fresh clone): gate exits 0" "$RC" "0"
mkdir -p "$ROOT/specs/archive/2026-12-17-done" && cp -r "$CH/." "$ROOT/specs/archive/2026-12-17-done/"
run && run --check
check "case 10w (archived change without run files): --check exits 0" "$RC" "0"
rm -r "$ROOT/specs/archive/2026-12-17-done"
g reset -q --hard "$BASE"
rm -r "$CH/verification/phase-1/run-1"
gate_case "case 10w (phase not landed, run files absent)" "E1 names no evidence file in verification/phase-1/run-1/"
g checkout -q -- "$CH/verification/phase-1/run-1"
echo b > "$ROOT/src/a.rs"
g add -A && g commit -q -m fix
gate_case "case 10m (code changed since the verified head)" "is stale"
g reset -q --hard "$BASE"

# Owner replay: required while specs/archive/ holds no change.
mv "$ROOT/specs/archive/2026-01-01-old" "$WORK/old-archive"
VHASH="$(hash verification.md)"
gate
check "case 10n (first use, no replay): gate exits 1" "$RC" "1"
check "case 10n: gate names the replay" "$(has "$ERR" 'no User re-check line counts for run-1')" "yes"
check "case 10n: next step asks the owner first" "$(step)" "user re-check of phase 1, then verify 1"
sed -i 's/^- \[x\] \*\*T1\*\*/- [ ] **T1**/; s/Status: verified/Status: implemented/' "$CH/tasks.md"
check "case 10n (tasks still implemented, only the replay owed): next step asks the owner, not verify" "$(step)" "user re-check of phase 1, then verify 1"
g checkout -q -- "$CH/tasks.md"
recheck() { printf 'User re-check: 2026-12-16, run-%s at %s, spec %s, verification.md %s, %s\n' "$1" "${2:0:7}" "$(hash 'phase 1')" "$VHASH" "$3" >> "$VF"; }
recheck 1 "$CODE" 'no differences'
gate
check "case 10o (replay of this run): gate exits 0" "$RC" "0"
recheck 1 "$CODE" 'E1: header missing (agent run caught it: no)'
gate
check "case 10p (later replay found a difference): gate exits 1" "$RC" "1"
check "case 10p: the latest verdict counts" "$(has "$ERR" 'latest User re-check reports a difference: E1: header missing')" "yes"
vfile "$CODE"
recheck 1 "$CODE" 'no differences'
echo b > "$ROOT/src/a.rs"
g add -A && g commit -q -m fix
NEW="$(g rev-parse HEAD)"
cp -r "$CH/verification/phase-1/run-1" "$CH/verification/phase-1/run-2"
sed -i "s/^Verified head: .*/Verified head: $NEW/; s#/run-1/#/run-2/#" "$VF"
gate
check "case 10q (replay of an older run on other code): gate exits 1" "$RC" "1"
check "case 10q: the stale replay does not count" "$(has "$ERR" 'no User re-check line counts for run-2')" "yes"
g reset -q --hard "$BASE"
echo note >> "$CH/review/phase-1.md"
g commit -q -am bookkeeping
vfile "$(g rev-parse HEAD)" 2
recheck 1 "$CODE" 'no differences'
gate
check "case 10r (older run, same code and spec): the replay carries forward" "$RC" "0"
printf '## Drive\nsend it\n' >> "$ROOT/specs/verification.md"
g commit -q -am instructions
gate
check "case 10s (instructions changed since the replay): gate exits 1" "$RC" "1"
g reset -q --hard "$BASE"
mv "$WORK/old-archive" "$ROOT/specs/archive/2026-01-01-old"

# ---- Case 11: Tests is a required field with a focused command -------------

ROOT="$WORK/tests-field"
CH="$ROOT/specs/changes/one"
mkdir -p "$CH"
printf '# Spec: one\n## Examples\n### E1 One\n- Rule: r\n## Detail\n### Phase 1\n#### current/a.md | Add | A\nx\n' > "$CH/spec.md"
one_task pending
sed -i '/  - Tests: /d' "$CH/tasks.md"
run
check "case 11a (no Tests): exits 1" "$RC" "1"
check "case 11a: names the field" "$(has "$ERR" 'T1 is missing Tests')" "yes"
one_task pending
sed -i 's/  - Tests: .*/  - Tests: red first, imitate tests\/a.rs/' "$CH/tasks.md"
run
check "case 11b (Tests without a focused command): exits 1" "$RC" "1"
check "case 11b: names the missing command" "$(has "$ERR" 'T1 Tests names no focused `<command>`')" "yes"

# ---- Case 12: an undecided decision outranks pending and implemented --------

ROOT="$WORK/precedence"
CH="$ROOT/specs/changes/one"
HANDOFF="$CH/handoff.md"
mkdir -p "$CH"
printf '# Spec: one\n## Examples\n### E1 One\n- Rule: r\n## Detail\n### Phase 1\n#### current/a.md | Add | A\nx\n' > "$CH/spec.md"
printf '# Record: one\n## Entries\n### R1 | attempt | open\n- Date: d | Task: T1\n- Tried: E1\n- Result: the spec said X, the run showed Y\n### R2 | decision | pending\n- Found: f\n- Acted: no, blocked T1\n' > "$CH/record.md"
one_task pending
check "case 12a (pending task a decision names): next step answers first" "$(step)" "answer decisions, then build"
check "case 12a: the task is not runnable" "$(grep -c '^- Runnable: none$' "$HANDOFF")" "1"
one_task implemented
check "case 12b (implemented task a decision names): next step answers first, not verify" "$(step)" "answer decisions, then build"
sed -i 's/^### R2 | decision | pending$/### R2 | decision | decided/' "$CH/record.md"
one_task pending
check "case 12c (decision answered, failure kept): build redoes the task" "$(step)" "build"
# A mixed task (a question plus a code failure) answered "the spec is wrong":
# the kept failure still sends it to build, never back to implemented.
printf '# Record: one\n## Entries\n### R1 | attempt | open\n- Date: d | Task: T1\n- Attempt: brief 1, try 1, too-te\n- Result: rejected by verify, R2\n### R2 | attempt | open\n- Date: d | Task: T1\n- Tried: E1\n- Result: the spec said X, the run showed Y\n### R3 | decision | decided\n- Found: f\n- Acted: no, blocked T1\n- Answer: the spec is wrong\n- Written to: E1\n' > "$CH/record.md"
one_task implemented
run
check "case 12d (spec repaired, failure kept, task set implemented): exits 1" "$RC" "1"
check "case 12d: names the kept failure" "$(has "$ERR" 'T1 is implemented but keeps a code failure')" "yes"
one_task pending
check "case 12d (spec repaired, failure kept): next step is build, not verify" "$(step)" "build"
printf -- '- Result: accepted 1234abc\n' > "$WORK/r" && sed -i '/^- Tried: E1$/r '"$WORK/r" "$CH/record.md"
sed -i 's/^- Tried: E1$/- Attempt: brief 1, try 2, sai-hu/' "$CH/record.md"
one_task implemented
run
check "case 12d (a new try was accepted after the rejection): implemented is valid" "$RC" "0"
# Pending tasks and an unanswered decision on another task: decisions first.
sed -i 's/^### R3 | decision | decided$/### R3 | decision | pending/; s/blocked T1$/blocked T2/' "$CH/record.md"
{ printf 'Baseline: 4b8e2d1c9a7f3e6b5d0c2a1f8e7d6c5b4a3f2e1d\nBranch: feat/one\n## Phase 1: Only\n\n'
  task T1 ' ' pending; task T2 ' ' 'blocked (R3)'
  printf 'Review at phase end: E1\n'; } > "$CH/tasks.md"
check "case 12e (T1 pending, T2 blocked by a decision): decisions first" "$(step)" "answer decisions, then build"
check "case 12e: T1 stays runnable" "$(grep -c '^- Runnable: T1 Title of T1$' "$HANDOFF")" "1"

# Two decisions on one task, answered "the code is wrong" then "the spec is
# wrong", and the mirror order: the confirmed failure survives either way.
rec() { printf '# Record: one\n## Entries\n### R1 | attempt | open\n- Date: d | Task: T1\n- Attempt: brief 1, try 1, too-te\n- Result: %s\n### R3 | decision | %s\n- Found: f\n- Acted: no, blocked T1\n### R4 | decision | %s\n- Found: g\n- Acted: no, blocked T1\n' "$@" > "$CH/record.md"; }
for order in code-first spec-first; do
  if [ "$order" = code-first ]; then rec 'rejected by verify, R3' decided pending; one_task 'blocked (R4)'
  else rec 'accepted 1234abc' pending decided; one_task 'blocked (R3)'; fi
  check "case 12f ($order, one answered): the other decision first" "$(step)" "answer decisions, then build"
  rec 'rejected by verify, R3' decided decided
  one_task pending
  check "case 12f ($order, both answered): next step is build" "$(step)" "build"
  one_task implemented
  run
  check "case 12f ($order, both answered, task set implemented): names the kept failure" "$(has "$ERR" 'T1 is implemented but keeps a code failure')" "yes"
done
rec 'discarded, R3' decided decided
run
check "case 12g (decision build raised, attempt discarded, task set implemented): exits 1" "$RC" "1"

# ---- Case 13: task commits found by recorded id or patch-id, no trailer -------

ROOT="$WORK/commits"
CH="$ROOT/specs/changes/one"
VF="$CH/verification/phase-1.md"
mkdir -p "$CH/verification/phase-1/run-1" "$ROOT/src" "$ROOT/specs/archive/2026-01-01-old"
git init --quiet "$ROOT"
echo a > "$ROOT/src/a.rs"
g add -A && g commit -q -m 'feat(a): add a'
A="$(g rev-parse HEAD)"
echo b > "$ROOT/src/b.rs"
g add -A && g commit -q -m 'feat(b): add b'
T="$(g rev-parse HEAD)"
PID="$(g show "$T" | git patch-id --stable | cut -d' ' -f1)"
printf '# Spec: one\n## Examples\n### E1 One\n- Rule: r\n## Detail\n### Phase 1\n#### current/a.md | Add | A\nx\n' > "$CH/spec.md"
for f in e1 suite cx1; do echo ok > "$CH/verification/phase-1/run-1/$f.txt"; done
{ printf 'Baseline: %s\nBranch: feat/one\n## Phase 1: Only\n\n' "$A"
  EVID=" 1234abc, verification/phase-1.md#E1" task T1 x verified
  printf 'Review at phase end: E1\n'; } > "$CH/tasks.md"
commits() { sed -i "/^  - Commits:/d; s/^\(  - Evidence:.*\)$/\1\n  - Commits: $1/" "$CH/tasks.md"; }
commits "$T $PID"
vfile "$T"
sed -i '/^| V1#/d' "$VF"
gate
check "case 13a (stale Evidence sha, Commits: entry in history, no trailer anywhere): gate exits 0" "$RC" "0"
check "case 13a: no commit carries a Task trailer" "$(g log --format=%B | grep -c '^Task:' || true)" "0"
g commit -q --amend -m 'feat(b): add the b module'
check "case 13b (after an amend): the recorded sha left the branch" \
  "$(g merge-base --is-ancestor "$T" HEAD && echo in || echo gone)" "gone"
gate
check "case 13b: the task commit is found again by patch-id" "$RC" "0"
commits "$T 0000000000000000000000000000000000000000"
gate
check "case 13c (neither id nor patch-id resolves): gate fails closed" "$RC" "1"
check "case 13c: names the unresolved entries" "$(has "$ERR" 'Evidence 1234abc does not exist and its Commits: entries do not resolve')" "yes"
# A fixup folded into the task commit changes its patch-id; --rerecord moves the entry.
commits "$(g rev-parse HEAD) $(g show HEAD | git patch-id --stable | cut -d' ' -f1)"
echo c > "$ROOT/src/c.rs" && g add src && g commit -q -m 'feat(c): add c'
C="$(g rev-parse HEAD)"
commits "$(g rev-parse HEAD~1) $(g show HEAD~1 | git patch-id --stable | cut -d' ' -f1); $C $(g show "$C" | git patch-id --stable | cut -d' ' -f1)"
echo b2 >> "$ROOT/src/b.rs" && g add src && g commit -q --fixup HEAD~1
OLD="$(g rev-parse HEAD)"
GIT_SEQUENCE_EDITOR=: g rebase -q -i --autosquash "$A" >/dev/null 2>&1
vfile "$(g rev-parse HEAD)"
sed -i '/^| V1#/d' "$VF"
gate
check "case 13d (fixup folded, not re-recorded): gate fails closed" "$RC" "1"
run --rerecord one --from "$OLD"
check "case 13d: --rerecord exits 0" "$RC" "0"
check "case 13d: the folded commit is recorded with its new id" \
  "$(grep -c "^  - Commits: $(g rev-parse HEAD~1) $(g show HEAD~1 | git patch-id --stable | cut -d' ' -f1); $(g rev-parse HEAD) " "$CH/tasks.md")" "1"
gate
check "case 13d: gate holds after --rerecord" "$RC" "0"

# ---- Case 14: the pull request record decides whether a landed phase merged --

ROOT="$WORK/merge-wait"
CH="$ROOT/specs/changes/two"
HANDOFF="$CH/handoff.md"
two_phases ' ' pending
P="$(printf '%040d' 7)"
printf '# Record: two\n## Pull requests\n- Phase 1: #12 prepared at %s, code patch %s\n## Entries\n' "$P" "$P" > "$CH/record.md"
check "case 14a (pull request recorded, not merged): next step confirms the merge" "$(step)" "confirm phase 1 is merged (land 1), then build 2"
sed -i "s/^\(- Phase 1: .*\)$/\1, merged $P on 2026-12-17/" "$CH/record.md"
check "case 14b (record says merged): next step is build" "$(step)" "build"

# ---- Case 15: local mode, specs/ untracked ------------------------------------

ROOT="$WORK/local"
CH="$ROOT/specs/changes/one"
VF="$CH/verification/phase-1.md"
mkdir -p "$CH/verification/phase-1/run-1" "$ROOT/src" "$ROOT/specs/archive/2026-01-01-old"
git init --quiet "$ROOT"
printf '/specs/\n/CLAUDE.local.md\n' >> "$ROOT/.git/info/exclude"
printf '# Specs\nA router.\nMode: local\n## Coverage\n| Domain | File | State | Code | Confirmed |\n| --- | --- | --- | --- | --- |\n' > "$ROOT/specs/README.md"
echo a > "$ROOT/src/a.rs"
g add -A && g commit -q -m 'feat(a): add a'
A="$(g rev-parse HEAD)"
check "case 15a: specs/ is not tracked" "$(g ls-files specs | wc -l | tr -d ' ')" "0"
run --mode
check "case 15a: --mode prints local" "$OUT" "local"
printf '# Spec: one\n## Examples\n### E1 One\n- Rule: r\n## Detail\n### Phase 1\n#### current/a.md | Add | A\nx\n' > "$CH/spec.md"
for f in e1 suite cx1; do echo ok > "$CH/verification/phase-1/run-1/$f.txt"; done
{ printf 'Baseline: %s\nBranch: feat/one\n## Phase 1: Only\n\n' "$A"
  EVID=" ${A:0:7}, verification/phase-1.md#E1" task T1 x verified
  printf 'Review at phase end: E1\n'; } > "$CH/tasks.md"
vfile "$A"
sed -i '/^| V1#/d' "$VF"
gate
check "case 15b (local, fresh): gate exits 0 with no spec file in git" "$RC" "0"
sed -i 's/^- Rule: r$/- Rule: r, changed/' "$CH/spec.md"
gate
check "case 15c (local, approved spec edited): gate exits 1" "$RC" "1"
check "case 15c: names the spec hash" "$(has "$ERR" 'is stale (Spec hash')" "yes"
sed -i 's/^- Rule: r, changed$/- Rule: r/' "$CH/spec.md"
gate
check "case 15d (local, edit undone): gate holds again" "$RC" "0"
run
check "case 15e (local): progress block written" "$RC" "0"
check "case 15e: git still sees a clean tree" "$(g status --porcelain | wc -l | tr -d ' ')" "0"
ROOT="$WORK/empty"
run --mode
check "case 15f (no Mode line): --mode prints tracked" "$OUT" "tracked"

# ---- Case 16: drift report -----------------------------------------------------

ROOT="$WORK/drift"
mkdir -p "$ROOT/src/routing" "$ROOT/src/auth" "$ROOT/specs/changes/one" "$ROOT/specs/archive/2026-01-01-old"
git init --quiet "$ROOT"
echo r > "$ROOT/src/routing/a.rs" && echo t > "$ROOT/src/auth/a.rs"
g add src && g commit -q -m 'feat(routing): start'
C0="$(g rev-parse HEAD)"
echo r2 >> "$ROOT/src/routing/a.rs" && g add src && g commit -q -m 'feat(routing): flow task'
OWN="$(g rev-parse HEAD)"
OWNPID="$(g show "$OWN" | git patch-id --stable | cut -d' ' -f1)"
echo r3 >> "$ROOT/src/routing/b.rs" && g add src && g -c user.name=Alice commit -q -m 'fix(routing): outside change'
OUTSIDE="$(g rev-parse HEAD)"
echo s > "$ROOT/src/routing/s.rs" && g add src && g commit -q -m 'feat(routing): squashed pull request'
SQUASH="$(g rev-parse HEAD)"
SQPID="$(g show "$SQUASH" | git patch-id --stable | cut -d' ' -f1)"
printf '  - Commits: %s %s\n' "$OWN" "$OWNPID" > "$ROOT/specs/changes/one/tasks.md"
printf '## Pull requests\n- Phase 1: #3 prepared at %s, code patch %s\n' "$(printf '%040d' 1)" "$SQPID" > "$ROOT/specs/archive/2026-01-01-old/record.md"
{ printf '# Specs\nA router.\n## Coverage\n| Domain | File | State | Code | Confirmed |\n| --- | --- | --- | --- | --- |\n'
  printf '| routing | current/routing.md | landed | src/routing/ | %s |\n' "${C0:0:7}"
  printf '| auth | original/SPEC.md: Auth | imported, not verified | src/auth/ | not confirmed |\n'
  printf '| billing | none | none (read the code) |\n'; } > "$ROOT/specs/README.md"
run --drift
check "case 16a: --drift exits 0" "$RC" "0"
check "case 16a: the outside commit is listed with author and subject" "$(has "$OUT" "  ${OUTSIDE:0:7} ")$(has "$OUT" 'Alice: fix(routing): outside change')" "yesyes"
check "case 16a: one commit outside the flow for routing" "$(has "$OUT" "routing: 1 commits outside the flow since ${C0:0:7}")" "yes"
check "case 16a: the flow's own task commit is left out" "$(has "$OUT" "${OWN:0:7}")" "no"
check "case 16a: a squash commit matched by the recorded code patch is left out" "$(has "$OUT" "${SQUASH:0:7}")" "no"
check "case 16a: an area never confirmed is marked" "$(has "$OUT" 'auth: never confirmed; read src/auth/')" "yes"
check "case 16a: an old three-cell row stays valid" "$(has "$OUT" 'billing: no code paths recorded')" "yes"
run --drift auth
check "case 16b (one domain): only that row" "$(printf '%s\n' "$OUT" | grep -c '^routing:' || true)" "0"
run --drift nope
check "case 16c (unknown domain): exits 1" "$RC" "1"

# ---- Case 16d: a registered document in Code is watched for drift -----------

ROOT="$WORK/drift-doc"
mkdir -p "$ROOT/src/auth" "$ROOT/docs" "$ROOT/specs"
git init --quiet "$ROOT"
echo t > "$ROOT/src/auth/a.rs" && printf '# Auth\n' > "$ROOT/docs/AUTH.md"
g add src docs && g commit -q -m 'feat(auth): start'
C0="$(g rev-parse HEAD)"
printf '# Auth\nTokens last a day.\n' > "$ROOT/docs/AUTH.md"
g add docs && g -c user.name=Bob commit -q -m 'docs(auth): edit the project document'
EDIT="$(g rev-parse HEAD)"
{ printf '# Specs\nA service.\n## Coverage\n| Domain | File | State | Code | Confirmed |\n| --- | --- | --- | --- | --- |\n'
  printf '| auth | current/auth.md | imported, not verified | src/auth/, docs/AUTH.md | %s |\n' "${C0:0:7}"
  printf '| auth-root | current/auth-root.md | imported, not verified | src/auth/, /docs/AUTH.md | %s |\n' "${C0:0:7}"; } > "$ROOT/specs/README.md"
run --drift auth
check "case 16d: an edit to a registered document in Code is listed" "$(has "$OUT" "  ${EDIT:0:7} ")$(has "$OUT" 'auth: 1 commits outside the flow')" "yesyes"
run --drift auth-root
check "case 16d: a Code path written from the root with / is read the same" "$(has "$OUT" "  ${EDIT:0:7} ")$(has "$OUT" 'auth-root: 1 commits outside the flow')" "yesyes"

# ---- Case 17: document survey --------------------------------------------------

ROOT="$WORK/survey"
mkdir -p "$ROOT/docs" "$ROOT/src" "$ROOT/tests"
git init --quiet "$ROOT"
printf '# Spec\nSee [notes](notes.md).\n' > "$ROOT/docs/SPEC.md"
printf '# Notes\nBack to [spec](SPEC.md).\n' > "$ROOT/docs/notes.md"
printf 'Read [the spec](docs/SPEC.md). Also SPEC.md matters.\n' > "$ROOT/README.md"
printf 'const S: &str = include_str!("../docs/SPEC.md");\n' > "$ROOT/tests/spec.rs"
printf '// see docs/SPEC.md\n' > "$ROOT/src/main.rs"
printf '# Changelog\n' > "$ROOT/CHANGELOG.md"
g add -A
printf 'docs/SPEC.md\n' > "$ROOT/untracked.md"
survey() { set +e; OUT="$(python3 "$HERE/survey_docs.py" --root "$ROOT" "$@" 2>"$WORK/stderr")"; RC=$?; set -e; ERR="$(cat "$WORK/stderr")"; }
survey
check "case 17a (list): tracked documents only, changelog left out" "$(printf '%s\n' "$OUT" | cut -d' ' -f1 | tr '\n' ' ')" "README.md docs/SPEC.md docs/notes.md "
survey docs/SPEC.md docs/notes.md
check "case 17b: a link by path" "$(has "$OUT" 'README.md:1: link docs/SPEC.md |')" "yes"
check "case 17b: a bare name mention" "$(has "$OUT" 'README.md:1: name docs/SPEC.md |')" "yes"
check "case 17b: a compile-time include" "$(has "$OUT" 'tests/spec.rs:1: include docs/SPEC.md |')" "yes"
check "case 17b: a path in a code comment" "$(has "$OUT" 'src/main.rs:1: path docs/SPEC.md |')" "yes"
check "case 17b: a link between documents that move together" "$(has "$OUT" 'docs/notes.md:2: link docs/SPEC.md (moves together) |')" "yes"
check "case 17b: untracked files are never read" "$(has "$OUT" 'untracked.md')" "no"
survey untracked.md
check "case 17c (untracked candidate): exits 1" "$RC" "1"

# ---- Case 18: a link label and prose "source" are not separate mentions --------

ROOT="$WORK/labels"
mkdir -p "$ROOT/tasks"
git init --quiet "$ROOT"
printf '# Spec\n' > "$ROOT/SPEC.md"
printf 'Source spec: [SPEC.md](../SPEC.md)\n' > "$ROOT/tasks/plan.md"
printf 'source ../SPEC.md\n' > "$ROOT/tasks/env.sh"
printf 'The source of truth is SPEC.md.\n' > "$ROOT/notes.md"
g add -A
survey SPEC.md
check "case 18a: a link whose label names the document is one line" "$(printf '%s\n' "$OUT" | grep -c '^tasks/plan.md:' || true)" "1"
check "case 18a: that line is the link" "$(has "$OUT" 'tasks/plan.md:1: link SPEC.md |')" "yes"
check "case 18b: a shell source at the start of a line is an include" "$(has "$OUT" 'tasks/env.sh:1: include SPEC.md |')" "yes"
check "case 18c: prose source is a bare name" "$(has "$OUT" 'notes.md:1: name SPEC.md |')" "yes"

# ---- Case 19: every document kind is listed, unreadable ones with a reason -----

ROOT="$WORK/kinds"
mkdir -p "$ROOT/api" "$ROOT/docs" "$ROOT/config"
git init --quiet "$ROOT"
printf 'openapi: 3.0.3\npaths: {}\n' > "$ROOT/api/openapi.yaml"
printf 'swagger: "2.0"\n' > "$ROOT/api/legacy.yml"
printf '{"asyncapi": "2.6.0"}\n' > "$ROOT/api/events.json"
printf 'name: app\nversion: 1\n' > "$ROOT/config/app.yaml"
printf '{"name": "app"}\n' > "$ROOT/package.json"
printf '# Guide\n' > "$ROOT/docs/guide.mdx"
printf '* Heading\n' > "$ROOT/docs/notes.org"
printf 'Feature: login\n' > "$ROOT/docs/login.feature"
printf '%%PDF-1.4\0\1\2\377' > "$ROOT/docs/report.pdf"
printf 'PK\0\3\377' > "$ROOT/docs/offer.docx"
printf '\320\317\021\340\241\261' > "$ROOT/docs/old.doc"
printf 'PK\0\3\377' > "$ROOT/docs/memo.odt"
printf '# Latin \377 text\n' > "$ROOT/docs/latin.md"
head -c 2100000 /dev/zero | tr '\0' a > "$ROOT/docs/huge.md"
g add -A
survey
check "case 19a: an OpenAPI file is listed by content" "$(has "$OUT" 'api/openapi.yaml | 2 lines | API description (openapi)')" "yes"
check "case 19a: a Swagger YAML file is listed by content" "$(has "$OUT" 'api/legacy.yml | 1 lines | API description (swagger)')" "yes"
check "case 19a: an AsyncAPI JSON file is listed by content" "$(has "$OUT" 'api/events.json | 1 lines | API description (asyncapi)')" "yes"
check "case 19b: other YAML is not listed" "$(has "$OUT" 'config/app.yaml')" "no"
check "case 19b: other JSON is not listed" "$(has "$OUT" 'package.json')" "no"
check "case 19c: .mdx is listed" "$(has "$OUT" 'docs/guide.mdx | ')" "yes"
check "case 19c: .org is listed" "$(has "$OUT" 'docs/notes.org | ')" "yes"
check "case 19c: .feature is listed" "$(has "$OUT" 'docs/login.feature | ')" "yes"
check "case 19d: a PDF is named with its reason" "$(has "$OUT" 'docs/report.pdf | not read: binary')" "yes"
check "case 19d: a Word file is named" "$(has "$OUT" 'docs/offer.docx | not read: binary')" "yes"
check "case 19d: an old Word file is named" "$(has "$OUT" 'docs/old.doc | not read: binary')" "yes"
check "case 19d: an OpenDocument file is named" "$(has "$OUT" 'docs/memo.odt | not read: binary')" "yes"
check "case 19e: a non-UTF-8 document is named with its reason" "$(has "$OUT" 'docs/latin.md | not read: not UTF-8')" "yes"
check "case 19e: an oversized document is named with its reason" "$(has "$OUT" 'docs/huge.md | not read: over 2000000 bytes')" "yes"
survey docs/guide.mdx
check "case 19f (reference): an oversized tracked file is named on stderr" "$(has "$ERR" 'docs/huge.md')" "yes"
check "case 19f (reference): a binary file is not mentioned" "$(has "$ERR" 'report.pdf')" "no"

# ---- Case 20: which documents can move, from location dependencies -----------

ROOT="$WORK/stable"
mkdir -p "$ROOT/docs/adr" "$ROOT/docs/plan" "$ROOT/docs/site" "$ROOT/src" "$ROOT/scripts" "$ROOT/lint" "$ROOT/tests" "$ROOT/a" "$ROOT/b"
git init --quiet "$ROOT"
printf '# ADR 1\nSee [code](../../src/a.rs) and [two](0002.md).\n' > "$ROOT/docs/adr/0001.md"
printf '# ADR 2\nBack to [one](0001.md).\n' > "$ROOT/docs/adr/0002.md"
printf '# Old\nSee [site](https://example.com), [top](#top), and [root](/src/a.rs).\n[ref]: commented.md\n' > "$ROOT/docs/plan/old.md"
printf '# Gen\n' > "$ROOT/docs/plan/gen.md"
printf '# Commented\n' > "$ROOT/docs/plan/commented.md"
printf '# Page\n' > "$ROOT/docs/site/page.md"
printf '# Other\n' > "$ROOT/docs/site/other.md"
printf '# Inc\nSee [the code](../src/).\n' > "$ROOT/docs/inc.md"
printf '# A\n' > "$ROOT/a/tasks.md"
printf '# B\n' > "$ROOT/b/tasks.md"
printf 'fn a() {}\n' > "$ROOT/src/a.rs"
printf '// see docs/plan/commented.md\n' > "$ROOT/src/b.rs"
printf '# lint docs/plan/** only in a comment\n' > "$ROOT/src/c.sh"
printf 'manifest="${root}/docs/plan/gen.md"\n' > "$ROOT/scripts/sync.sh"
printf 'paths:\n  - "docs/site/**"\n' > "$ROOT/lint/ci.yml"
printf 'for f in docs/site/*.rs; do :; done\ncd "$X/docs/site/${name}"\n' > "$ROOT/scripts/other.sh"
printf 'const S: &str = include_str!("../docs/inc.md");\n' > "$ROOT/tests/t.rs"
printf 'Each change keeps a tasks.md file.\n' > "$ROOT/README.md"
g add -A
survey docs/adr/0001.md docs/adr/0002.md docs/plan/old.md docs/plan/gen.md docs/plan/commented.md docs/site/page.md docs/site/other.md docs/inc.md a/tasks.md b/tasks.md
check "case 20a: exits 0" "$RC" "0"
check "case 20a: a relative link to a file that stays keeps the document" "$(has "$OUT" 'stays docs/adr/0001.md | 1 link to files outside the documents (2: ../../src/a.rs); 1 link to documents that stay')" "yes"
check "case 20b: a link to a document that stays keeps the linking one too" "$(has "$OUT" 'stays docs/adr/0002.md | 1 link to documents that stay (2: 0001.md)')" "yes"
check "case 20c: a script holding the path keeps the document" "$(has "$OUT" 'stays docs/plan/gen.md | used by scripts/sync.sh:1')" "yes"
check "case 20d: a path only in a code comment does not" "$(has "$OUT" 'stays docs/plan/commented.md')" "no"
check "case 20e: a folder glob in config is reported once" "$(printf '%s\n' "$OUT" | grep -c '^lint/ci.yml:2: folder docs/site/ (2 documents) |' || true)" "1"
check "case 20e: documents sharing that reason are one line" "$(has "$OUT" 'stays docs/site/ (2 documents, all under it) | folder docs/site/ named in 1 file')" "yes"
check "case 20f: a folder named only in a comment is not reported" "$(has "$OUT" 'src/c.sh')" "no"
check "case 20f: a glob over code files or a variable under the folder is not" "$(has "$OUT" 'scripts/other.sh')" "no"
check "case 20g: an include and a folder link are both named" "$(has "$OUT" 'stays docs/inc.md | include tests/t.rs:1; 1 link to files outside the documents (2: ../src/)')" "yes"
check "case 20h: external, anchor and root links do not keep a document" "$(has "$OUT" 'stays docs/plan/old.md')" "no"
check "case 20h: the documents free to move, by folder" "$(has "$OUT" 'moves docs/plan/: commented.md, old.md')" "yes"
check "case 20h: a reference-style link definition is a link" "$(has "$OUT" 'docs/plan/old.md:3: link docs/plan/commented.md (moves together) |')" "yes"
check "case 20i: a bare name matching several documents is one line" "$(printf '%s\n' "$OUT" | grep -c '^README.md:1: name ' || true)" "1"
check "case 20i: that line counts the documents" "$(has "$OUT" 'README.md:1: name tasks.md (2 documents) |')" "yes"
check "case 20j: the summary counts the stable set" "$(has "$OUT" 'summary: 10 documents, 4 may move, 6 stay; 2 links from them to files outside the documents')" "yes"

# ---- Case 21: units move whole, and a resolved token is not a bare name -------

ROOT="$WORK/units"
mkdir -p "$ROOT/u1" "$ROOT/u2" "$ROOT/u3" "$ROOT/src" "$ROOT/x" "$ROOT/y" "$ROOT/notes"
git init --quiet "$ROOT"
printf '# A\n' > "$ROOT/u1/a.md"
printf '# B\nSee [code](../src/a.rs).\n' > "$ROOT/u1/b.md"
printf '# C\n' > "$ROOT/u2/c.md"
printf '# D\n' > "$ROOT/u2/d.md"
printf 'kind: change\n' > "$ROOT/u2/meta.yaml"
printf '# E\nThe change [metadata](../u2/meta.yaml).\n' > "$ROOT/notes/e.md"
printf '# F\n' > "$ROOT/u3/f.md"
printf '# G, still open\n' > "$ROOT/u3/g.md"
printf 'fn a() {}\n' > "$ROOT/src/a.rs"
printf '# Design\nRead [proposal.md](proposal.md) first; proposal.md says why.\n' > "$ROOT/x/design.md"
printf '# X\n' > "$ROOT/x/proposal.md"
printf '# Y\n' > "$ROOT/y/proposal.md"
g add -A
survey --unit u1 --unit u2 --unit u3 u1/a.md u1/b.md u2/c.md u2/d.md notes/e.md u3/f.md x/proposal.md y/proposal.md
check "case 21a: exits 0" "$RC" "0"
check "case 21a: a document that stays keeps its whole unit" "$(has "$OUT" 'stays u1/a.md | unit u1/ stays with u1/b.md')" "yes"
check "case 21b: a unit that moves is one line" "$(has "$OUT" 'moves u2/ (2 documents, all under it)')" "yes"
check "case 21b: a link to a file inside a moving unit does not break" "$(has "$OUT" 'moves notes/e.md')" "yes"
check "case 21c: a unit holding a document not given stays whole" "$(has "$OUT" 'stays u3/f.md | unit u3/ holds u3/g.md, which does not move')" "yes"
check "case 21d: a link label and target that resolve are not names of other documents" "$(has "$OUT" 'x/design.md:2: name y/proposal.md')" "no"
check "case 21d: the link itself is reported" "$(has "$OUT" 'x/design.md:2: link x/proposal.md |')" "yes"
survey --unit nope u1/a.md
check "case 21e (a unit folder git does not track): exits 1" "$RC" "1"

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
