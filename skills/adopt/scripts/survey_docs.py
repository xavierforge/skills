#!/usr/bin/env python3
"""Survey the documents a project tracks, and every reference to them.

Usage: survey_docs.py [--root DIR]               list tracked documents
       survey_docs.py [--root DIR] [--unit DIR ...] DOC [DOC ...]
                                                  list references to DOCs

Reads only files git tracks (git ls-files); untracked and ignored files are
never opened. Without DOC it prints each tracked documentation file (Markdown,
MDX, reStructuredText, AsciiDoc, Org, Gherkin, plain text; changelogs and
licences left out; a YAML or JSON file only when its top-level key is openapi,
swagger or asyncapi) with its line count and first heading, for a reader to sort
into spec documents and the rest. A PDF or Word file, and a listed file that is
binary, over MAX_BYTES or not UTF-8, is printed with its path and the reason
instead of a line count. With DOC paths (from the repository root) it prints one line per
reference found in any tracked text file:

  <file>:<line>: <kind> <DOC> | <the line, shortened>

kind is one of
  link     a Markdown or HTML link whose target resolves to DOC
  include  code, a script or a build file that reads DOC's content (a
           compile-time include, an open or read call, a shell source line,
           a docs build entry)
  path     DOC's path anywhere else (prose, a comment, a config value)
  name     DOC's bare file name, without a path that resolves to it
and ends with "(moves together)" when the referencing file is itself one of
the DOCs: a relative link between documents that move together keeps working
as long as their relative paths are kept. A bare name several DOCs share is
one line, "<file>:<line>: name <file name> (<n> documents) | ..."; a bare
token that resolves to a tracked file next to the referencing one names that
file only, never other DOCs with the same name.

Then it decides which DOCs can move without breaking anything that updating
references outside them cannot fix, and prints:

  <file>:<lines>: folder <dir>/ (<n> documents) | <first such line>
      a file that is not a document names a folder holding DOCs, as the folder
      itself or a glob under it (docs/adr/, "docs/**"): a path filter, a
      lint scope, a site or a tool that finds documents by folder. To keep
      the noise bounded, only path-like tokens count (the folder followed by
      nothing, "/" or a glob over documents, and holding a "/"; a glob over
      another file type such as "*.rs", or a variable, does not), document files and
      comment lines are not searched, and one line is printed per file and
      folder, with every line number.
  moves <DOC>
  stays <DOC> | <reason>[; <reason>]
      one line per DOC, or "<dir>/: <file name>, ..." for DOCs of one folder
      with the same verdict, or "<dir>/ (<n> documents, all under it)" when
      every DOC under a folder shares it. A reason is "include <file:line>"
      (something reads its content), "used by <file:line>[,<line>...]" (a
      link or path in a file that is not a document, outside a comment line),
      "folder <dir>/ named in <n> files" (the folder lines above), "<n> links
      to files outside the documents (<line>: <target>, ...)" (relative links
      to tracked files or folders that are not DOCs: a moved document is never
      edited, so the move would break them; a link with a scheme, an anchor
      alone or a leading "/" does not count), or "<n> links to documents that
      stay", or for a unit "unit <dir>/ stays with <DOC>" or "unit <dir>/
      holds <document>, which does not move". A unit (--unit DIR, repeatable:
      a live process's folder, one change folder, a numbered series of
      records with its template) moves or stays whole: one DOC that stays
      keeps every DOC under it, a document under it that is not a DOC keeps
      it all, and a unit that moves takes its other tracked files along, so a
      link to one of them does not break. Leaving one DOC in place can break another's link, so the
      verdicts are computed to a fixed point: the DOCs marked moves can all
      move together.
  summary: <n> documents, <m> may move, <k> stay; <l> links from them to files outside the documents

A tracked file over MAX_BYTES is not searched and is named on stderr. Exit 0,
or 1 outside a git repository, for a DOC git does not track, or for a unit
holding no tracked file.
"""
import argparse
import json
import os
import re
import subprocess
import sys

