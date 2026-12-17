#!/usr/bin/env bash
# Test for generate.py in both layouts.
#
# OpenSpec layout: a small change renders as before (tabs, requirement and
# scenario sections, tasks progress, no specs/ markup).
# specs/ layout: a tree built from the adopt skill's contract examples renders
# progress, pending decisions, the spec reading layer, verification and review
# results, the living spec and the archive list with archived tours; malformed files fall back to
# plain Markdown with a note instead of failing the page.
# Pure local filesystem, no network. Usage: test_generate.sh [--keep DIR]
#   --keep DIR  build the fixtures and pages in DIR and leave them there.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GEN="$HERE/generate.py"
CONTRACTS="$HERE/../../adopt/references/contracts"

if [ "${1:-}" = "--keep" ]; then
  WORK="$2"; rm -rf "$WORK"; mkdir -p "$WORK"
else
  WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT
fi

pass=0
fail=0
check() {
  local desc="$1" got="$2" want="$3"
  if [ "$got" = "$want" ]; then
    printf 'PASS: %s\n' "$desc"; pass=$((pass + 1))
  else
    printf 'FAIL: %s (got=%s want=%s)\n' "$desc" "$got" "$want"; fail=$((fail + 1))
  fi
}
has() { case "$1" in *"$2"*) echo yes ;; *) echo no ;; esac; }
# before <text> <a> <b>: "yes" when a occurs before b.
before() { python3 -c 'import sys; t,a,b=sys.argv[1:]; i,j=t.find(a),t.find(b); print("yes" if 0<=i<j else "no")' "$1" "$2" "$3"; }
# Nth fenced example (``` or more backticks, tagged markdown) of a contract
# file; only a fence of the opening length closes it, so a nested ```mermaid
# block inside a ````markdown example stays part of the example.
fence() {
  awk -v want="$2" '!open && /^`{3,}markdown$/ { n++; open = 1; len = index($0, "m") - 1
      inside = (n == want); next }
    open && /^`{3,}$/ && length($0) == len { open = 0; inside = 0; next } inside' "$1"
}
run() {
  set +e
  OUT="$(python3 "$GEN" "$@" 2>"$WORK/stderr")"; RC=$?
  set -e
  ERR="$(cat "$WORK/stderr")"
}

# ---- OpenSpec layout -------------------------------------------------------

OS="$WORK/openspec/changes/add-thing"
mkdir -p "$OS/specs/thing"
printf '# Proposal\n## Why\nBecause.\n\n| a | b |\n| --- | --- |\n| 1 | 2 |\n' > "$OS/proposal.md"
printf '## ADDED Requirements\n### Requirement: Thing works\nIt works.\n#### Scenario: Happy\n- **WHEN** used\n- **THEN** it works\n' > "$OS/specs/thing/spec.md"
printf '## 1. Build\n- [x] 1.1 First\n- [ ] 1.2 Second\n' > "$OS/tasks.md"
run "$OS"
PAGE="$(cat "$OS/review.html")"
check "openspec: exits 0" "$RC" "0"
check "openspec: requirement section id" "$(has "$PAGE" 'id="spec-thing--requirement-thing-works"')" "yes"
check "openspec: scenario chip" "$(has "$PAGE" 'chip-scenario">Scenario')" "yes"
check "openspec: tasks progress" "$(has "$PAGE" '1 / 2 tasks done (50%)')" "yes"
check "openspec: subtitle unchanged" "$(has "$PAGE" 'OpenSpec change review')" "yes"
check "openspec: tables stay as before (no table markup)" "$(has "$PAGE" '<table')" "no"
check "openspec: no specs/ styles" "$(has "$PAGE" '.md-table')" "no"
check "openspec: report names docs" "$(has "$OUT" 'sections, 3 docs)')" "yes"

# ---- specs/ layout fixture from the contract examples ----------------------

ROOT="$WORK/router"
S="$ROOT/specs"
CH="$S/changes/drop-unsupported-params"
mkdir -p "$CH/verification" "$CH/review" "$S/current" "$S/archive/2026-11-02-request-tracing" \
  "$S/archive/2026-12-01-alias-table"

fence "$CONTRACTS/specs-readme.md" 2 | { printf '# Specs\nAn LLM router.\n'; cat; } > "$S/README.md"
fence "$CONTRACTS/spec.md" 3 > "$WORK/diagrams.md"
{ printf '# Spec: drop-unsupported-params\n'; fence "$CONTRACTS/spec.md" 2 | awk -v f="$WORK/diagrams.md" '
    /^## Invariants$/ { while ((getline l < f) > 0) print l }
    /^## Detail$/ {
    print "## Open questions"
    print "- [ ] Q1 Should `n` be emulated for Anthropic? Options: emulate, drop. Recommendation: drop" }
    1'; } > "$CH/spec.md"
{ printf '# Tasks: drop-unsupported-params\n'; fence "$CONTRACTS/tasks.md" 2; } > "$CH/tasks.md"
{ printf '# Record: drop-unsupported-params\n## Execution contract\n| Field | Value |\n| --- | --- |\n'
  fence "$CONTRACTS/record.md" 3 | sed '/^### R12/i ## Entries\n### R11 | decision | pending\n- Date: 2026-12-15 | Task: T1\n- Class: product behavior\n- Found: the header name was not in the spec\n- Options: (a) x-router-dropped-params; (b) x-dropped\n- Recommendation: (a)\n- Acted: yes, used x-router-dropped-params\n- Why: local choice\n- Evidence: 7c21e0a\n- Answer:\n- Written to:\n### R10 | decision | decided\n- Date: 2026-12-14 | Task: T1\n- Found: settled already\n- Acted: yes, done'
} > "$CH/record.md"
{ printf '# Verification: phase 1\n\n'; fence "$CONTRACTS/verification-phase.md" 2
  printf 'User re-check: 2026-12-16, run-2 at 7c21e0a, spec 5d1e9c03a7b2f4e6, verification.md 3b9d2f1a8c0e4d6b, no differences\n'; } > "$CH/verification/phase-1.md"
fence "$CONTRACTS/review-phase.md" 2 > "$CH/review/phase-2.md"
fence "$CONTRACTS/handoff.md" 2 > "$CH/handoff.md"
{ printf '# Design: drop-unsupported-params\n'; fence "$CONTRACTS/design.md" 2; } > "$CH/design.md"
mkdir -p "$CH/tour"
fence "$CONTRACTS/tour-phase.md" 2 > "$CH/tour/phase-1.md"
mkdir -p "$S/archive/2026-12-01-alias-table/tour"
cp "$CH/tour/phase-1.md" "$S/archive/2026-12-01-alias-table/tour/phase-1.md"
fence "$CONTRACTS/spec.md" 4 > "$S/current/routing.md"
{ printf '# Invariants\n'; fence "$CONTRACTS/spec.md" 5; } > "$S/current/invariants.md"
{ printf '# Glossary\n\n'; fence "$CONTRACTS/glossary.md" 2; } > "$S/glossary.md"
mkdir -p "$S/original/tasks"
printf '# Service spec\nIntro before any heading.\n## Authentication\nTokens expire after one hour.\n' > "$S/original/SPEC.md"
printf '# Todo\n- [ ] leftover item\n' > "$S/original/tasks/todo.md"
{ printf '# Deferred\n\n### D3 | done\n- Date: 2026-12-01 | Source: alias-table, review round 1\n- Finding: closed finding\n- Resolved: 1a2b3c4\n\n'
  fence "$CONTRACTS/deferred.md" 2; } > "$S/deferred.md"

run "$ROOT"
PAGE="$(cat "$S/review.html")"
check "specs: exits 0 from the project root" "$RC" "0"
check "specs: written to specs/review.html" "$(has "$OUT" "wrote $S/review.html")" "yes"
check "specs: subtitle" "$(has "$PAGE" 'specs/ overview')" "yes"
check "specs: no OpenSpec legend" "$(has "$PAGE" 'chip-requirement">Req')" "no"

# (a) progress
check "progress: change header counts" "$(has "$PAGE" 'Tasks: <b>2</b>')" "yes"
check "progress: verified count" "$(has "$PAGE" 'Verified: <b>1</b>')" "yes"
check "progress: blocked count" "$(has "$PAGE" 'Blocked: <b>1</b>')" "yes"
check "progress: pending decisions" "$(has "$PAGE" 'Pending decisions: <b>2</b>')" "yes"
check "progress: spec phases landed" "$(has "$PAGE" 'Spec phases landed: <b>1/2</b>')" "yes"
check "progress: phase table row" "$(has "$PAGE" '<td>1: Thinnest path</td><td>1</td><td>0</td><td>1</td><td>0</td><td>E1</td>')" "yes"
check "progress: landed phase marked" "$(has "$PAGE" 'Phase 1: Thinnest path (landed 2026-12-16)')" "yes"
check "progress: task title and state" "$(has "$PAGE" '<strong>T3</strong> Anthropic adapter parameter translation <span class="st st-blocked">blocked (R12)</span>')" "yes"
check "progress: Behavior line shown" "$(has "$PAGE" 'task-behavior">Anthropic models accept OpenAI-format requests')" "yes"
check "progress: verified task ticked" "$(has "$PAGE" '<li class="task done"><span class="chk chk-done"')" "yes"

# (b) decisions
check "decisions: tab counts pending only" "$(has "$PAGE" 'Decisions (2)')" "yes"
check "decisions: Acted no comes first" "$(before "$PAGE" 'R12 (drop-unsupported-params)' 'R11 (drop-unsupported-params)')" "yes"
check "decisions: decided entry hidden" "$(has "$PAGE" 'R10 (drop-unsupported-params)')" "no"
check "decisions: Recommendation shown" "$(has "$PAGE" '<dt>Recommendation</dt><dd>(b), a caller asking for two answers silently gets one</dd>')" "yes"

# (c) spec reading layer
check "spec: example section id" "$(has "$PAGE" 'id="change-drop-unsupported-params--e1-dropped-parameter-is-reported"')" "yes"
check "spec: variation table" "$(has "$PAGE" '<th>Parameter</th><th>OpenAI</th>')" "yes"
check "spec: open question" "$(has "$PAGE" 'Q1 Should')" "yes"
check "spec: Detail collapsed" "$(has "$PAGE" 'Complete layer (blocks that land in current/)')" "yes"

# (d) verification and review
check "verification: results row" "$(has "$PAGE" '<td>V1#2</td><td>no</td><td>inconclusive</td>')" "yes"
check "verification: user re-check line" "$(has "$PAGE" 'User re-check: 2026-12-16, run-2 at 7c21e0a, spec 5d1e9c03a7b2f4e6, verification.md 3b9d2f1a8c0e4d6b, no differences')" "yes"
check "verification: steps collapsed" "$(has "$PAGE" 'Steps for the user')" "yes"
check "review: outcome chip" "$(has "$PAGE" 'Outcome: <span class="st st-open">open</span>')" "yes"
check "review: findings counted" "$(has "$PAGE" 'Findings (5)')" "yes"

# (e) living spec, (f) archive
check "living: coverage table" "$(has "$PAGE" '<td>none (read the code)</td>')" "yes"
check "living: invariants before routing" "$(before "$PAGE" 'current/invariants.md' 'current/routing.md')" "yes"
check "living: original/ documents listed" "$(has "$PAGE" 'original/tasks/todo.md')" "yes"
check "living: original/ document rendered" "$(has "$PAGE" 'Tokens expire after one hour.')" "yes"
check "living: original/ after current/" "$(before "$PAGE" 'current/routing.md' 'original/SPEC.md')" "yes"
check "living: original/ row in coverage" "$(has "$PAGE" '<td>original/SPEC.md: Authentication</td>')" "yes"
check "living: glossary" "$(has "$PAGE" '<strong>Dropped parameter</strong>:')" "yes"
check "living: open deferred before closed" "$(before "$PAGE" 'D4 | open' 'D3 | done')" "yes"
check "living: deferred counts" "$(has "$PAGE" '1 open, 1 closed')" "yes"
check "archive: newest first with dates" "$(before "$PAGE" '2026-12-01</code><span>alias-table' '2026-11-02</code><span>request-tracing')" "yes"
check "archive: change with a tour gets a section" "$(has "$PAGE" 'id="archive--2026-12-01-alias-table"')" "yes"
check "archive: its tour collapsed under the name" "$(before "$PAGE" 'id="archive--2026-12-01-alias-table"' '<summary>Tour phase 1</summary>')" "yes"
check "archive: change without a tour gets no section" "$(has "$PAGE" 'id="archive--2026-11-02-request-tracing"')" "no"

# (g) flow map: pipeline strip, task graph of the current phase
DOC='change-drop-unsupported-params'
check "flow map: first section of the change" "$(before "$PAGE" "id=\"$DOC--flow-map\"" "id=\"$DOC--tour-phase-1\"")" "yes"
check "flow map: next step from the handoff logic" "$(has "$PAGE" 'Next step: <b>answer decisions, then build</b>')" "yes"
check "flow map: current phase framed" "$(has "$PAGE" '<span class="fm-phase fm-cur"><span class="fm-ph">Phase 2: Every provider</span>')" "yes"
check "flow map: next stage highlighted" "$(has "$PAGE" '<span class="fm-box fm-todo fm-next"><span class="fm-name">build</span><span class="fm-sub">0/1 built</span>')" "yes"
check "flow map: landed phase done" "$(has "$PAGE" '<span class="fm-name">land</span><span class="fm-sub">2026-12-16</span>')" "yes"
check "flow map: blocked task box" "$(has "$PAGE" '<g class="dg-n dg-blocked">')" "yes"
check "flow map: blocked task names its R id" "$(has "$PAGE" '>T3 blocked (R12)</tspan>')" "yes"
check "flow map: pending decision node" "$(has "$PAGE" '<g class="dg-n dg-decision"><polygon')" "yes"
check "flow map: decision points at what it blocks" "$(has "$PAGE" '>blocks</tspan>')" "yes"
check "flow map: earlier-phase dependency faded" "$(has "$PAGE" '<g class="dg-n dg-muted dg-verified">')" "yes"
check "flow map: other phases collapsed" "$(has "$PAGE" '<summary>Phase 1: Thinnest path (landed 2026-12-16)</summary>')" "yes"

# (h) spec diagrams, drawn before the examples, ids linked to examples
check "diagrams: drawn as SVG" "$(has "$PAGE" "id=\"$DOC--g1-where-a-dropped-parameter-goes\"")" "yes"
check "diagrams: before the examples" "$(before "$PAGE" "id=\"$DOC--diagrams\"" "id=\"$DOC--e1-dropped-parameter-is-reported\"")" "yes"
check "diagrams: E id links to the example" "$(has "$PAGE" "<a href=\"#$DOC--e1-dropped-parameter-is-reported\"><title>E1</title>")" "yes"
check "diagrams: caption kept" "$(has "$PAGE" 'V1 says which parameters each provider drops.')" "yes"
check "diagrams: no source fallback" "$(has "$PAGE" 'Diagram not drawn')" "no"
check "diagrams: no stray mermaid code" "$(has "$PAGE" 'flowchart LR')" "no"

# (i) phase tour
check "tour: after the flow map, before the spec" "$(before "$PAGE" "id=\"$DOC--tour-phase-1\"" "id=\"$DOC--diagrams\"")" "yes"
check "tour: head shown" "$(has "$PAGE" 'Head: <code>7c21e0a4d9b2f1e3c5a7b9d0e2f4a6b8c0d2e4f6</code>')" "yes"
check "tour: sequence diagram drawn" "$(has "$PAGE" 'aria-label="sequence diagram"')" "yes"
check "tour: changed messages highlighted" "$(has "$PAGE" 'class="dg-hotband"')" "yes"
check "tour: decision flowchart highlighted" "$(has "$PAGE" '<g class="dg-n dg-hot">')" "yes"
check "tour: pointers shown as paths" "$(has "$PAGE" '<li><code>src/adapters/anthropic.rs:47</code> checks support')" "yes"
check "tour: answers collapsed" "$(has "$PAGE" '<details class="more tour-answer"><summary>answer</summary><p>No: dropping')" "yes"
check "tour: three questions" "$(printf '%s' "${PAGE%%id=\"archive\"*}" | grep -o '<summary>answer</summary>' | wc -l | tr -d ' ')" "3"
check "tour: complete file has no notes" "$(has "$PAGE" 'missing section')" "no"

# The progress validator accepts a spec.md with a Diagrams section.
cp -r "$ROOT" "$WORK/progress-check"
set +e
PERR="$(python3 "$HERE/../../adopt/scripts/progress.py" --root "$WORK/progress-check" 2>&1 >/dev/null)"; PRC=$?
set -e
check "diagrams: progress validator accepts the section" "$PRC:$PERR" "0:"

# Same page from specs/ itself and from the change folder.
cp "$S/review.html" "$WORK/from-root.html"
run "$S"
check "specs: specs/ argument gives the same page" "$(cmp -s "$S/review.html" "$WORK/from-root.html" && echo same)" "same"
run "$CH"
check "specs: change folder argument gives the same page" "$(cmp -s "$S/review.html" "$WORK/from-root.html" && echo same)" "same"

# ---- Malformed input falls back to plain Markdown --------------------------

cp -r "$ROOT" "$WORK/broken"
B="$WORK/broken/specs/changes/drop-unsupported-params"
sed -i 's/Status: verified/Status: done/' "$B/tasks.md"
sed -i 's/^### R12 | decision | pending/### R12 decision pending/' "$B/record.md"
sed -i '/^Outcome:/d' "$B/review/phase-2.md"
sed -i '/^## Results/d' "$B/verification/phase-1.md"
printf '### D9 oops\n' >> "$WORK/broken/specs/deferred.md"
# Diagrams outside the subset or over the size rule, a stale and partial tour.
python3 - "$B/spec.md" <<'PY'
import sys
p = sys.argv[1]
s = open(p).read()
extra = ("### G2 Share of providers\n```mermaid\npie title Providers\n  \"OpenAI\": 2\n```\n"
         "### G3 Too many boxes\n```mermaid\nflowchart LR\n"
         + "".join("  N%d --> N%d\n" % (k, k + 1) for k in range(9)) + "```\n"
         "### G4 No picture\nOnly words.\n")
