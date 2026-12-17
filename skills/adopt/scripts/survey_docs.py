#!/usr/bin/env python3
"""Survey the documents a project tracks, and every reference to them.

Usage: survey_docs.py [--root DIR]               list tracked documents
       survey_docs.py [--root DIR] DOC [DOC ...]  list references to DOCs

Reads only files git tracks (git ls-files); untracked and ignored files are
never opened. Without DOC it prints each tracked documentation file (Markdown,
reStructuredText, AsciiDoc, plain text; changelogs and licences left out) with
its line count and first heading, for a reader to sort into spec documents and
the rest. With DOC paths (from the repository root) it prints one line per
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
as long as their relative paths are kept. Exit 0, or 1 outside a git
repository or for a DOC git does not track.
"""
import argparse
import os
import re
import subprocess
import sys

DOC_EXT = (".md", ".markdown", ".rst", ".adoc", ".txt")
SKIP_NAMES = re.compile(r"^(CHANGELOG|CHANGES|HISTORY|LICENSE|LICENCE|COPYING|NOTICE)(\.|$)", re.I)
PATH_CHARS = r"[A-Za-z0-9_./-]"
READ_RE = re.compile(r"include_str!|include_bytes!|include!|read_to_string|read_text|readFile|"
                     r"\bopen\(|fs\.read|\bcat\s|\bload\(|@import|\{%\s*include|--8<--|"
                     r"\.\. include::|\binclude::|\bembed\b|//go:embed", re.I)
SHELL_SOURCE_RE = re.compile(r"^\s*source\s")
LINK_RE = re.compile(r"\[([^\]\n]*)\]\(\s*<?([^)\s>]*)")
MAX_BYTES = 2_000_000


def tracked(root):
    r = subprocess.run(["git", "-C", root, "ls-files", "-z"], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    return [p for p in r.stdout.split("\0") if p]


def read(root, rel):
    path = os.path.join(root, rel)
    try:
        if not os.path.isfile(path) or os.path.getsize(path) > MAX_BYTES:
            return None
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return None


def list_docs(root, files):
    out = []
    for rel in files:
        base = os.path.basename(rel)
        if not rel.lower().endswith(DOC_EXT) or SKIP_NAMES.match(base):
            continue
        text = read(root, rel)
        if text is None:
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
    if re.search(r"\]\(\s*<?" + re.escape(token), line) or re.search(r"href=[\"']" + re.escape(token), line) \
            or re.search(r"<" + re.escape(token) + r">", line):
        return "link"
    if READ_RE.search(line) or SHELL_SOURCE_RE.match(line):
        return "include"
    return "path" if "/" in token else "name"


def references(root, files, docs):
    out = []
    names = {d: os.path.basename(d) for d in docs}
    for rel in files:
        text = read(root, rel)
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
                    elif "/" in token:
                        continue
                    else:
                        kind = "name"
                    together = " (moves together)" if rel in docs else ""
                    shown = line.strip()
                    shown = shown if len(shown) <= 120 else shown[:117] + "..."
                    entry = f"{rel}:{n}: {kind} {doc}{together} | {shown}"
                    if entry not in out:
                        out.append(entry)
    return out


def main():
    ap = argparse.ArgumentParser(description="List tracked documents, or every reference to some of them.")
    ap.add_argument("--root", default=".")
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
    print("\n".join(references(args.root, files, docs)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
