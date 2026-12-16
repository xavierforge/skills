#!/usr/bin/env python3
"""Regenerate the progress block of specs/README.md and every active change's
handoff.md from specs/changes/*.

Usage: progress.py [--root DIR] [--check]

Validates every change first (validate_change: tasks.md against the tasks
contract, spec.md's Detail section, and the two against each other); any
problem is printed to stderr as file:line and nothing is written (exit 1).
--check writes nothing and exits 1 when the block or a handoff.md is stale or
a change is invalid; the Date and HEAD lines of handoff.md never make it
stale. The date written is SPECS_DATE (YYYY-MM-DD) when set, otherwise today.
The next step reads `verify <N>` when code outside specs/ changed since the
phase's Verified head (git diff; skipped when git or the sha is unavailable).
The parsers and the validator here are shared with merge.py.
"""
import argparse
import datetime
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
FIELDS = ("Behavior", "Depends", "Covers", "Files", "Status", "Evidence")
RECORD_RE = re.compile(r"^### (R\d+) \| (\w+) \| (\w+)\s*$")
DETAIL_PHASE_RE = re.compile(r"^### Phase (\d+)(?: \(landed (\d{4}-\d{2}-\d{2})\))?\s*$")
BLOCK_RE = re.compile(r"^#### (\S+) \| (Add|Replace|Remove) \| (.+?)\s*$")
SPEC_ID_RE = re.compile(r"^### ([EV]\d+)\b")
INV_RE = re.compile(r"^- (INV-\d+) \((existing|new)\b")
ENTRY_FIELD_RE = re.compile(r"^- (\w+):\s*(.*)$")
OUTCOME_ROW_RE = re.compile(r"^\| Outcome \|(.*)\|\s*$")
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
         "header": {}, "phases": [], "unassigned": [], "spec_phases": [], "errors": []}
    tasks_path, spec_path = os.path.join(d, "tasks.md"), os.path.join(d, "spec.md")
    c["has_tasks"], c["has_spec"] = os.path.exists(tasks_path), os.path.exists(spec_path)
    if c["has_tasks"]:
        c["header"], c["phases"], errs = parse_tasks(tasks_path, f"{rel}/tasks.md", c["records"])
        c["errors"] += errs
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


def code_changed_since(root, sha):
    """True when code outside specs/ differs between sha and HEAD, False when it
    does not, None when git or the sha is unavailable."""
    try:
        r = subprocess.run(["git", "-C", root, "diff", "--quiet", sha, "HEAD", "--", ".", ":(exclude)specs"],
                           capture_output=True, text=True)
    except OSError:
        return None
    return {0: False, 1: True}.get(r.returncode)


def next_step(c, phase, runnable, review, decisions, stale=False):
    """The skill to run next, from the state of the current phase."""
    if not c["has_spec"]:
        return "spec"
    if not c["has_tasks"] or not c["phases"]:
        return "plan"
    if phase is None:
        return "land"
    st = [t["status"] for t in phase["tasks"]]
    acted_no = {r for r, d in decisions.items() if d.get("Acted", "").startswith("no")}
    if {s[len("blocked ("):-1] for s in st if s.startswith("blocked")} & acted_no:
        return "answer decisions, then build"
    if runnable:
        # A landed phase may still wait on its pull request; files cannot tell merged from unmerged.
        landed = [p["num"] for p in c["spec_phases"] if p["landed"] and p["num"] < phase["num"]]
        if landed and all(s == "pending" for s in st):
            return f"confirm phase {max(landed)} is merged (land {max(landed)}), then build {phase['num']}"
        return "build"
    if all(s in ("implemented", "verified") for s in st) and "implemented" in st:
        return "verify"
    if all(s == "verified" for s in st):
        if stale:
            return f"verify {phase['num']}"
        if review not in ("clean", "fixed"):
            return "review"
        hold = f"blocked landing of phase {phase['num']}"
        if any(hold in decisions[r].get("Acted", "") for r in acted_no):
            return "answer decisions, then land"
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

    runnable, review, tasks, stale = [], None, [], False
    if phase is None:
        lines.append("- Current phase: " + ("none, every phase landed" if c["phases"] else "none"))
    else:
        num, tasks = phase["num"], phase["tasks"]
        review = first_match(os.path.join(d, "review", f"phase-{num}.md"), r"^Outcome: (clean|fixed|open)\b")
        verified_head = first_match(os.path.join(d, "verification", f"phase-{num}.md"), r"^Verified head: (\S+)")
        if verified_head:
            root = os.path.dirname(os.path.dirname(os.path.dirname(d)))
            stale = code_changed_since(root, verified_head) is True
        verified = all(t["status"] == "verified" for t in tasks)
        state = "reviewed" if verified and review in ("clean", "fixed") else "verified" if verified else "in progress"
        lines.append(f"- Current phase: {num} ({phase['title']}), {state} "
                     f"| Verified head: {verified_head or 'none'} | Review: {review or 'none'}")
        for t in tasks:
            deps = t["fields"].get("Depends", ("none",))[0]
            deps = [] if deps == "none" else id_list(deps)
            if t["status"] == "pending" and all(status.get(i) in ("implemented", "verified") for i in deps):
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
    lines.append(f"- Next step: {next_step(c, phase, runnable, review, decisions, stale)}")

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


def main():
    ap = argparse.ArgumentParser(description="Regenerate the progress block in specs/README.md and every handoff.md.")
    ap.add_argument("--root", default=".")
    ap.add_argument("--check", action="store_true", help="write nothing; exit 1 if stale or invalid")
    args = ap.parse_args()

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