s = s.replace("## Invariants\n", extra + "## Invariants\n", 1)
open(p, "w").write(s)
PY
sed -e 's/^Head: .*/Head: 1111111/' -e '/^## Surprises$/,/^## Start here tomorrow$/{/^## Start here tomorrow$/!d}' \
  "$B/tour/phase-1.md" > "$B/tour/phase-2.md"
run "$WORK/broken" --out "$WORK/broken.html"
PAGE="$(cat "$WORK/broken.html")"
check "malformed: exits 0" "$RC" "0"
check "malformed: tasks note" "$(has "$PAGE" "unknown Status 'done'")" "yes"
check "malformed: tasks shown raw" "$(has "$PAGE" 'specs/changes/drop-unsupported-params/tasks.md: does not match the tasks contract')" "yes"
check "malformed: record note" "$(has "$PAGE" 'entry headings do not match the record contract')" "yes"
check "malformed: review note" "$(has "$PAGE" "no valid 'Outcome:' line")" "yes"
check "malformed: verification note" "$(has "$PAGE" "no '## Results' section yet")" "yes"
check "malformed: deferred note" "$(has "$PAGE" 'does not match the deferred contract')" "yes"
check "malformed: unsupported diagram shown as source" "$(has "$PAGE" "Diagram not drawn: &#x27;pie&#x27; diagrams are outside the drawn subset. Shown as Mermaid source.</div><pre><code>pie title Providers")" "yes"
check "malformed: oversize diagram flagged" "$(has "$PAGE" 'Larger than the diagram rule allows: 10 boxes (at most 8)')" "yes"
check "malformed: diagram without a block" "$(has "$PAGE" 'G4 No picture has no mermaid block')" "yes"
check "malformed: stale tour head" "$(has "$PAGE" 'written at 1111111 but the review last covered 5e2b7c9d1f3a4b6c8d0e2f4a6b8c0d2e4f6a8b0c')" "yes"
check "malformed: tour missing section" "$(has "$PAGE" 'missing section(s): Surprises')" "yes"
check "malformed: newest tour first, older collapsed" "$(before "$PAGE" 'id="change-drop-unsupported-params--tour-phase-2"' 'Older tour, read when needed')" "yes"

