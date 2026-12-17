#!/usr/bin/env python3
"""Survey the documents a project tracks, and every reference to them.

Usage: survey_docs.py [--root DIR]               list tracked documents
       survey_docs.py [--root DIR] DOC [DOC ...]  list references to DOCs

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
as long as their relative paths are kept. A tracked file over MAX_BYTES is not
searched and is named on stderr. Exit 0, or 1 outside a git repository or for
a DOC git does not track.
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
