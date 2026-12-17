#!/usr/bin/env python3
"""Land one phase of a change into specs/current/, or archive a finished change.

Usage:
  merge.py <change> --phase N [--root DIR] [--dry-run]
  merge.py <change> --archive [--root DIR] [--dry-run]

Every check runs before any write, so a refusal leaves the tree untouched;
the first check is the validator shared with progress.py. It works on the
files whether or not git tracks specs/: a target block's text at Baseline
comes from git when specs/ was tracked then, otherwise from the copy sequence
saved in specs/changes/<change>/baseline/current/ (local mode), and an
untracked change folder is archived with a plain move.
The date written is SPECS_DATE (YYYY-MM-DD) when set, otherwise today.
"""
import argparse
import datetime
import difflib
import os
import re
import shutil
import subprocess
import sys

from progress import read_lines, strip_blank, validate_change

TARGET_RE = re.compile(r"^current/[\w.-]+\.md$")
SOURCE_RE = re.compile(r"^Source: imported from (\S+) on ")


class Refuse(Exception):
    pass


def today():
    date = os.environ.get("SPECS_DATE") or datetime.date.today().isoformat()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
        raise Refuse(f"SPECS_DATE '{date}' is not YYYY-MM-DD")
    return date


def git(root, *args):
    return subprocess.run(["git", "-C", root, *args], capture_output=True, text=True)


def load_change(root, change):
    """Validate the change with progress.validate_change; return (header, task phases, spec phases)."""
    if not os.path.isdir(os.path.join(root, "specs", "changes", change)):
        raise Refuse(f"no change folder specs/changes/{change}")
    c = validate_change(root, change)
    missing = [f for f, ok in (("tasks.md", c["has_tasks"]), ("spec.md", c["has_spec"])) if not ok]
    if missing:
        raise Refuse(f"specs/changes/{change} has no {' or '.join(missing)}")
    if c["errors"]:
        raise Refuse("\n".join(c["errors"]))
    return c["header"], c["phases"], c["spec_phases"]


def find_block(lines, heading):
    """Return (start, body end, block end) of '## heading' in a current/ file, or None."""
    if f"## {heading}" not in lines:
        return None
    start = lines.index(f"## {heading}")
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    body_end = end
    while body_end > start + 1 and not lines[body_end - 1].strip():
        body_end -= 1
    return start, body_end, end


def baseline_body(root, change, baseline, target, heading):
    show = git(root, "show", f"{baseline}:./specs/{target}")
    copy = os.path.join(root, "specs", "changes", change, "baseline", target)
    if show.returncode == 0:
        lines = show.stdout.splitlines()
    elif os.path.exists(copy):
        lines = read_lines(copy)
    else:
        return None
    found = find_block(lines, heading)
    return lines[found[0] + 1:found[1]] if found else None


def extracted_unchanged(root, baseline, lines, body):
    """A block absent at Baseline was extracted from original/ by this change:
    it is unchanged while its body still appears, line for line, in a Source:
    document of its file as that stood at Baseline."""
    for line in lines[:next((i for i, ln in enumerate(lines) if ln.startswith("## ")), len(lines))]:
        m = SOURCE_RE.match(line)
        show = git(root, "show", f"{baseline}:./{m[1]}") if m else None
        if show is None or show.returncode != 0:
            continue
        src = show.stdout.splitlines()
        if any(src[i:i + len(body)] == body for i in range(len(src) - len(body) + 1)):
            return True
    return False