# ---- Without the adopt skill every file is still shown ---------------------

mkdir -p "$WORK/lone/spec-viewer/scripts"
cp "$GEN" "$WORK/lone/spec-viewer/scripts/"
set +e
OUT="$(python3 "$WORK/lone/spec-viewer/scripts/generate.py" "$ROOT" --out "$WORK/lone.html" 2>&1)"; RC=$?
set -e
PAGE="$(cat "$WORK/lone.html")"
check "no adopt: exits 0" "$RC" "0"
check "no adopt: report says so" "$(has "$OUT" 'progress parser: not found')" "yes"
check "no adopt: tasks shown raw with a note" "$(has "$PAGE" 'the progress parser (adopt skill) is not installed')" "yes"
check "no adopt: spec still rendered" "$(has "$PAGE" 'E1 Dropped parameter is reported')" "yes"
check "no renderer: diagrams shown as source" "$(has "$PAGE" 'the renderer (diagram.py) is missing')" "yes"

# ---- Diagram subset, outside the fixtures -----------------------------------

dg() { python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); import diagram; print(diagram.render(sys.stdin.read(), {"E3": "#e3"}))' "$HERE"; }
SVG="$(printf 'stateDiagram-v2\n  [*] --> Waiting\n  Waiting --> Retrying : E3 upstream timed out\n  Retrying --> Waiting\n  Retrying --> [*] : E3 budget exhausted\n' | dg)"
check "subset: state diagram drawn" "$(has "$SVG" '<svg class="dg"')" "yes"
check "subset: state start and end" "$(has "$SVG" 'class="dg-endring"')" "yes"
check "subset: state label linked" "$(has "$SVG" '<a href="#e3"><title>E3</title>')" "yes"
SVG="$(printf 'sequenceDiagram\n  A->>B: ask\n  alt ok\n    B-->>A: answer\n  else timeout\n    B--xA: nothing\n  end\n  Note over A,B: done\n' | dg)"
check "subset: sequence frames" "$(has "$SVG" '>alt <tspan class="dg-fl">[ok]</tspan>')" "yes"
check "subset: sequence note" "$(has "$SVG" 'class="dg-note"')" "yes"
SVG="$(printf 'flowchart TD\n  subgraph S\n  A-->B\n  end\n' | dg)"
check "subset: subgraph falls back" "$(has "$SVG" 'Diagram not drawn: &#x27;subgraph&#x27; is outside the drawn subset')" "yes"
SVG="$(printf 'flowchart LR\n  A[[odd' | dg)"
check "subset: broken text falls back, never raises" "$(has "$SVG" 'Diagram not drawn')" "yes"
SVG="$(printf 'flowchart LR\n  A[Caller] -- E3 asks --> B[Router]:::hot\n  B ==> C(Upstream)\n  C -.-> A\n  class C hot\n' | dg)"
check "subset: hot nodes and path" "$(printf '%s' "$SVG" | grep -o 'dg-n dg-hot\|dg-e dg-e-hot' | wc -l | tr -d ' ')" "3"
check "subset: dashed back edge" "$(has "$SVG" 'dg-e dg-e-dash')" "yes"

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
