#!/usr/bin/env python3
"""Regenerate the progress block of specs/README.md and every active change's
handoff.md from specs/changes/*.

Usage: progress.py [--root DIR] [--check]
       progress.py [--root DIR] --gate CHANGE --phase N
       progress.py [--root DIR] --hashes CHANGE [--phase N]
       progress.py [--root DIR] --rerecord CHANGE --from OLD_HEAD
       progress.py [--root DIR] --drift [DOMAIN]
       progress.py [--root DIR] --mode

Validates every change first (validate_change: tasks.md against the tasks
contract, spec.md's Detail section, and the two against each other); any
problem is printed to stderr as file:line and nothing is written (exit 1).
--check writes nothing and exits 1 when the block or a handoff.md is stale or
a change is invalid; the Date and HEAD lines of handoff.md never make it
stale. The date written is SPECS_DATE (YYYY-MM-DD) when set, otherwise today.
--gate writes nothing and checks one phase's verification gate (gate_failures:
task states, result rows, evidence on disk, Verified head freshness, the
owner's replay);
it prints one line per failure to stderr and exits 1, or exits 0. The Next step
of handoff.md reuses the same checks, so it never disagrees with the gate.
--hashes prints each Detail phase's spec hash (the approved content of the
phase, as Approved: and Spec hash: record it) and the hash of
specs/verification.md. --rerecord rewrites the Commits: fields of tasks.md
after a history fold (OLD_HEAD is the head before it). --drift lists, per
Coverage row, the commits that touched its code paths after its Confirmed
commit and that the flow did not make. --mode prints tracked or local.
None of these read a commit or pull request message, and none read spec
files from git, so they work whether or not specs/ is tracked.
The parsers and the validator here are shared with merge.py.
"""
import argparse
import datetime
import hashlib
import os
import re
import subprocess
import sys

BEGIN, END = "<!-- progress:begin -->", "<!-- progress:end -->"
HEADER_RE = re.compile(r"^(Baseline|Branch|Worktree):\s*(.*)$")
PHASE_RE = re.compile(r"^## Phase (\d+): (.+)$")
TASK_RE = re.compile(r"^- \[([ x])\] \*\*(T\d+)\*\* \S")
FIELD_RE = re.compile(r"^\s+- (\w+):(.*)$")
REVIEW_RE = re.compile(r"^Review at phase end:(.*)$")
STATUS_RE = re.compile(r"^(pending|implemented|verified|blocked \((R\d+)\))$")
FIELDS = ("Behavior", "Depends", "Covers", "Files", "Tests", "Status", "Evidence")
FOCUSED_RE = re.compile(r"focused `[^`]+`")
RECORD_RE = re.compile(r"^### (R\d+) \| (\w+) \| (\w+)\s*$")
DETAIL_PHASE_RE = re.compile(r"^### Phase (\d+)(?: \(landed (\d{4}-\d{2}-\d{2})\))?\s*$")
BLOCK_RE = re.compile(r"^#### (\S+) \| (Add|Replace|Remove) \| (.+?)\s*$")
SPEC_ID_RE = re.compile(r"^### ([EV]\d+)\b")
INV_RE = re.compile(r"^- (INV-\d+) \((existing|new)\b")
ENTRY_FIELD_RE = re.compile(r"^- (\w+):\s*(.*)$")
OUTCOME_ROW_RE = re.compile(r"^\| Outcome \|(.*)\|\s*$")
PR_LINE_RE = re.compile(r"^- Phase (\d+): #(\d+) prepared at ([0-9a-f]{40})(?:, code patch ([0-9a-f]{40}))?"
                        r"(?:, merged ([0-9a-f]{7,40}) on (\d{4}-\d{2}-\d{2}))?\s*$")
COMMITS_RE = re.compile(r"^\s+- Commits:(.*)$")
MODE_RE = re.compile(r"^Mode: (tracked|local)\s*$")
NOTES = "## Notes"
VOLATILE = ("- Date: ", "- HEAD: ")


def read_lines(path):
    with open(path, encoding="utf-8") as f:
        return f.read().splitlines()


def strip_blank(lines):
    lines = list(lines)
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return lines


def record_entries(path):
    """{R id: (kind, state)} from record.md headings, or None when absent."""
    if not os.path.exists(path):
        return None
    return {m[1]: (m[2], m[3]) for m in map(RECORD_RE.match, read_lines(path)) if m}


def record_details(path):
    """{R id: {field: value}} for every record.md entry, plus the Outcome row
    of the execution contract under the key None ("" when absent)."""
    details, cur = {None: ""}, None
    for line in read_lines(path) if os.path.exists(path) else []:
        m = RECORD_RE.match(line)
        if m:
            cur = details.setdefault(m[1], {})
            continue
        if line.startswith("#"):
            cur = None
            continue
        m = OUTCOME_ROW_RE.match(line)
        if m and cur is None:
            details[None] = m[1].strip()
        m = ENTRY_FIELD_RE.match(line)
        if m and cur is not None:
            cur.setdefault(m[1], m[2].strip())
    return details


def pull_requests(path):
    """{phase number: {number, prepared, patch, merged}} from the
    '## Pull requests' lines of record.md; land writes them."""
    prs = {}
    for line in read_lines(path) if os.path.exists(path) else []:
        m = PR_LINE_RE.match(line)
        if m:
            prs[int(m[1])] = {"number": m[2], "prepared": m[3], "patch": m[4], "merged": m[5]}
    return prs


def commit_entries(text):
    """[(sha, patch-id)] from a Commits: field: '<sha> <patch-id>; ...'."""
    out = []
    for part in text.split(";"):
        tok = part.split()
        if len(tok) == 2 and all(HEX_RE.match(t) for t in tok):
            out.append((tok[0], tok[1]))
    return out


def kept_failures(details):
    """Task ids whose latest `Attempt:` entry was rejected (by verify or by an
    answer "the code is wrong"), discarded or failed, no try after it: a kept
    code failure or no accepted try, which sends the task to pending (tasks.md)."""
    latest = {}
    for r, e in details.items():
        m = r and "Attempt" in e and re.search(r"\bTask: (T\d+)", e.get("Date", ""))
        if m:
            latest[m[1]] = e.get("Result", "").startswith(("rejected by verify", "discarded", "failed"))
    return {t for t, kept in latest.items() if kept}


