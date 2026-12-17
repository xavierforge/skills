#!/usr/bin/env bash
# Test for merge.py: the landing and archiving rules of the spec.md contract.
#
# Builds a throwaway git repo whose first commit is the Baseline, with one
# change (drop-unsupported-params) in two phases and a second change that hits
# a block edited after Baseline. Asserts:
#   1. refusal on an unverified task, on blocks under Unassigned, on what the
#      validator shared with progress.py rejects (verified task without
#      Evidence, duplicate phase, malformed Detail block), on a phase already
#      landed; each refusal leaves the tree untouched
#   2. phase 1 applies Replace, Remove, Add verbatim and marks the phase landed
#   3. --dry-run prints the change and writes nothing
#   4. phase 2 replaces the block phase 1 landed, adds to a new file
#   5. conflict when another change edited the target block after Baseline;
#      Add fails when the heading exists
#   6. archive refusal while a phase is open, then the happy path with git mv,
#      and a plain move outside git
#   7. a block extracted from original/ after Baseline lands while its body
#      still matches the original at Baseline, and conflicts once edited
#   8. local mode (specs/ excluded from git): the Baseline text comes from the
#      copy sequence saved, a later edit conflicts, no copy conflicts, and the
#      untracked change folder is archived with a plain move
# Pure local filesystem, no network. Usage: test_merge.sh
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MERGE="$HERE/merge.py"

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
export SPECS_DATE=2026-12-16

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

# Runs merge.py on $REPO; sets OUT, ERR, RC.
merge() {
  set +e
  OUT="$(python3 "$MERGE" --root "$REPO" "$@" 2>"$WORK/stderr")"
  RC=$?
  set -e
  ERR="$(cat "$WORK/stderr")"
}

g() { git -C "$REPO" -c user.email=t@t -c user.name=t "$@"; }
clean() { [ -z "$(g status --porcelain)" ] && echo clean || echo dirty; }
commit() { g add -A && g commit -q -m "$1"; }