def land_phase(root, change, num, dry_run):
    header, phases, spec_phases = load_change(root, change)
    tasks = next((p["tasks"] for p in phases if p["num"] == num), None)
    if not tasks:
        raise Refuse(f"tasks.md has no tasks in Phase {num}")
    unverified = [f"{t['id']} ({t['status']})" for t in tasks if t["status"] != "verified"]
    if unverified:
        raise Refuse(f"Phase {num} has unverified tasks: {', '.join(unverified)}")
    phase = next((p for p in spec_phases if p["num"] == num), None)
    if phase is None:
        raise Refuse(f"spec.md has no '### Phase {num}' under Detail")
    if phase["landed"]:
        raise Refuse(f"Phase {num} already landed on {phase['landed']}")

    # What this change landed earlier, per (target, heading); None after a Remove.
    landed_text = {}
    for p in spec_phases:
        if p["landed"]:
            for b in p["blocks"]:
                key = (b["target"], b["heading"])
                landed_text[key] = None if b["op"] == "Remove" else b["text"] + [f"Since: {change}"]

    if any(b["op"] != "Add" for b in phase["blocks"]) and \
            git(root, "rev-parse", "--verify", "--quiet", header["Baseline"] + "^{commit}").returncode != 0:
        raise Refuse(f"Baseline {header['Baseline']} is not a commit in this repository")

    files, errors = {}, []
    for b in phase["blocks"]:
        name = f"'{b['target']} | {b['op']} | {b['heading']}'"
        if not TARGET_RE.match(b["target"]):
            errors.append(f"{name}: target must be current/<domain>.md")
            continue
        path = os.path.join(root, "specs", b["target"])
        if path not in files:
            if os.path.exists(path):
                files[path] = read_lines(path)
            else:
                stem = os.path.basename(path)[:-3].replace("-", " ").replace("_", " ")
                files[path] = [f"# {stem[:1].upper()}{stem[1:]}"]
        lines = files[path]
        found = find_block(lines, b["heading"])
        new_body = b["text"] + [f"Since: {change}"]
        if b["op"] == "Add":
            if found:
                errors.append(f"{name}: heading already exists in {b['target']}")
                continue
            files[path] = strip_blank(lines) + [f"## {b['heading']}"] + new_body
            continue
        if not found:
            errors.append(f"{name}: heading not found in {b['target']}")
            continue
        start, body_end, end = found
        current = lines[start + 1:body_end]
        base = baseline_body(root, change, header["Baseline"], b["target"], b["heading"])
        if current != base and current != landed_text.get((b["target"], b["heading"])) and \
                not (base is None and extracted_unchanged(root, header["Baseline"], lines, current)):
            errors.append(f"{name}: block differs from its text at Baseline {header['Baseline'][:12]} "
                          "and from what this change landed there (another change touched it)")
            continue
        if b["op"] == "Replace":
            files[path] = lines[:start + 1] + new_body + lines[body_end:]
        else:
            files[path] = lines[:start] + lines[end:]
    if errors:
        raise Refuse("\n".join(errors))

    spec_path = os.path.join(root, "specs", "changes", change, "spec.md")
    spec = read_lines(spec_path)
    spec[phase["line"] - 1] = f"### Phase {num} (landed {today()})"
    files[spec_path] = spec
    write_all(root, files, dry_run)


def archive(root, change, dry_run):
    _, phases, spec_phases = load_change(root, change)
    unverified = [f"{t['id']} ({t['status']})" for p in phases for t in p["tasks"] if t["status"] != "verified"]
    if unverified:
        raise Refuse(f"unverified tasks: {', '.join(unverified)}")
    open_phases = [str(p["num"]) for p in spec_phases if not p["landed"]]
    if open_phases:
        raise Refuse(f"spec phases not landed: {', '.join(open_phases)}")

    src = os.path.join(root, "specs", "changes", change)
    dst = os.path.join(root, "specs", "archive", f"{today()}-{change}")
    if os.path.exists(dst):
        raise Refuse(f"{os.path.relpath(dst, root)} already exists")

    files = {}
    design = os.path.join(src, "design.md")
    lasting, inside = [], False
    for line in read_lines(design) if os.path.exists(design) else []:
        if line.startswith("## "):
            inside = line.strip() == "## Lasting decisions"
        elif inside:
            lasting.append(line)
    lasting = strip_blank(lasting)
    if lasting:
        path = os.path.join(root, "specs", "current", "decisions.md")
        old = read_lines(path) if os.path.exists(path) else ["# Decisions"]
        files[path] = strip_blank(old) + [f"## {change}"] + lasting

    ls = git(root, "ls-files", "--", os.path.relpath(src, root))
    in_git = ls.returncode == 0 and bool(ls.stdout.strip())
    print(f"move {os.path.relpath(src, root)} -> {os.path.relpath(dst, root)}" + (" (git mv)" if in_git else ""))
    if not dry_run:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if in_git:
            mv = git(root, "mv", os.path.relpath(src, root), os.path.relpath(dst, root))
            if mv.returncode != 0:
                raise Refuse(f"git mv failed: {mv.stderr.strip()}")
        else:
            shutil.move(src, dst)
    write_all(root, files, dry_run)


def write_all(root, files, dry_run):
    for path, lines in files.items():
        rel = os.path.relpath(path, root)
        old = read_lines(path) if os.path.exists(path) else []
        if dry_run:
            sys.stdout.writelines(l + "\n" for l in difflib.unified_diff(old, lines, rel, rel, lineterm=""))
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        print(f"wrote {rel}")


def main():
    ap = argparse.ArgumentParser(description="Land a phase of a change, or archive the change.")
    ap.add_argument("change")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--phase", type=int)
    mode.add_argument("--archive", action="store_true")
    ap.add_argument("--root", default=".")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    try:
        if args.archive:
            archive(args.root, args.change, args.dry_run)
        else:
            land_phase(args.root, args.change, args.phase, args.dry_run)
    except (Refuse, OSError) as e:
        for line in str(e).splitlines():
            print(f"merge: {line}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