def parse_tasks(path, label, record_ids=None):
    """Return (header, phases, errors) for one tasks.md."""
    header, phases, seen, errors = {}, [], {}, []
    task = None

    def err(n, msg):
        errors.append(f"{label}:{n}: {msg}")

    for n, line in enumerate(read_lines(path), 1):
        m = PHASE_RE.match(line)
        if m:
            num = int(m[1])
            first = next((p["line"] for p in phases if p["num"] == num), None)
            if first:
                err(n, f"duplicate Phase {num} (first at line {first})")
            elif phases and num < phases[-1]["num"]:
                err(n, f"Phase {num} comes after Phase {phases[-1]['num']}; phase numbers must ascend")
            phases.append({"num": int(m[1]), "title": m[2].strip(), "review": None, "line": n, "tasks": []})
            task = None
            continue
        m = HEADER_RE.match(line)
        if m and not phases:
            header[m[1]] = m[2].strip()
            continue
        m = REVIEW_RE.match(line)
        if m:
            if phases:
                phases[-1]["review"] = m[1].strip()
                phases[-1]["review_line"] = n
            else:
                err(n, "'Review at phase end:' outside a phase")
            task = None
            continue
        if line.startswith("- ["):
            task = None
            m = TASK_RE.match(line)
            if not m:
                err(n, "malformed task line")
            elif not phases:
                err(n, f"{m[2]} is outside a phase")
            else:
                if m[2] in seen:
                    err(n, f"duplicate task id {m[2]} (first at line {seen[m[2]]})")
                seen[m[2]] = n
                task = {"id": m[2], "title": line[m.end() - 1:].strip(), "checked": m[1] == "x",
                        "line": n, "fields": {}}
                phases[-1]["tasks"].append(task)
            continue
        m = FIELD_RE.match(line)
        if m and task:
            task["fields"][m[1]] = (m[2].strip(), n)

    for key in ("Baseline", "Branch"):
        if key not in header:
            err(1, f"missing header line '{key}:'")
    for p in phases:
        if p["review"] is None:
            err(p["line"], f"Phase {p['num']} has no 'Review at phase end:' line")
        for t in p["tasks"]:
            missing = [f for f in FIELDS if f not in t["fields"]]
            if missing:
                err(t["line"], f"{t['id']} is missing {', '.join(missing)}")
            tests, tn = t["fields"].get("Tests", ("", t["line"]))
            if "Tests" in t["fields"] and not FOCUSED_RE.search(tests):
                err(tn, f"{t['id']} Tests names no focused `<command>`")
            status, sn = t["fields"].get("Status", ("", t["line"]))
            t["status"] = status
            m = STATUS_RE.match(status)
            if "Status" in t["fields"] and not m:
                err(sn, f"{t['id']} has unknown Status '{status}'")
            if m and t["checked"] != (status == "verified"):
                box = "[x]" if t["checked"] else "[ ]"
                err(t["line"], f"{t['id']} checkbox is {box} but Status is '{status}'")
            evidence, en = t["fields"].get("Evidence", ("", t["line"]))
            if status == "verified" and "Evidence" in t["fields"] and not evidence:
                err(en, f"{t['id']} is verified but its Evidence is empty")
            if m and m[2] and record_ids is not None and m[2] not in record_ids:
                err(sn, f"{t['id']} is blocked by {m[2]}, which record.md does not have")
    return header, phases, errors


def parse_detail(path, label):
    """Return (unassigned blocks, phases, errors) from the Detail section of spec.md."""
    unassigned, phases, errors = [], [], []
    inside, group, block = False, None, None
    for n, line in enumerate(read_lines(path), 1):
        if line.startswith("## "):
            inside, group, block = line.strip() == "## Detail", None, None
        elif not inside:
            continue
        elif line.startswith("### "):
            block = None
            m = DETAIL_PHASE_RE.match(line)
            if m:
                first = next((p["line"] for p in phases if p["num"] == int(m[1])), None)
                if first:
                    errors.append(f"{label}:{n}: duplicate '### Phase {m[1]}' under Detail (first at line {first})")
                phases.append({"num": int(m[1]), "landed": m[2], "line": n, "blocks": []})
                group = phases[-1]["blocks"]
            elif line.strip() == "### Unassigned":
                group = unassigned
            else:
                group = None
                errors.append(f"{label}:{n}: unknown Detail heading '{line}'")
        elif line.startswith("#### "):
            m = BLOCK_RE.match(line)
            if not m or group is None:
                block = None
                errors.append(f"{label}:{n}: malformed or misplaced block heading '{line}'")
            else:
                block = {"target": m[1], "op": m[2], "heading": m[3], "line": n, "text": []}
                group.append(block)
        elif block is not None:
            block["text"].append(line)
    for b in unassigned + [b for p in phases for b in p["blocks"]]:
        b["text"] = strip_blank(b["text"])
    return unassigned, phases, errors


def spec_ids(path):
    """{id: (line, kind)} for E and V headings and invariants in spec.md.

    kind is "cover" (a task must cover it), "baseline" (an example heading
    ending in "(baseline)": current behaviour this change replaces; no task
    may name it) or "free" (an existing invariant: may be covered, need not).
    """
    ids, section = {}, None
    for n, line in enumerate(read_lines(path), 1):
        if line.startswith("## "):
            section = line.strip()
            continue
        if section == "## Detail":
            continue
        m = SPEC_ID_RE.match(line)
        if m:
            ids.setdefault(m[1], (n, "baseline" if line.rstrip().endswith("(baseline)") else "cover"))
        m = INV_RE.match(line) if section == "## Invariants" else None
        if m:
            ids.setdefault(m[1], (n, "cover" if m[2] == "new" else "free"))
    return ids


def id_list(text):
    return [i.strip() for i in text.split(",") if i.strip()]