# tasks <change> <phase-1 status> <phase-2 status>; a verified task gets Evidence.
tasks() {
  local box1=' ' box2=' ' ev1='' ev2=''
  [ "$2" = verified ] && box1=x && ev1=' 7c21e0a'
  [ "$3" = verified ] && box2=x && ev2=' 9a1b2c3'

  cat > "$REPO/specs/changes/$1/tasks.md" <<EOF
# Tasks: $1
Baseline: $BASE
Branch: feat/$1
## Phase 1: Thinnest path

- [$box1] **T1** First
  - Behavior: b
  - Depends: none
  - Covers: E1
  - Files: src/a.rs
  - Tests: either order, focused \`make test\`, imitate tests/a.rs
  - Status: $2
  - Evidence:$ev1

Review at phase end: E1
## Phase 2: Every provider

- [$box2] **T2** Second
  - Behavior: b
  - Depends: T1
  - Covers: E2
  - Files: src/b.rs
  - Tests: either order, focused \`make test\`, imitate tests/b.rs
  - Status: $3
  - Evidence:$ev2

Review at phase end: E2
EOF
}

# ---- Fixture: Baseline commit with routing.md -------------------------------

REPO="$WORK/repo"
git init --quiet -b main "$REPO"
mkdir -p "$REPO/specs/current"
cat > "$REPO/specs/current/routing.md" <<'EOF'
# Routing
Source: imported from docs/routing-notes.md on 2026-11-02, not verified
## Model resolution
A request's `model` is matched against the alias table first, then against each provider's model list.
## Parameter translation
Parameters are passed through unchanged.
## Legacy retries
Every request is retried three times.
EOF
printf '# Invariants\n## INV-1 No parameter is dropped silently\n- Rule: r\n- Counterexample: c\nSince: request-tracing\n' \
  > "$REPO/specs/current/invariants.md"
commit "docs(specs): baseline"
BASE="$(g rev-parse HEAD)"

CH="$REPO/specs/changes/drop-unsupported-params"
mkdir -p "$CH"
cat > "$CH/spec.md" <<'EOF'
# Spec: drop-unsupported-params
## Examples
### E1 Dropped parameter is reported
- Rule: r
### E2 Dropped parameter is reported on a tool call
- Rule: r
## Detail
### Phase 1
#### current/routing.md | Replace | Parameter translation
The adapter translates parameters after model resolution. A parameter the upstream does not support is dropped, listed in the `x-router-dropped-params` response header and in the trace field `dropped_params`; the request still succeeds.
#### current/routing.md | Remove | Legacy retries
#### current/routing.md | Add | Parameter support per provider
Each provider's support follows the V1 table.

### Phase 2
#### current/routing.md | Replace | Parameter translation
Parameters are translated after model resolution; dropped ones are reported in the header and the trace.
#### current/invariants.md | Add | INV-3 Dropped lists agree
- Rule: The dropped list in the header equals the dropped list in the trace.
- Counterexample: header says `temperature`, trace says `[]`.
#### current/billing.md | Add | Invoice rounding
Totals are rounded half up to the cent.
EOF
printf '# Design: drop-unsupported-params\n## Decision\nOption 1.\n## Lasting decisions\n- Unsupported parameters are dropped, never rejected: reversing it breaks clients.\n' > "$CH/design.md"
tasks drop-unsupported-params implemented pending
commit "docs(specs): add change"

# ---- Case 1: refusals leave the tree untouched ------------------------------

merge drop-unsupported-params --phase 1
check "case 1a (T1 implemented): exits 1" "$RC" "1"
check "case 1a: names the unverified task" "$(has "$ERR" 'Phase 1 has unverified tasks: T1 (implemented)')" "yes"
check "case 1a: tree untouched" "$(clean)" "clean"

tasks drop-unsupported-params verified pending
commit "docs(specs): verify T1"
cp "$CH/spec.md" "$WORK/spec.good"
sed -i 's/^### Phase 2$/### Unassigned/' "$CH/spec.md"
commit "test: unassigned"
merge drop-unsupported-params --phase 1
check "case 1b (blocks under Unassigned): exits 1" "$RC" "1"
check "case 1b: names an unassigned block" "$(has "$ERR" "spec.md:16: block 'Parameter translation' is still under Unassigned")" "yes"
check "case 1b: tree untouched" "$(clean)" "clean"
cp "$WORK/spec.good" "$CH/spec.md"
commit "test: restore spec"

# refuse <desc> <want>: merge --phase 1 must refuse with <want> and write nothing.
refuse() {
  commit "test: $1"
  merge drop-unsupported-params --phase 1
  check "$1: exits 1" "$RC" "1"
  check "$1: stderr says '$2'" "$(has "$ERR" "$2")" "yes"
  check "$1: tree untouched" "$(clean)" "clean"
  cp "$WORK/spec.good" "$CH/spec.md"
  tasks drop-unsupported-params verified pending
  commit "test: restore"
}
sed -i 's/^  - Evidence: 7c21e0a$/  - Evidence:/' "$CH/tasks.md"
refuse "case 1c (verified task without Evidence)" "tasks.md:13: T1 is verified but its Evidence is empty"
sed -i 's/^## Phase 2: Every provider$/## Phase 1: Every provider/' "$CH/tasks.md"
refuse "case 1d (second Phase 1 with a pending task)" "tasks.md:16: duplicate Phase 1 (first at line 4)"
sed -i 's/^#### current\/routing.md | Remove | Legacy retries$/#### current\/routing.md | Delete | Legacy retries/' "$CH/spec.md"
refuse "case 1e (malformed Detail block)" "spec.md:11: malformed or misplaced block heading"

# ---- Case 2: phase 1 happy path ---------------------------------------------

merge drop-unsupported-params --phase 1
check "case 2 (phase 1): exits 0" "$RC" "0"
check "case 2: routing.md has Replace, Remove and Add applied" "$(cat "$REPO/specs/current/routing.md")" "# Routing
Source: imported from docs/routing-notes.md on 2026-11-02, not verified
## Model resolution
A request's \`model\` is matched against the alias table first, then against each provider's model list.
## Parameter translation
The adapter translates parameters after model resolution. A parameter the upstream does not support is dropped, listed in the \`x-router-dropped-params\` response header and in the trace field \`dropped_params\`; the request still succeeds.
Since: drop-unsupported-params
## Parameter support per provider
Each provider's support follows the V1 table.
Since: drop-unsupported-params"
check "case 2: phase heading marked landed" "$(grep -c '^### Phase 1 (landed 2026-12-16)$' "$CH/spec.md")" "1"
cp "$REPO/specs/current/routing.md" "$WORK/routing.landed"
g diff > "$WORK/landing.diff"
merge drop-unsupported-params --phase 1
check "case 2 (retry after an interruption before the land commit): exits 1" "$RC" "1"
check "case 2: the retry changes nothing" "$(g diff | cmp -s - "$WORK/landing.diff" && echo same)" "same"
commit "docs(specs): land drop-unsupported-params phase 1"

merge drop-unsupported-params --phase 1
check "case 2: landing phase 1 again exits 1" "$RC" "1"
check "case 2: says already landed" "$(has "$ERR" 'Phase 1 already landed on 2026-12-16')" "yes"

# A pushed landing undone by a revert lands again as if it never happened.
g -c core.editor=true revert --no-edit HEAD >/dev/null
check "case 2 (after a revert): phase 1 is no longer marked landed" "$(grep -c '^### Phase 1$' "$CH/spec.md")" "1"
merge drop-unsupported-params --phase 1
check "case 2 (land again after the revert): exits 0" "$RC" "0"
check "case 2: the second landing equals the first" "$(cmp -s "$REPO/specs/current/routing.md" "$WORK/routing.landed" && echo same)" "same"
commit "docs(specs): land drop-unsupported-params phase 1"

# ---- Case 3: dry run ----------------------------------------------------------

tasks drop-unsupported-params verified verified
commit "docs(specs): verify T2"
merge drop-unsupported-params --phase 2 --dry-run
check "case 3 (dry run): exits 0" "$RC" "0"
check "case 3: prints the new file" "$(has "$OUT" '+# Billing')" "yes"
check "case 3: prints the landed heading" "$(has "$OUT" '+### Phase 2 (landed 2026-12-16)')" "yes"
check "case 3: tree untouched" "$(clean)" "clean"

# ---- Case 4: phase 2 replaces the block phase 1 landed ----------------------

merge drop-unsupported-params --phase 2
check "case 4 (phase 2): exits 0" "$RC" "0"
check "case 4: Replace over phase 1's text" \
  "$(grep -A2 '^## Parameter translation$' "$REPO/specs/current/routing.md")" "## Parameter translation
Parameters are translated after model resolution; dropped ones are reported in the header and the trace.
Since: drop-unsupported-params"
check "case 4: new file created with a title" "$(cat "$REPO/specs/current/billing.md")" "# Billing
## Invoice rounding
Totals are rounded half up to the cent.
Since: drop-unsupported-params"
check "case 4: invariant appended" "$(tail -4 "$REPO/specs/current/invariants.md")" "## INV-3 Dropped lists agree
- Rule: The dropped list in the header equals the dropped list in the trace.
- Counterexample: header says \`temperature\`, trace says \`[]\`.
Since: drop-unsupported-params"
commit "docs(specs): land phase 2"

# ---- Case 5: conflicts --------------------------------------------------------

CH2="$REPO/specs/changes/other-change"
mkdir -p "$CH2"
printf '# Spec: other-change\n## Examples\n### E1 One\n### E2 Two\n## Detail\n### Phase 1\n#### current/routing.md | Add | Parameter support per provider\nx\n#### current/routing.md | Replace | Model resolution\nModels resolve by alias only.\n### Phase 2\n#### current/routing.md | Add | Fallback\ny\n' > "$CH2/spec.md"
tasks other-change verified verified
commit "docs(specs): add other change"
# Another change edits Model resolution after Baseline.
sed -i 's/alias table first/alias table only/' "$REPO/specs/current/routing.md"
commit "docs(specs): someone else edits model resolution"

merge other-change --phase 1
check "case 5 (conflicts): exits 1" "$RC" "1"
check "case 5: Add on an existing heading is named" \
  "$(has "$ERR" "'current/routing.md | Add | Parameter support per provider': heading already exists")" "yes"
check "case 5: Replace after another change is named" \
  "$(has "$ERR" "'current/routing.md | Replace | Model resolution': block differs from its text at Baseline")" "yes"
check "case 5: tree untouched" "$(clean)" "clean"

# ---- Case 6: archive -----------------------------------------------------------

merge other-change --archive
check "case 6a (archive with open phases): exits 1" "$RC" "1"
check "case 6a: names the open phases" "$(has "$ERR" 'spec phases not landed: 1, 2')" "yes"
check "case 6a: tree untouched" "$(clean)" "clean"

merge drop-unsupported-params --archive
check "case 6b (archive): exits 0" "$RC" "0"
check "case 6b: lasting decisions appended under the change name" "$(cat "$REPO/specs/current/decisions.md")" "# Decisions
## drop-unsupported-params
- Unsupported parameters are dropped, never rejected: reversing it breaks clients."
check "case 6b: folder moved to archive" \
  "$([ -f "$REPO/specs/archive/2026-12-16-drop-unsupported-params/spec.md" ] && [ ! -e "$CH" ] && echo moved)" "moved"
check "case 6b: move staged as a git rename" \
  "$(g status --porcelain | grep -c '^R  specs/changes/drop-unsupported-params/spec.md -> specs/archive/2026-12-16-drop-unsupported-params/spec.md')" "1"
g status --porcelain > "$WORK/archive.status"
merge drop-unsupported-params --archive
check "case 6b (retry after an interruption before the commit): exits 1" "$RC" "1"
check "case 6b: the retry says the change folder is gone" "$(has "$ERR" 'no change folder specs/changes/drop-unsupported-params')" "yes"
check "case 6b: the retry changes nothing" "$(g status --porcelain | cmp -s - "$WORK/archive.status" && echo same)" "same"

# Outside git: a plain move.
PLAIN="$WORK/plain"
mkdir -p "$PLAIN/specs/changes"
cp -r "$REPO/specs/archive/2026-12-16-drop-unsupported-params" "$PLAIN/specs/changes/drop-unsupported-params"
REPO="$PLAIN" merge drop-unsupported-params --archive
check "case 6c (archive outside git): exits 0" "$RC" "0"
check "case 6c: folder moved" "$([ -d "$PLAIN/specs/archive/2026-12-16-drop-unsupported-params" ] && echo moved)" "moved"

# ---- Case 7: a block extracted from original/ after Baseline ------------------

REPO="$WORK/extract"
git init --quiet -b main "$REPO"
mkdir -p "$REPO/specs/original" "$REPO/specs/current"
printf '# Service spec\nIntro text.\n## Authentication\nTokens expire after one hour.\nRefresh is not supported.\n## Limits\nTen requests per second.\n' \
  > "$REPO/specs/original/SPEC.md"
commit "chore(specs): adopt development flow"
BASE="$(g rev-parse HEAD)"
CH="$REPO/specs/changes/token-refresh"
mkdir -p "$CH"
printf '# Auth\nSource: imported from specs/original/SPEC.md on 2026-12-16, not verified\n## Authentication\nTokens expire after one hour.\nRefresh is not supported.\n' \
  > "$REPO/specs/current/auth.md"
printf '# Service spec\nIntro text.\nMoved to specs/current/auth.md.\n## Limits\nTen requests per second.\n' > "$REPO/specs/original/SPEC.md"
printf '# Spec: token-refresh\n## Examples\n### E1 One\n### E2 Two\n## Detail\n### Phase 1\n#### current/auth.md | Replace | Authentication\nTokens expire after one hour and can be refreshed once.\n### Phase 2\n#### current/auth.md | Add | Refresh\nz\n' > "$CH/spec.md"
tasks token-refresh verified pending
commit "docs(specs): spec token-refresh"
cp "$REPO/specs/current/auth.md" "$WORK/auth.extracted"
sed -i 's/one hour\.$/two hours./' "$REPO/specs/current/auth.md"
commit "docs(specs): edit the extracted block"
merge token-refresh --phase 1
check "case 7a (extracted block edited after extraction): exits 1" "$RC" "1"
check "case 7a: names the block" "$(has "$ERR" "'current/auth.md | Replace | Authentication': block differs from its text at Baseline")" "yes"
cp "$WORK/auth.extracted" "$REPO/specs/current/auth.md"
commit "docs(specs): restore the extracted block"
merge token-refresh --phase 1
check "case 7b (extracted block unchanged): exits 0" "$RC" "0"
check "case 7b: Replace applied over the extracted text" "$(cat "$REPO/specs/current/auth.md")" "# Auth
Source: imported from specs/original/SPEC.md on 2026-12-16, not verified
## Authentication
Tokens expire after one hour and can be refreshed once.
Since: token-refresh"

# ---- Case 8: local mode, specs/ untracked --------------------------------------

REPO="$WORK/local"
git init --quiet -b main "$REPO"
printf '/specs/\n' >> "$REPO/.git/info/exclude"
mkdir -p "$REPO/src" "$REPO/specs/current"
echo a > "$REPO/src/a.rs"
commit "feat(a): add a"
BASE="$(g rev-parse HEAD)"
printf '# Routing\n## Model resolution\nAliases first.\n' > "$REPO/specs/current/routing.md"
CH="$REPO/specs/changes/alias-only"
mkdir -p "$CH/baseline/current"
cp "$REPO/specs/current/routing.md" "$CH/baseline/current/routing.md"
printf '# Spec: alias-only\n## Examples\n### E1 One\n### E2 Two\n## Detail\n### Phase 1\n#### current/routing.md | Replace | Model resolution\nAliases only.\n### Phase 2\n#### current/routing.md | Add | Fallback\ny\n' > "$CH/spec.md"
tasks alias-only verified verified
check "case 8: nothing under specs/ is tracked" "$(g ls-files specs | wc -l | tr -d ' ')" "0"
sed -i 's/Aliases first\./Aliases first, then lists./' "$REPO/specs/current/routing.md"
merge alias-only --phase 1
check "case 8a (block edited after the saved Baseline copy): exits 1" "$RC" "1"
check "case 8a: names the block" "$(has "$ERR" "'current/routing.md | Replace | Model resolution': block differs from its text at Baseline")" "yes"
cp "$CH/baseline/current/routing.md" "$REPO/specs/current/routing.md"
mv "$CH/baseline" "$WORK/saved-baseline"
merge alias-only --phase 1
check "case 8b (no saved copy, nothing in git): Replace refuses" "$RC" "1"
mv "$WORK/saved-baseline" "$CH/baseline"
merge alias-only --phase 1
check "case 8c (block equals the saved copy): exits 0" "$RC" "0"
check "case 8c: Replace applied" "$(sed -n '3,4p' "$REPO/specs/current/routing.md")" "Aliases only.
Since: alias-only"
merge alias-only --phase 2
check "case 8c: phase 2 lands" "$RC" "0"
merge alias-only --archive
check "case 8d (archive an untracked folder inside git): exits 0" "$RC" "0"
check "case 8d: plain move, no git mv" "$(has "$OUT" '(git mv)')" "no"
check "case 8d: folder moved" "$([ -f "$REPO/specs/archive/2026-12-16-alias-only/spec.md" ] && [ ! -e "$CH" ] && echo moved)" "moved"
check "case 8d: git still sees a clean tree" "$(clean)" "clean"

# ---- Case 9: tracked mode, a block copied from a registered project document --

REPO="$WORK/registered"
git init --quiet -b main "$REPO"
mkdir -p "$REPO/docs" "$REPO/specs/current"
printf '# Contracts\n## Authentication\nTokens expire after one hour.\n## Limits\nTen requests per second.\n' > "$REPO/docs/CONTRACTS.md"
printf '# Specs\n' > "$REPO/specs/README.md"
commit "chore(specs): adopt development flow"
BASE="$(g rev-parse HEAD)"
CH="$REPO/specs/changes/token-refresh"
mkdir -p "$CH"
printf '# Auth\nSource: imported from docs/CONTRACTS.md on 2026-12-16, not verified\n## Authentication\nTokens expire after one hour.\n' > "$REPO/specs/current/auth.md"
printf '# Spec: token-refresh\n## Examples\n### E1 One\n### E2 Two\n## Detail\n### Phase 1\n#### current/auth.md | Replace | Authentication\nTokens can be refreshed once.\n### Phase 2\n#### current/auth.md | Add | Refresh\nz\n' > "$CH/spec.md"
tasks token-refresh verified pending
commit "docs(specs): spec token-refresh"
check "case 9: the project document is left as it was" "$(g diff --stat "$BASE" -- docs | wc -l | tr -d ' ')" "0"
sed -i 's/one hour\.$/one hour, refreshable once./' "$REPO/docs/CONTRACTS.md"
commit "docs(auth): update the contract as the project rule asks"
merge token-refresh --phase 1
check "case 9a (copy of a document outside specs/, document updated since): exits 0" "$RC" "0"
check "case 9a: Replace applied over the copied text" "$(sed -n '3,5p' "$REPO/specs/current/auth.md")" "## Authentication
Tokens can be refreshed once.
Since: token-refresh"
sed -i 's|imported from docs/|imported from /docs/|' "$REPO/specs/current/auth.md"
git -C "$REPO" checkout -q HEAD~1 -- specs/current/auth.md specs/changes
sed -i 's|imported from docs/|imported from /docs/|' "$REPO/specs/current/auth.md"
sed -i 's/one hour\.$/two hours./' "$REPO/specs/current/auth.md"
commit "docs(specs): edit the copied block"
merge token-refresh --phase 1
check "case 9b (copied block edited, Source written with /): exits 1" "$RC" "1"
check "case 9b: names the block" "$(has "$ERR" "'current/auth.md | Replace | Authentication': block differs from its text at Baseline")" "yes"
sed -i 's/two hours\.$/one hour./' "$REPO/specs/current/auth.md"
commit "docs(specs): restore the copied block"
merge token-refresh --phase 1
check "case 9c (copied block unchanged, Source written with /): exits 0" "$RC" "0"

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