DOC_EXT = (".md", ".markdown", ".mdx", ".rst", ".adoc", ".txt", ".org", ".feature")
API_EXT = (".yaml", ".yml", ".json")
API_KEYS = ("openapi", "swagger", "asyncapi")
API_KEY_RE = re.compile(r"^[\"']?(openapi|swagger|asyncapi)[\"']?[ \t]*:", re.M)
BINARY_EXT = (".pdf", ".docx", ".doc", ".odt")
SKIP_NAMES = re.compile(r"^(CHANGELOG|CHANGES|HISTORY|LICENSE|LICENCE|COPYING|NOTICE)(\.|$)", re.I)
PATH_CHARS = r"[A-Za-z0-9_./-]"
READ_RE = re.compile(r"include_str!|include_bytes!|include!|read_to_string|read_text|readFile|"
                     r"\bopen\(|fs\.read|\bcat\s|\bload\(|@import|\{%\s*include|--8<--|"
                     r"\.\. include::|\binclude::|\bembed\b|//go:embed", re.I)
SHELL_SOURCE_RE = re.compile(r"^\s*source\s")
LINK_RE = re.compile(r"\[([^\]\n]*)\]\(\s*<?([^)\s>]*)")
REF_LINK_RE = re.compile(r"^\s{0,3}\[[^\]\n]+\]:\s*<?([^\s>]+)")
HTML_LINK_RE = re.compile(r"\b(?:href|src)=[\"']([^\"']+)[\"']")
SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
COMMENT_RE = re.compile(r"^\s*(#|//|/\*|\*|--|;|<!--|%|rem\s|REM\s)")
GLOB_CHARS = set("*?[{")
MAX_BYTES = 2_000_000