def cross_check(phases, tasks_label, spec_path, spec_label, unassigned, spec_phases):
    """Errors from checking one change's tasks.md against its spec.md."""
    errors = []
    ids = spec_ids(spec_path)

    def named(i, where, what):
        if i not in ids:
            errors.append(f"{where}: {what} {i}, which spec.md does not have")
        elif ids[i][1] == "baseline":
            errors.append(f"{where}: {what} {i}, which is a baseline example (spec.md:{ids[i][0]})")

    covered, earlier = set(), set()
    for p in phases:
        for t in p["tasks"]:
            text, n = t["fields"].get("Covers", ("", t["line"]))
            for i in id_list(text):
                covered.add(i)
                named(i, f"{tasks_label}:{n}", f"{t['id']} covers")
            text, n = t["fields"].get("Depends", ("none", t["line"]))
            for i in id_list(text) if text != "none" else []:
                if i not in earlier:
                    errors.append(f"{tasks_label}:{n}: {t['id']} depends on {i}, which is not an earlier task")
            earlier.add(t["id"])
        for i in id_list(p["review"] or ""):
            named(i, f"{tasks_label}:{p['review_line']}", f"Phase {p['num']} reviews")
    for i, (n, kind) in ids.items():
        if kind == "cover" and i not in covered:
            errors.append(f"{spec_label}:{n}: {i} is not in any task's Covers")
    for b in unassigned:
        errors.append(f"{spec_label}:{b['line']}: block '{b['heading']}' is still under Unassigned")
    detail = {p["num"] for p in spec_phases}
    planned = {p["num"] for p in phases}
    for p in phases:
        if p["num"] not in detail:
            errors.append(f"{tasks_label}:{p['line']}: Phase {p['num']} has no '### Phase {p['num']}' under Detail in spec.md")
    for p in spec_phases:
        if p["num"] not in planned:
            errors.append(f"{spec_label}:{p['line']}: '### Phase {p['num']}' under Detail has no '## Phase {p['num']}' in tasks.md")
    return errors


def validate_change(root, name):
    """Parse and validate one folder under specs/changes/; the one validator
    both scripts use. Returns a dict whose "errors" lists every problem."""
    d = os.path.join(root, "specs", "changes", name)
    rel = os.path.relpath(d, root)
    c = {"name": name, "dir": d, "rel": rel, "records": record_entries(os.path.join(d, "record.md")),
         "prs": pull_requests(os.path.join(d, "record.md")),
         "header": {}, "phases": [], "unassigned": [], "spec_phases": [], "errors": []}
    tasks_path, spec_path = os.path.join(d, "tasks.md"), os.path.join(d, "spec.md")
    c["has_tasks"], c["has_spec"] = os.path.exists(tasks_path), os.path.exists(spec_path)
    if c["has_tasks"]:
        c["header"], c["phases"], errs = parse_tasks(tasks_path, f"{rel}/tasks.md", c["records"])
        c["errors"] += errs
        kept = kept_failures(record_details(os.path.join(d, "record.md")))
        c["errors"] += [f"{rel}/tasks.md:{t['fields']['Status'][1]}: {t['id']} is implemented but keeps a code "
                        "failure or has no accepted try (latest attempt rejected, discarded or failed); the result precedence of tasks.md returns it to pending"
                        for p in c["phases"] for t in p["tasks"] if t["status"] == "implemented" and t["id"] in kept]
    if c["has_spec"]:
        c["unassigned"], c["spec_phases"], errs = parse_detail(spec_path, f"{rel}/spec.md")
        c["errors"] += errs
        if c["has_tasks"]:
            c["errors"] += cross_check(c["phases"], f"{rel}/tasks.md", spec_path, f"{rel}/spec.md",
                                       c["unassigned"], c["spec_phases"])
    return c


def counts(tasks):
    st = [t["status"] for t in tasks]
    return (len(st), st.count("implemented"), st.count("verified"),
            sum(1 for s in st if s.startswith("blocked")))


def change_section(c):
    """The progress block section of one validated change."""
    pending = sum(1 for kind, state in (c["records"] or {}).values() if (kind, state) == ("decision", "pending"))
    landed = sum(1 for p in c["spec_phases"] if p["landed"])
    n, i, v, b = counts([t for p in c["phases"] for t in p["tasks"]])
    lines = [f"### {c['name']}",
             f"Branch: {c['header'].get('Branch', '-')} | Tasks: {n} | Implemented: {i} | Verified: {v} "
             f"| Blocked: {b} | Pending decisions: {pending} | Spec phases landed: {landed}/{len(c['spec_phases'])}"]
    if c["phases"]:
        lines += ["", "| Phase | Total | Implemented | Verified | Blocked | Re-check at phase end |",
                  "| --- | --- | --- | --- | --- | --- |"]
        for p in c["phases"]:
            n, i, v, b = counts(p["tasks"])
            lines.append(f"| {p['num']}: {p['title']} | {n} | {i} | {v} | {b} | {p['review'] or ''} |")
    return "\n".join(lines)


def render_block(changes):
    if not changes:
        return f"{BEGIN}\nNo active changes.\n{END}"
    return f"{BEGIN}\n## Active changes\n" + "\n\n".join(map(change_section, changes)) + f"\n{END}"


# ---- handoff.md -----------------------------------------------------------

def today():
    return os.environ.get("SPECS_DATE") or datetime.date.today().isoformat()