def tracked(root):
    r = subprocess.run(["git", "-C", root, "ls-files", "-z"], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    return [p for p in r.stdout.split("\0") if p]


def load(root, rel, whole=False):
    """(text, None) for a file read as text, else (None, why it is not read).
    whole reads past MAX_BYTES, to judge a file's content."""
    try:
        with open(os.path.join(root, rel), "rb") as f:
            raw = f.read() if whole else f.read(MAX_BYTES + 1)
    except OSError:
        return None, "unreadable"
    if b"\0" in raw[:8000]:
        return None, "binary"
    if len(raw) > MAX_BYTES and not whole:
        return None, f"over {MAX_BYTES} bytes"
    try:
        return raw.decode("utf-8"), None
    except UnicodeDecodeError:
        return None, "not UTF-8"


def api_kind(rel, text):
    """The API description format a YAML or JSON file declares at its top level, or None."""
    if rel.lower().endswith(".json"):
        try:
            data = json.loads(text)
        except ValueError:
            return None
        keys = data if isinstance(data, dict) else {}
        return next((k for k in API_KEYS if k in keys), None)
    m = API_KEY_RE.search(text)
    return m.group(1) if m else None


def list_docs(root, files):
    out = []
    for rel in files:
        low = rel.lower()
        if SKIP_NAMES.match(os.path.basename(rel)):
            continue
        if low.endswith(BINARY_EXT):
            out.append(f"{rel} | not read: binary")
            continue
        if low.endswith(API_EXT):
            text, _ = load(root, rel, whole=True)
            kind = api_kind(rel, text) if text is not None else None
            if kind is None:
                continue
            lines = text.splitlines()
            if os.path.getsize(os.path.join(root, rel)) > MAX_BYTES:
                out.append(f"{rel} | not read: over {MAX_BYTES} bytes")
                continue
            out.append(f"{rel} | {len(lines)} lines | API description ({kind})")
        elif low.endswith(DOC_EXT):
            text, why = load(root, rel)
            if text is None:
                out.append(f"{rel} | not read: {why}")
                continue
            lines = text.splitlines()
            title = next((l.strip() for l in lines if l.startswith("#") or l.startswith("=")), "")
            out.append(f"{rel} | {len(lines)} lines | {title[:80]}")
    return out


def resolves(token, src, doc):
    """True when token, written in file src, names the repository path doc."""
    token = token.split("#")[0].split("?")[0]
    if not token:
        return False
    if token.startswith("/"):
        return os.path.normpath(token.lstrip("/")) == doc
    rel = os.path.normpath(os.path.join(os.path.dirname(src), token))
    return rel == doc or os.path.normpath(token) == doc


def classify(line, token):
    ref = REF_LINK_RE.match(line)
    if ref and ref.group(1) == token:
        return "link"
    if re.search(r"\]\(\s*<?" + re.escape(token), line) or re.search(r"href=[\"']" + re.escape(token), line) \
            or re.search(r"<" + re.escape(token) + r">", line):
        return "link"
    if READ_RE.search(line) or SHELL_SOURCE_RE.match(line):
        return "include"
    return "path" if "/" in token else "name"


def is_doc_file(rel):
    """A prose document by extension; a CMake list is code despite .txt."""
    return rel.lower().endswith(DOC_EXT) and os.path.basename(rel) != "CMakeLists.txt"


def references(root, files, docs):
    """[(file, line, kind, doc, shown)] for every reference to a DOC. A bare
    token that resolves to a tracked file names that file, not other DOCs
    sharing its name."""
    out = []
    tracked_set = set(files)
    names = {d: os.path.basename(d) for d in docs}
    for rel in files:
        text, why = load(root, rel)
        if why and why.startswith("over"):
            print(f"survey: {rel} is over {MAX_BYTES} bytes, not searched", file=sys.stderr)
        if text is None:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            for doc, name in names.items():
                if rel == doc or name not in line:
                    continue
                labels = [m.span(1) for m in LINK_RE.finditer(line) if resolves(m.group(2), rel, doc)]
                for m in re.finditer(PATH_CHARS + "*" + re.escape(name) + r"(?![A-Za-z0-9_-])", line):
                    token = m.group(0)
                    start = m.start()
                    if any(a <= start < b for a, b in labels):
                        continue
                    if start and re.match(PATH_CHARS, line[start - 1]):
                        continue
                    if resolves(token, rel, doc):
                        kind = classify(line, token)
                    elif "/" in token or os.path.normpath(os.path.join(os.path.dirname(rel), token)) in tracked_set:
                        continue
                    else:
                        kind = "name"
                    entry = (rel, n, kind, doc, line)
                    if entry not in out:
                        out.append(entry)
    return out


def short(line):
    shown = line.strip()
    return shown if len(shown) <= 120 else shown[:117] + "..."


def reference_lines(refs, docs):
    """One line per reference; bare names several DOCs share on one line are one."""
    shared = {}
    for rel, n, kind, doc, _ in refs:
        if kind == "name":
            shared.setdefault((rel, n, os.path.basename(doc)), []).append(doc)
    out, seen = [], set()
    for rel, n, kind, doc, line in refs:
        key = (rel, n, os.path.basename(doc))
        if kind == "name" and len(shared[key]) > 1:
            if key not in seen:
                seen.add(key)
                out.append(f"{rel}:{n}: name {key[2]} ({len(shared[key])} documents) | {short(line)}")
            continue
        together = " (moves together)" if rel in docs else ""
        out.append(f"{rel}:{n}: {kind} {doc}{together} | {short(line)}")
    return out


def link_targets(text):
    """[(line, target)] of every relative link in a document."""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        found = [m.group(2) for m in LINK_RE.finditer(line)] + [m.group(1) for m in HTML_LINK_RE.finditer(line)]
        m = REF_LINK_RE.match(line)
        found += [m.group(1)] if m else []
        for t in found:
            path = t.split("#")[0].split("?")[0]
            if path and not path.startswith("/") and not SCHEME_RE.match(path):
                out.append((n, t, path))
    return out


def folder_mentions(root, files, docs):
    """{(file, folder): [line numbers, first line]} for every non-comment line of
    a non-document file that names a folder holding DOCs, or a glob under it."""
    folders = set()
    for d in docs:
        parent = os.path.dirname(d)
        while parent:
            folders.add(parent)
            parent = os.path.dirname(parent)
    found = {}
    if not folders:
        return found
    pattern = re.compile(r"(?:\./)?(" + "|".join(re.escape(f) for f in sorted(folders, key=len, reverse=True))
                         + r")(?=$|[^A-Za-z0-9_.-])(/[^\s\"'`),;]*)?")
    for rel in files:
        if is_doc_file(rel) or rel in docs:
            continue
        text, _ = load(root, rel)
        if text is None:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            if COMMENT_RE.match(line):
                continue
            for m in pattern.finditer(line):
                start, folder, rest = m.start(), m.group(1), m.group(2) or ""
                before = line[:start]
                if before and re.match(PATH_CHARS, before[-1]) and \
                        not (before.endswith("/") and re.search(r"(\$\{?\w+\}?|[)}])/$", before)):
                    continue
                if rest not in ("", "/") and not is_glob_under(rest):
                    continue
                if "/" not in folder + rest:
                    continue
                entry = found.setdefault((rel, folder), [[], line])
                if n not in entry[0]:
                    entry[0].append(n)
    return found


def is_glob_under(rest):
    """True when rest, what follows a folder in a token, is a glob over
    documents ("/**", "/*.md"), not a further path, a variable or a glob over
    another file type ("/*.rs")."""
    segments = rest.split("/")[1:]
    if not segments or "$" in rest or not set(segments[0]) & GLOB_CHARS:
        return False
    ext = os.path.splitext(segments[-1])[1].lower()
    return not ext or set(ext) & GLOB_CHARS or ext in DOC_EXT


def count(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def stable_set(root, files, docs, refs, mentions, units=()):
    """(documents that may move, {document that stays: [reasons]}, links out)."""
    tracked_set = set(files)
    used, includes, folders = {d: {} for d in docs}, {d: [] for d in docs}, {d: [] for d in docs}
    for rel, n, kind, doc, line in refs:
        if kind == "include":
            includes[doc].append(f"{rel}:{n}")
        elif kind in ("link", "path") and not is_doc_file(rel) and rel not in docs and not COMMENT_RE.match(line):
            used[doc].setdefault(rel, []).append(str(n))
    for d in docs:
        for (rel, folder) in sorted(mentions):
            if d.startswith(folder + "/") and folder not in folders[d]:
                folders[d].append(folder)
    targets = {}
    for d in docs:
        text, _ = load(root, d)
        targets[d] = []
        for n, t, path in link_targets(text) if text is not None else []:
            target = os.path.normpath(os.path.join(os.path.dirname(d), path))
            if target == d or target.startswith(".."):
                continue
            inside = [f for f in tracked_set if f == target or f.startswith(target + "/")]
            if inside:
                targets[d].append((n, t, inside))

    unit_of = {d: next((u for u in units if d.startswith(u + "/")), None) for d in docs}
    held = {}
    for u in units:
        other = [f for f in files if f.startswith(u + "/") and is_doc_file(f) and f not in docs]
        if other:
            held[u] = other[0]

    def moving_files(moving):
        """The DOCs that move plus every file of a unit that moves whole."""
        out = set(moving)
        for u in units:
            if any(unit_of[d] == u for d in moving):
                out.update(f for f in files if f.startswith(u + "/"))
        return out

    def broken(d, moving, outside_only):
        here = moving_files(moving)
        return [(n, t) for n, t, inside in targets[d]
                if any(f not in here for f in inside)
                and (not outside_only or any(f not in docs and f not in here for f in inside))]

    unit_reason = {}
    moving = {d for d in docs if not (used[d] or includes[d] or folders[d]) and unit_of[d] not in held}
    while True:
        leaving = {d for d in moving if broken(d, moving, False)}
        for u in units:
            members = [d for d in docs if unit_of[d] == u]
            out = [d for d in members if d not in moving or d in leaving]
            if out:
                for d in members:
                    if d in moving and d not in leaving:
                        leaving.add(d)
                        unit_reason[d] = out[0]
        if not leaving:
            break
        moving -= leaving
    every = set(docs)

    def shown(links):
        return ", ".join(f"{n}: {t}" for n, t in links[:3]) + (", ..." if len(links) > 3 else "")

    reasons, outside_total = {}, 0
    for d in docs:
        out = broken(d, every, True)
        outside_total += len(out)
        if d in moving:
            continue
        rs = [f"unit {unit_of[d]}/ holds {held[unit_of[d]]}, which does not move"] if unit_of[d] in held else []
        rs += [f"unit {unit_of[d]}/ stays with {unit_reason[d]}"] if d in unit_reason else []
        rs += [f"include {x}" for x in includes[d]]
        rs += [f"used by {rel}:{','.join(lines)}" for rel, lines in used[d].items()]
        rs += [f"folder {f}/ named in {count(len({r for r, x in mentions if x == f}), 'file')}" for f in folders[d]]
        if out:
            rs.append(f"{count(len(out), 'link')} to files outside the documents ({shown(out)})")
        inner = [x for x in broken(d, moving | {d}, False) if x not in out]
        if inner and not rs:
            rs.append(f"{count(len(inner), 'link')} to documents that stay ({shown(inner)})")
        elif inner:
            rs.append(f"{count(len(inner), 'link')} to documents that stay")
        reasons[d] = rs
    return moving, reasons, outside_total


def grouped(docs, verdict):
    """Lines '<verb> ...' for {doc: key}: a folder whose documents all share one
    key is one line; the rest one line per parent folder and key."""
    keys = {}
    for d in docs:
        parent = os.path.dirname(d)
        while parent:
            keys.setdefault(parent, set()).add(verdict[d])
            parent = os.path.dirname(parent)
    counts = {f: sum(1 for d in docs if d.startswith(f + "/")) for f in keys}
    out, done = [], set()
    for d in docs:
        if d in done:
            continue
        top, parent = None, os.path.dirname(d)
        while parent:
            if len(keys[parent]) == 1 and counts[parent] > 1:
                top = parent
            parent = os.path.dirname(parent)
        if top:
            group = [x for x in docs if x.startswith(top + "/")]
            out.append(f"{top}/ ({len(group)} documents, all under it)")
        else:
            parent = os.path.dirname(d)
            group = [x for x in docs if x not in done and os.path.dirname(x) == parent and verdict[x] == verdict[d]
                     and not any(len(keys[p]) == 1 and counts[p] > 1 for p in ancestors(x))]
            names = ", ".join(os.path.basename(x) for x in group)
            out.append(group[0] if len(group) == 1 else f"{parent + '/' if parent else './'}: {names}")
        out[-1] = (out[-1], verdict[d])
        done.update(group)
    return out


def ancestors(d):
    parent = os.path.dirname(d)
    while parent:
        yield parent
        parent = os.path.dirname(parent)


def decision_lines(root, files, docs, refs, units=()):
    out = []
    mentions = folder_mentions(root, files, docs)
    for (rel, folder), (lines, first) in sorted(mentions.items()):
        count = sum(1 for d in docs if d.startswith(folder + "/"))
        out.append(f"{rel}:{','.join(map(str, lines))}: folder {folder}/ ({count} documents) | {short(first)}")
    moving, reasons, outside = stable_set(root, files, docs, refs, mentions, units)
    verdict = {d: "moves" if d in moving else "stays: " + "; ".join(reasons[d]) for d in docs}
    for where, key in grouped(sorted(docs), verdict):
        verb, _, why = key.partition(": ")
        out.append(f"{verb} {where}" + (f" | {why}" if why else ""))
    out.append(f"summary: {len(docs)} documents, {len(moving)} may move, {len(reasons)} stay; "
               f"{outside} links from them to files outside the documents")
    return out


def main():
    ap = argparse.ArgumentParser(description="List tracked documents, or every reference to some of them.")
    ap.add_argument("--root", default=".")
    ap.add_argument("--unit", action="append", default=[], metavar="DIR",
                    help="a folder whose documents move or stay together (repeatable)")
    ap.add_argument("docs", nargs="*")
    args = ap.parse_args()
    files = tracked(args.root)
    if files is None:
        print("survey: not a git repository", file=sys.stderr)
        return 1
    if not args.docs:
        print("\n".join(list_docs(args.root, files)))
        return 0
    docs = [os.path.normpath(d) for d in args.docs]
    missing = [d for d in docs if d not in files]
    for d in missing:
        print(f"survey: {d} is not tracked by git", file=sys.stderr)
    if missing:
        return 1
    units = [os.path.normpath(u).rstrip("/") for u in args.unit]
    bad = [u for u in units if not any(f.startswith(u + "/") for f in files)]
    for u in bad:
        print(f"survey: unit {u}/ holds no tracked file", file=sys.stderr)
    if bad:
        return 1
    refs = references(args.root, files, docs)
    print("\n".join(reference_lines(refs, docs) + decision_lines(args.root, files, docs, refs, units)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