def git_head(root):
    """Short sha of HEAD, or None outside a git repository."""
    try:
        r = subprocess.run(["git", "-C", root, "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    except OSError:
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def first_match(path, regex):
    """Group 1 of the first line of path matching regex, or None."""
    for line in read_lines(path) if os.path.exists(path) else []:
        m = re.match(regex, line)
        if m:
            return m[1]
    return None


def shorten(text, width=80):
    return text if len(text) <= width else text[:width - 3].rstrip() + "..."


def git_run(root, *args):
    """git -C root args, or None when git is missing."""
    try:
        return subprocess.run(["git", "-C", root, *args], capture_output=True, text=True)
    except OSError:
        return None


def git_ok(root, *args):
    r = git_run(root, *args)
    return bool(r) and r.returncode == 0


def spec_view(root, rel_spec, num):
    """The approved spec content of phase num in the working tree's spec.md:
    everything outside Detail plus the '### Phase <num>' blocks, the landed
    mark dropped (verification-phase.md). None when the file is missing."""
    path = os.path.join(root, rel_spec)
    if not os.path.exists(path):
        return None
    out, detail, own = [], False, False
    for line in read_text(path).splitlines():
        if line.startswith("## "):
            detail = line == "## Detail"
        if line.startswith("### "):
            own = re.match(rf"^### Phase {num}( |$)", line) is not None
        if not detail or own:
            out.append(re.sub(r" \(landed [0-9-]+\)$", "", line))
    return out


def short_hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def spec_hash(root, rel_spec, num):
    """The spec hash of phase num: Approved: and Spec hash: record it."""
    view = spec_view(root, rel_spec, num)
    return None if view is None else short_hash("\n".join(view) + "\n")


def file_hash(path):
    return short_hash(read_text(path)) if os.path.exists(path) else None


def same_code(root, a, b):
    """True when commits a and b hold the same code outside specs/; False
    otherwise, an unavailable git or sha included."""
    return git_ok(root, "diff", "--quiet", a, b, "--", ".", ":(exclude)specs")


RESULT_ROW_RE = re.compile(r"^\|([^|]*)\|([^|]*)\|([^|]*)\|(.*)\|\s*$")
RECHECK_RE = re.compile(r"^User re-check: \d{4}-\d{2}-\d{2}, run-(\d+) at ([0-9a-f]{7,40}), "
                        r"spec ([0-9a-f]{16}), verification\.md ([0-9a-f]{16}), (.+?)\s*$")
SHA_RE = re.compile(r"^(?=.*\d)[0-9a-f]{7,40}$")
RUN_RE = re.compile(r"(^|/)verification/phase-\d+/run-\d+/")  # a path inside a run folder
HEX_RE = re.compile(r"^[0-9a-f]{7,40}$")  # a task's Evidence: commit context, letters-only ids too


def read_phase_file(path):
    """(Verified head, Spec hash, Results rows as [id, precondition, result,
    evidence], User re-check lines)."""
    head, shash, rows, rechecks, inside = None, None, [], [], False
    for line in read_lines(path):
        m = re.match(r"^Verified head: (\S+)", line)
        if m and head is None:
            head = m[1]
        m = re.match(r"^Spec hash: (\S+)", line)
        if m and shash is None:
            shash = m[1]
        if line.startswith("## "):
            inside = line.strip() == "## Results"
        elif inside and line.startswith("User re-check:"):
            rechecks.append(line)
        elif inside and RESULT_ROW_RE.match(line):
            cells = [x.strip() for x in RESULT_ROW_RE.match(line).groups()]
            if cells[0] != "Example" and not set(cells[0]) <= set("-: "):
                rows.append(cells)
    return head, shash, rows, rechecks


def variation_rows(path):
    """{V id: number of data rows in its table} from spec.md outside Detail."""
    rows, cur, sep, section = {}, None, False, None
    for line in read_lines(path):
        if line.startswith("## "):
            section, cur = line.strip(), None
        elif section == "## Detail":
            continue
        elif line.startswith("#"):
            m = SPEC_ID_RE.match(line)
            cur, sep = (m[1] if m and m[1].startswith("V") else None), False
            if cur:
                rows[cur] = 0
        elif cur and line.startswith("|"):
            if re.match(r"^\|\s*:?-{3}", line):
                sep = True
            elif sep:
                rows[cur] += 1
    return rows


def evidence_targets(text, sha=SHA_RE):
    """The pointers in an Evidence cell or field that name a file or a commit."""
    out = []
    for tok in re.split(r"[,;\s]+", text):
        tok = re.sub(r"(:\d+)?[.:]?$", "", tok.strip("`()"))
        if sha.match(tok) or "/" in tok:
            out.append(tok)
    return out


def patch_ids(root, rev_range):
    """{patch-id: sha} of the non-merge commits in rev_range (git patch-id --stable)."""
    log = git_run(root, "log", "-p", "--no-merges", "--format=commit %H", rev_range)
    if not log or log.returncode != 0 or not log.stdout:
        return {}
    try:
        r = subprocess.run(["git", "-C", root, "patch-id", "--stable"], input=log.stdout,
                           capture_output=True, text=True)
    except OSError:
        return {}
    return {pid: sha for pid, sha in (l.split() for l in r.stdout.splitlines() if len(l.split()) == 2)}


def commits_resolve(root, c, task, cache):
    """True when every Commits: entry of task resolves: its sha is in HEAD's
    history, or a commit between Baseline and HEAD has its patch-id; False when
    one does not or there is none; None when Baseline does not resolve (history
    before it is never searched)."""
    base = c["header"].get("Baseline", "")
    if not base or not git_ok(root, "cat-file", "-e", f"{base}^{{commit}}"):
        return None
    entries = commit_entries(task["fields"].get("Commits", ("",))[0])
    if not entries:
        return False
    if "pids" not in cache:
        cache["pids"] = patch_ids(root, f"{base}..HEAD")
    return all(git_ok(root, "merge-base", "--is-ancestor", sha, "HEAD") or pid in cache["pids"]
               for sha, pid in entries)


def replay_failure(root, rechecks, latest, head, shash, vhash):
    """Why the owner's replay does not hold for this run, or None. A line counts
    while specs/verification.md still has its hash and the approved spec of the
    phase still has its spec hash, and it was made on the latest run at the
    Verified head, or on the same code (carried forward); the last line that
    counts is the verdict."""
    counted = []
    for line in rechecks:
        m = RECHECK_RE.match(line)
        if not m or m[4] != vhash or m[3] != shash:
            continue
        if (int(m[1]) == latest and head.startswith(m[2])) or same_code(root, m[2], head):
            counted.append(m[5])
    if not counted:
        return f"no User re-check line counts for run-{latest} at {head[:7]} (first use needs the owner's replay)"
    if counted[-1] != "no differences":
        return f"the latest User re-check reports a difference: {counted[-1]}"
    return None


def gate_failures(root, c, num):
    """[(kind, message)] for phase num of a validated change, empty when the gate
    holds; kind is "replay" for the owner's replay, "check" for the rest."""
    phase = next((p for p in c["phases"] if p["num"] == num), None)
    if phase is None:
        return [("check", f"{c['rel']}/tasks.md has no Phase {num}")]
    rel_vf = f"{c['rel']}/verification/phase-{num}.md"
    if not os.path.exists(os.path.join(root, rel_vf)):
        return [("check", f"{rel_vf} does not exist")]
    fails = [("check", f"{c['rel']}/tasks.md {t['id']}: Status is {t['status']}, not implemented or verified")
             for t in phase["tasks"] if t["status"] not in ("implemented", "verified")]
    head, shash, rows, rechecks = read_phase_file(os.path.join(root, rel_vf))
    vrows = variation_rows(os.path.join(c["dir"], "spec.md"))
    ids = [i for t in phase["tasks"] for i in id_list(t["fields"].get("Covers", ("",))[0])]
    expected = []
    for i in dict.fromkeys(ids + id_list(phase["review"] or "")):
        if i.startswith("V") and not vrows.get(i):
            fails.append(("check", f"{c['rel']}/spec.md: {i} has no variation table data rows"))
        expected += [f"{i}#{r}" for r in range(1, vrows.get(i, 0) + 1)] if i.startswith("V") else [i]
    present = {r[0] for r in rows}
    fails += [("check", f"{rel_vf}: no Results row for {i}") for i in expected + ["suite", "counterexample"]
              if i not in present]
    fails += [("check", f"{rel_vf}: {r[0]} is {r[2] or 'empty'}, not passed") for r in rows if r[2] != "passed"]
    fails += [("check", f"{rel_vf}: {r[0]} is passed although its precondition was not met")
              for r in rows if r[2] == "passed" and r[1] == "no"]
    latest = max((int(k) for r in rows for k in re.findall(rf"phase-{num}/run-(\d+)/", r[3])), default=None)
    run_dir = os.path.realpath(os.path.join(c["dir"], "verification", f"phase-{num}", f"run-{latest}"))
    # Run folders are git-ignored and local: once the phase landed, a missing run file is no failure.
    landed = any(p["num"] == num and p["landed"] for p in c["spec_phases"])
    for r in rows:
        paths = [p for tok in evidence_targets(r[3]) if not SHA_RE.match(tok)
                 for p in (os.path.join(c["dir"], tok.split("#")[0]), os.path.join(root, tok.split("#")[0]))]
        if latest is None or not any((landed or os.path.isfile(p)) and os.path.realpath(p).startswith(run_dir + os.sep)
                                     for p in paths):
            fails.append(("check", f"{rel_vf}: {r[0]} names no evidence file in "
                                   f"verification/phase-{num}/run-{latest or '<k>'}/ (the latest run)"))
    in_git = git_ok(root, "rev-parse", "--git-dir")
    tasks = {t["id"]: t for t in phase["tasks"]}
    sources = [(f"{rel_vf} {r[0]}", r[3], None) for r in rows] + \
        [(f"{c['rel']}/tasks.md {t['id']}", t["fields"].get("Evidence", ("",))[0], t["id"]) for t in phase["tasks"]]
    cache = {}
    for where, text, tid in sources:
        sha = HEX_RE if tid else SHA_RE
        for tok in evidence_targets(text, sha):
            if sha.match(tok):
                ok = not in_git or git_ok(root, "cat-file", "-e", f"{tok}^{{commit}}")
                found = None if ok or tid is None else commits_resolve(root, c, tasks[tid], cache)
                if not ok and tid is not None and found is None:
                    fails.append(("check", f"{where}: Evidence {tok} does not exist and Baseline "
                                           f"{c['header'].get('Baseline') or '(empty)'} does not resolve, so no recorded commit is searched"))
                    continue
                ok = ok or bool(found)
            else:
                path = tok.split("#")[0]
                ok = os.path.exists(os.path.join(c["dir"], path)) or os.path.exists(os.path.join(root, path)) \
                    or (landed and RUN_RE.search(path) is not None)
            if not ok:
                fails.append(("check", f"{where}: Evidence {tok} does not exist"
                                       + (" and its Commits: entries do not resolve" if tid and sha.match(tok) else "")))
    rel_spec = f"{c['rel']}/spec.md"
    current = spec_hash(root, rel_spec, num)
    if not head:
        fails.append(("check", f"{rel_vf}: no Verified head"))
    elif not same_code(root, head, "HEAD"):
        fails.append(("check", f"{rel_vf}: Verified head {head[:7]} is stale (code changed outside specs/, or git cannot compare)"))
    elif not shash or shash != current:
        fails.append(("check", f"{rel_vf}: Verified head {head[:7]} is stale (Spec hash {shash or 'missing'}, "
                               f"phase {num}'s approved spec now hashes to {current})"))
    archive = os.path.join(root, "specs", "archive")
    first_use = not (os.path.isdir(archive) and any(os.path.isdir(os.path.join(archive, e)) for e in os.listdir(archive)))
    if head and first_use:
        vhash = file_hash(os.path.join(root, "specs", "verification.md"))
        why = replay_failure(root, rechecks, latest, head, current, vhash)
        if why:
            fails.append(("replay", f"{rel_vf}: {why}"))
    return fails


def held_tasks(decisions):
    """Task ids a pending `Acted: no, blocked <T ids>` decision names."""
    return {t for d in decisions.values() if d.get("Acted", "").startswith("no")
            for t in re.findall(r"\bT\d+\b", d["Acted"])}


def design_undecided(path):
    """True when design.md exists and its Decision is still open: `Choice:
    undecided`, or (the earlier shape) a Decision section missing, empty or
    holding only template placeholders."""
    if not os.path.exists(path):
        return False
    body, inside = [], False
    for line in read_lines(path):
        if line.startswith("## "):
            inside = line.strip() == "## Decision"
        elif inside and line.strip():
            body.append(line.strip())
    if any(re.fullmatch(r"(- )?Choice:\s*undecided\.?", l, re.I) for l in body):
        return True
    return not [l for l in body if not re.fullmatch(r"(- )?([^:<]+: )?<[^>]*>", l)]


def next_step(c, phase, runnable, review, decisions, gate=None, review_covers=False, asked=()):
    """The skill to run next, from the state of the current phase; gate is
    gate_failures of the phase once every task is implemented or verified."""
    if not c["has_spec"]:
        return "design" if design_undecided(os.path.join(c["dir"], "design.md")) else "specify"
    if not c["has_tasks"] or not c["phases"]:
        return "sequence"
    if phase is None:
        return "land"
    num, st = phase["num"], [t["status"] for t in phase["tasks"]]
    blockers = {s[len("blocked ("):-1] for s in st if s.startswith("blocked")}
    acted_no = {r for r, d in decisions.items() if d.get("Acted", "").startswith("no")}
    held = {t["id"] for t in phase["tasks"] if t["status"] in ("pending", "implemented")} & held_tasks(decisions)
    if blockers & acted_no or held:
        return "answer decisions, then build"
    spent = sorted(r for r in blockers if (c["records"] or {}).get(r, ("",))[0] == "attempt")
    if spent:
        return f"owner decides a new approach or a stronger tier ({', '.join(spent)}), then build"
    if runnable:
        # A landed phase waits on its pull request until record.md says it merged.
        landed = [p["num"] for p in c["spec_phases"] if p["landed"] and p["num"] < num]
        if landed and all(s == "pending" for s in st) and not c.get("prs", {}).get(max(landed), {}).get("merged"):
            return f"confirm phase {max(landed)} is merged (land {max(landed)}), then build {num}"
        return "build"
    replay_only = bool(gate) and all(kind == "replay" for kind, _ in gate)
    if all(s in ("implemented", "verified") for s in st) and "implemented" in st:
        return f"user re-check of phase {num}, then verify {num}" if replay_only else "verify"
    if all(s == "verified" for s in st):
        if gate:
            return f"user re-check of phase {num}, then verify {num}" if replay_only else f"verify {num}"
        if set(asked) & set(decisions):
            return f"answer decisions, then inspect {num}"
        if review not in ("clean", "fixed") or not review_covers:
            return "inspect"
        hold = f"blocked landing of phase {num}"
        if any(hold in decisions[r].get("Acted", "") for r in acted_no):
            return "answer decisions, then build"
        return "land"
    return "build"


def render_handoff(c, date, head):
    """The generated part of one change's handoff.md (everything above Notes)."""
    rel, d = c["rel"], c["dir"]
    details = record_details(os.path.join(d, "record.md"))
    records = c["records"] or {}
    landed = {p["num"]: p["landed"] for p in c["spec_phases"] if p["landed"]}
    phase = next((p for p in c["phases"] if p["num"] not in landed), None)
    status = {t["id"]: t["status"] for p in c["phases"] for t in p["tasks"]}
    decisions = {r: details.get(r, {}) for r, ks in records.items() if ks == ("decision", "pending")}
    assumptions = {r: details.get(r, {}) for r, ks in records.items() if ks == ("assumption", "open")}

    lines = [f"# Handoff: {c['name']}",
             "Generated by the progress script from this change's files; edit only under a final `## Notes` heading.",
             f"- Date: {date}"]
    if head:
        lines.append(f"- HEAD: {head}")
    lines += [f"- Baseline: {c['header'].get('Baseline', 'none')}",
              f"- Goal: {details[None] or 'none'}"]

    runnable, review, tasks, gate, covers, asked = [], None, [], None, False, ()
    if phase is None:
        lines.append("- Current phase: " + ("none, every phase landed" if c["phases"] else "none"))
    else:
        num, tasks = phase["num"], phase["tasks"]
        root = os.path.dirname(os.path.dirname(os.path.dirname(d)))
        review_path = os.path.join(d, "review", f"phase-{num}.md")
        review = first_match(review_path, r"^Outcome: (clean|fixed|open)\b")
        reviewed_head = first_match(review_path, r"^Reviewed head: (\S+)")
        covers = bool(reviewed_head) and git_ok(root, "diff", "--quiet", reviewed_head, "HEAD", "--", ".", ":(exclude)specs")
        asked = re.findall(r"\| asked \((R\d+)\)", read_text(review_path))
        verified_head = first_match(os.path.join(d, "verification", f"phase-{num}.md"), r"^Verified head: (\S+)")
        verified = all(t["status"] == "verified" for t in tasks)
        if all(t["status"] in ("implemented", "verified") for t in tasks):
            gate = gate_failures(root, c, num)
        state = "reviewed" if verified and review in ("clean", "fixed") else "verified" if verified else "in progress"
        lines.append(f"- Current phase: {num} ({phase['title']}), {state} "
                     f"| Verified head: {verified_head or 'none'} | Review: {review or 'none'}")
        for t in tasks:
            deps = t["fields"].get("Depends", ("none",))[0]
            deps = [] if deps == "none" else id_list(deps)
            if t["status"] == "pending" and t["id"] not in held_tasks(decisions) and all(status.get(i) in ("implemented", "verified") for i in deps):
                runnable.append(t)
    for p in c["phases"]:
        n, i, v, b = counts(p["tasks"])
        mark = f" (landed {landed[p['num']]})" if p["num"] in landed else ""
        lines.append(f"- Phase {p['num']}{mark}: {n} tasks, {v} verified, {i} implemented, "
                     f"{n - i - v - b} pending, {b} blocked")

    def items(entries):
        return "; ".join(entries) or "none"

    for label, prefix in (("Verified", "verified"), ("Implemented", "implemented"),
                          ("Pending", "pending"), ("Blocked", "blocked")):
        lines.append(f"- {label}: " + items(
            f"{t['id']} {t['title']}" + (t["status"][len("blocked"):] if prefix == "blocked" else "")
            for t in tasks if t["status"].startswith(prefix)))

    def acted(entry):
        word = entry.get("Acted", "").split(",")[0].strip()
        return word if word in ("yes", "no") else "not set"

    lines.append("- Pending decisions: " + items(
        f"{r} (Acted: {acted(e)}) {shorten(e.get('Found', ''))}".rstrip() for r, e in decisions.items()))
    lines.append("- Open assumptions: " + items(
        f"{r} {shorten(e.get('Assumed', ''))}".rstrip() for r, e in assumptions.items()))
    lines.append("- Runnable: " + items(f"{t['id']} {t['title']}" for t in runnable))
    lines.append(f"- Next step: {next_step(c, phase, runnable, review, decisions, gate, covers, asked)}")

    reads = [f"{rel}/{f}" for f in ("spec.md", "tasks.md", "record.md") if os.path.exists(os.path.join(d, f))]
    if phase is not None:
        reads += [f"{rel}/{f}" for f in (f"verification/phase-{phase['num']}.md", f"review/phase-{phase['num']}.md")
                  if os.path.exists(os.path.join(d, f))]
    for t in runnable:
        reads += [f for f in id_list(t["fields"].get("Files", ("",))[0]) if f not in reads]
    lines.append("- Read first: " + ", ".join(reads))
    return "\n".join(lines) + "\n"


def with_notes(generated, old):
    """generated plus the hand-written Notes section of old, kept verbatim."""
    lines = old.splitlines(keepends=True)
    start = next((i for i, l in enumerate(lines) if l.rstrip("\n") == NOTES), None)
    return generated if start is None else generated + "\n" + "".join(lines[start:])


def stable(text):
    """text without the lines that must not make a handoff.md stale."""
    lines = text.splitlines()
    notes = lines.index(NOTES) if NOTES in lines else len(lines)
    return [l for n, l in enumerate(lines) if n >= notes or not l.startswith(VOLATILE)]


def read_text(path):
    return open(path, encoding="utf-8").read() if os.path.exists(path) else ""


# ---- mode, hashes, re-recording, drift ------------------------------------

def read_mode(root):
    """'local' when specs/README.md has the line 'Mode: local' above the
    progress block, otherwise 'tracked' (specs-readme.md)."""
    for line in read_text(os.path.join(root, "specs", "README.md")).splitlines():
        if line.strip() == BEGIN:
            break
        m = MODE_RE.match(line)
        if m:
            return m[1]
    return "tracked"


def hashes(root, c, num):
    """Lines 'phase <N> <spec hash>' for each Detail phase (or phase num) and
    'verification.md <hash or none>'."""
    rel_spec = f"{c['rel']}/spec.md"
    nums = [p["num"] for p in c["spec_phases"] if num is None or p["num"] == num]
    out = [f"phase {n} {spec_hash(root, rel_spec, n)}" for n in nums]
    return out + [f"verification.md {file_hash(os.path.join(root, 'specs', 'verification.md')) or 'none'}"]


def rev_list(root, rev_range):
    r = git_run(root, "rev-list", "--reverse", "--no-merges", rev_range)
    return r.stdout.split() if r and r.returncode == 0 else None


def rerecord(root, name, old_head):
    """Rewrite the Commits: entries of tasks.md after a fold of the commits
    between the merge base of old_head and HEAD. An entry still in HEAD's
    history stays; one whose patch-id a new commit has moves to it; the rest
    (commits a fixup was folded into) pair in order with the new commits no
    old commit explains. Returns (messages, ok); writes only when ok."""
    path = os.path.join(root, "specs", "changes", name, "tasks.md")
    base = git_run(root, "merge-base", old_head, "HEAD")
    if not os.path.exists(path) or not base or base.returncode != 0:
        return [f"rerecord: no tasks.md for {name}, or {old_head} shares no history with HEAD"], False
    base = base.stdout.strip()
    old, new = rev_list(root, f"{base}..{old_head}"), rev_list(root, f"{base}..HEAD")
    if old is None or new is None:
        return [f"rerecord: cannot list commits after {base[:7]}"], False
    old_pids = {v: k for k, v in patch_ids(root, f"{base}..{old_head}").items()}
    new_pids = patch_ids(root, f"{base}..HEAD")
    lines = read_lines(path)
    fields = [(n, commit_entries(m[1])) for n, m in ((n, COMMITS_RE.match(l)) for n, l in enumerate(lines)) if m]
    moved, targets, used = {}, [], set()
    for _, entries in fields:
        for sha, pid in entries:
            if sha in new:
                used.add(sha)
            elif pid in new_pids:
                moved[sha] = (new_pids[pid], pid)
                used.add(new_pids[pid])
            elif sha in old:
                targets.append(sha)
    explained = set(new_pids.get(old_pids.get(o), "") for o in old)
    fresh = [n for n in new if n not in used and n not in explained]
    targets = sorted(set(targets), key=old.index)
    if len(targets) != len(fresh):
        return [f"rerecord: {len(targets)} recorded commits were folded but {len(fresh)} new commits are unexplained; "
                "record the Commits: entries by hand"], False
    pid_of = {sha: pid for pid, sha in new_pids.items()}
    for o, n in zip(targets, fresh):
        moved[o] = (n, pid_of.get(n, ""))
    msgs = []
    for n, entries in fields:
        text = "; ".join(f"{moved.get(s, (s, p))[0]} {moved.get(s, (s, p))[1]}" for s, p in entries)
        if entries and text != "; ".join(f"{s} {p}" for s, p in entries):
            lines[n] = re.sub(r"Commits:.*$", f"Commits: {text}", lines[n])
            msgs.append(f"rerecord: tasks.md:{n + 1}: Commits: {text}")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return msgs or ["rerecord: nothing to change"], True


def coverage_rows(root):
    """[(domain, file, state, code paths, confirmed)] from the Coverage table;
    a row with only three cells has no code paths and is not confirmed."""
    rows, inside = [], False
    for line in read_text(os.path.join(root, "specs", "README.md")).splitlines():
        if line.startswith("## "):
            inside = line.strip() == "## Coverage"
            continue
        if line.strip() == BEGIN:
            break
        cells = [x.strip() for x in line.strip().strip("|").split("|")] if inside and line.startswith("|") else []
        if len(cells) < 3 or cells[0] == "Domain" or set(cells[0]) <= set("-: "):
            continue
        cells += [""] * (5 - len(cells))
        paths = [x.strip().strip("`").lstrip("/") for x in cells[3].split(",") if x.strip().strip("`").lstrip("/")]
        rows.append((cells[0], cells[1], cells[2], paths, cells[4]))
    return rows


def flow_commits(root):
    """(shas, patch-ids) the flow made: every Commits: entry of an active or
    archived change, and the code patch of every pull request record.md names."""
    shas, pids = set(), set()
    for top in ("changes", "archive"):
        d = os.path.join(root, "specs", top)
        for e in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            for line in read_text(os.path.join(d, e, "tasks.md")).splitlines():
                m = COMMITS_RE.match(line)
                for sha, pid in commit_entries(m[1]) if m else []:
                    shas.add(sha)
                    pids.add(pid)
            for pr in pull_requests(os.path.join(d, e, "record.md")).values():
                pids.update(x for x in (pr["patch"],) if x)
                shas.update(x for x in (pr["merged"],) if x)
    return shas, pids


def code_patch_id(root, sha):
    """Patch-id of a commit's change outside specs/, or None when it has none."""
    show = git_run(root, "show", "--format=", sha, "--", ".", ":(exclude)specs")
    if not show or show.returncode != 0 or not show.stdout.strip():
        return None
    r = subprocess.run(["git", "-C", root, "patch-id", "--stable"], input=show.stdout, capture_output=True, text=True)
    return r.stdout.split()[0] if r.stdout.split() else None


def drift(root, domain):
    """Report lines and an exit status for --drift."""
    rows = [r for r in coverage_rows(root) if domain in (None, r[0])]
    if domain and not rows:
        return [f"drift: no Coverage row named {domain} in specs/README.md"], 1
    if not git_ok(root, "rev-parse", "--git-dir"):
        return ["drift: not a git repository"], 1
    shas, pids = flow_commits(root)
    out = []
    for name, _, _, paths, confirmed in rows:
        if not paths:
            out.append(f"{name}: no code paths recorded in its Coverage row")
            continue
        if not confirmed or confirmed == "not confirmed":
            out.append(f"{name}: never confirmed; read {', '.join(paths)} before trusting its spec text")
            continue
        if not git_ok(root, "cat-file", "-e", f"{confirmed}^{{commit}}"):
            out.append(f"{name}: confirmed commit {confirmed} is not in this repository")
            continue
        log = git_run(root, "log", "--no-merges", "--date=short", "--format=%H%x09%ad%x09%an%x09%s",
                      f"{confirmed}..HEAD", "--", *paths)
        found = []
        for line in log.stdout.splitlines() if log and log.returncode == 0 else []:
            sha, date, author, subject = (line.split("\t", 3) + ["", "", ""])[:4]
            if sha in shas or code_patch_id(root, sha) in pids:
                continue
            found.append(f"  {sha[:7]} {date} {author}: {subject}")
        out.append(f"{name}: {len(found)} commits outside the flow since {confirmed[:7]}" if found
                   else f"{name}: no commits outside the flow since {confirmed[:7]}")
        out += found
    return out, 0


def main():
    ap = argparse.ArgumentParser(description="Regenerate the progress block in specs/README.md and every handoff.md.")
    ap.add_argument("--root", default=".")
    ap.add_argument("--check", action="store_true", help="write nothing; exit 1 if stale or invalid")
    ap.add_argument("--gate", metavar="CHANGE", help="write nothing; check the verification gate of one phase")
    ap.add_argument("--phase", type=int, help="the phase --gate checks, or the one --hashes prints")
    ap.add_argument("--hashes", metavar="CHANGE", help="print the spec hash of each phase and of verification.md")
    ap.add_argument("--rerecord", metavar="CHANGE", help="rewrite Commits: entries after a history fold")
    ap.add_argument("--from", dest="old_head", metavar="OLD_HEAD", help="the head before the fold (--rerecord)")
    ap.add_argument("--drift", nargs="?", const="", metavar="DOMAIN",
                    help="list commits outside the flow since each Coverage row was confirmed")
    ap.add_argument("--mode", action="store_true", help="print tracked or local")
    args = ap.parse_args()
    if args.mode:
        print(read_mode(args.root))
        return 0
    if args.drift is not None:
        lines, rc = drift(args.root, args.drift or None)
        print("\n".join(lines), file=sys.stderr if rc else sys.stdout)
        return rc
    if args.rerecord:
        if not args.old_head:
            ap.error("--rerecord needs --from")
        msgs, ok = rerecord(args.root, args.rerecord, args.old_head)
        print("\n".join(msgs), file=sys.stdout if ok else sys.stderr)
        return 0 if ok else 1
    if args.hashes:
        if not os.path.isdir(os.path.join(args.root, "specs", "changes", args.hashes)):
            print(f"hashes: no change folder specs/changes/{args.hashes}", file=sys.stderr)
            return 1
        print("\n".join(hashes(args.root, validate_change(args.root, args.hashes), args.phase)))
        return 0
    if args.gate:
        if args.phase is None:
            ap.error("--gate needs --phase")
        if not os.path.isdir(os.path.join(args.root, "specs", "changes", args.gate)):
            print(f"gate: no change folder specs/changes/{args.gate}", file=sys.stderr)
            return 1
        c = validate_change(args.root, args.gate)
        fails = c["errors"] + [msg for _, msg in gate_failures(args.root, c, args.phase)]
        for f in fails:
            print(f"gate: {f}", file=sys.stderr)
        if not fails:
            print(f"gate holds: {args.gate} phase {args.phase}")
        return 1 if fails else 0

    changes_dir = os.path.join(args.root, "specs", "changes")
    names = sorted(e for e in os.listdir(changes_dir) if os.path.isdir(os.path.join(changes_dir, e))) \
        if os.path.isdir(changes_dir) else []
    changes = [validate_change(args.root, name) for name in names]
    errors = [e for c in changes for e in c["errors"]]
    for e in errors:
        print(e, file=sys.stderr)
    if errors:
        return 1

    readme = os.path.join(args.root, "specs", "README.md")
    old = read_text(readme)
    block = render_block(changes)
    b, e = old.find(BEGIN), old.find(END)
    if b >= 0 and e > b:
        new = old[:b] + block + old[e + len(END):]
    elif b < 0 and e < 0:
        new = (old.rstrip("\n") + "\n" if old.strip() else "") + block + "\n"
    else:
        print("specs/README.md: progress markers are unpaired", file=sys.stderr)
        return 1

    # (path, new text, stale?) for every file this script owns.
    outputs = [(readme, new, new != old, "progress block is stale")]
    date, head = today(), git_head(args.root)
    for c in changes:
        path = os.path.join(c["dir"], "handoff.md")
        old_handoff = read_text(path)
        text = with_notes(render_handoff(c, date, head), old_handoff)
        outputs.append((path, text, stable(text) != stable(old_handoff), "is stale"))

    stale = [(p, t, msg) for p, t, s, msg in outputs if s]
    for path, text, msg in stale:
        rel = os.path.relpath(path, args.root)
        if args.check:
            print(f"{rel}: {msg}; run progress.py", file=sys.stderr)
            continue
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"{rel}: " + ("progress block updated" if path == readme else "regenerated"))
    return 1 if args.check and stale else 0


if __name__ == "__main__":
    sys.exit(main())
