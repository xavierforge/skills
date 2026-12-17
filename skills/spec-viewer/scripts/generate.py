#!/usr/bin/env python3
"""Assemble a self-contained HTML review page for one OpenSpec change, or
for a whole specs/ tree (the development-flow layout: README.md, current/,
changes/, archive/; detected automatically, see find_specs_root).

Reads the fixed OpenSpec file set from a change directory (proposal.md,
design.md, specs/**/*.md, tasks.md), converts a small Markdown subset to
HTML, and writes a single standalone page: navigable sections, highlighted
requirements and Given/When/Then scenarios, and rendered tasks.md checkbox
state. python3 stdlib only, deterministic, no external requests.

A per-section side gloss slot is reserved. When a gloss JSON file is present
(default <change>/gloss.zh-TW.json, or --gloss PATH), its entries, keyed by
section id, are embedded beside the matching sections as an additive reading
aid. The English normative text is never altered or replaced.

When --quiz PATH points at a quiz JSON file, a Quiz tab is appended after the
last document tab. The tab's HTML and JS are fixed in this template; the JSON
supplies only question data (see load_quiz for the schema). Omitting --quiz
leaves the page exactly as it was before this feature existed.

Usage:
    generate.py <change_dir> [--out PATH] [--gloss PATH] [--quiz PATH]

Section ids (needed to author a gloss file) are printed to stdout on every
run, so the flow is: run once, read the ids, write the gloss JSON, run again.
"""

import argparse
import base64
import hashlib
import html
import importlib.util
import json
import os
import random
import re
import sys
from pathlib import Path


# --------------------------------------------------------------------------
# Inline Markdown: **bold** and `code` over HTML-escaped text.
# --------------------------------------------------------------------------

def render_inline(text):
    escaped = html.escape(text, quote=False)
    codes = []

    def stash(m):
        codes.append(m.group(1))
        return "\x00%d\x00" % (len(codes) - 1)

    escaped = re.sub(r"`([^`]+)`", stash, escaped)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"\x00(\d+)\x00",
                     lambda m: "<code>%s</code>" % codes[int(m.group(1))],
                     escaped)
    return escaped


# --------------------------------------------------------------------------
# Block parser: headings, paragraphs, and (nested, checkbox-aware) lists.
# --------------------------------------------------------------------------

_LIST_RE = re.compile(r"^(\s*)([-*])\s+(\[([ xX])\]\s+)?(.*)$")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")


def _is_table(line):
    return line.strip().startswith("|")


def parse_blocks(md, extended=False):
    # extended (specs/ layout only): pipe tables, line breaks kept inside a
    # paragraph, and a heading or table ends a list. The OpenSpec layout keeps
    # the original behaviour byte for byte.
    lines = md.replace("\r\n", "\n").split("\n")
    blocks = []
    i, n = 0, len(lines)
    while i < n:
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue
        if stripped.startswith("```") or stripped.startswith("~~~"):
            fence = stripped[:3]
            code, i = [], i + 1
            while i < n and not lines[i].strip().startswith(fence):
                code.append(lines[i])
                i += 1
            i += 1  # consume the closing fence (harmless if absent at EOF)
            blocks.append(("code", "\n".join(code)))
            continue
        h = _HEADING_RE.match(line)
        if h:
            blocks.append(("heading", len(h.group(1)), h.group(2).strip()))
            i += 1
            continue
        if extended and _is_table(line):
            rows = []
            while i < n and _is_table(lines[i]):
                rows.append(lines[i].strip())
                i += 1
            blocks.append(("table", rows))
            continue
        if _LIST_RE.match(line):
            items = []
            while i < n:
                cur = lines[i]
                if not cur.strip():
                    i += 1
                    break  # a blank line ends the list
                m = _LIST_RE.match(cur)
                if m:
                    indent = len(m.group(1))
                    chk = None if m.group(3) is None else (m.group(4).lower() == "x")
                    items.append([indent, chk, m.group(5).strip()])
                    i += 1
                elif extended and (_HEADING_RE.match(cur) or _is_table(cur)):
                    break
                elif items:
                    items[-1][2] += " " + cur.strip()  # wrapped continuation
                    i += 1
                else:
                    break
            blocks.append(("list", items))
            continue
        para = []
        while i < n and lines[i].strip() and not _HEADING_RE.match(lines[i]) \
                and not _LIST_RE.match(lines[i]) \
                and not (extended and (_is_table(lines[i]) or lines[i].strip()[:3] in ("```", "~~~"))):
            para.append(lines[i].strip())
            i += 1
        blocks.append(("lines", para) if extended else ("para", " ".join(para)))
    return blocks


# --------------------------------------------------------------------------
# List rendering: build an indent tree, then emit proper nested <ul>/<li>.
# --------------------------------------------------------------------------

_GWT_RE = re.compile(r"^\*\*(GIVEN|WHEN|THEN|AND)\*\*\s*(.*)$", re.I)


def _build_tree(items):
    root = {"children": []}
    stack = [(-1, root)]
    for indent, chk, text in items:
        node = {"chk": chk, "text": text, "children": []}
        while len(stack) > 1 and indent <= stack[-1][0]:
            stack.pop()
        stack[-1][1]["children"].append(node)
        stack.append((indent, node))
    return root["children"]


def _render_item_body(chk, text):
    body, pill = text, ""
    m = _GWT_RE.match(text)
    if m:
        kw = m.group(1).upper()
        pill = '<span class="gwt gwt-%s">%s</span> ' % (kw.lower(), kw)
        body = m.group(2)
    inner = pill + render_inline(body)
    if chk is None:
        return inner
    state = "done" if chk else "todo"
    mark = "✔" if chk else ""
    return ('<span class="chk chk-%s" aria-hidden="true">%s</span>'
            '<span class="chk-text">%s</span>') % (state, mark, inner)


def _render_tree(nodes):
    out = ["<ul>"]
    for node in nodes:
        cls = ""
        if node["chk"] is not None:
            cls = ' class="task %s"' % ("done" if node["chk"] else "todo")
        out.append("<li%s>" % cls)
        out.append(_render_item_body(node["chk"], node["text"]))
        if node["children"]:
            out.append(_render_tree(node["children"]))
        out.append("</li>")
    out.append("</ul>")
    return "".join(out)


def render_block(block):
    if block[0] == "para":
        return "<p>%s</p>" % render_inline(block[1])
    if block[0] == "list":
        return _render_tree(_build_tree(block[1]))
    if block[0] == "code":
        return "<pre><code>%s</code></pre>" % html.escape(block[1], quote=False)
    if block[0] == "lines":
        return "<p>%s</p>" % "<br>".join(render_inline(ln) for ln in block[1])
    if block[0] == "table":
        return render_table(block[1])
    return ""


_TABLE_SEP_RE = re.compile(r"^\|?\s*:?-{3,}")


def _cells(row):
    row = row.strip()
    if row.startswith("|"):
        row = row[1:]
    if row.endswith("|"):
        row = row[:-1]
    return [c.strip() for c in row.split("|")]


def render_table(rows):
    head = None
    if len(rows) > 1 and _TABLE_SEP_RE.match(rows[1]):
        head, rows = rows[0], rows[2:]
    out = ['<table class="md-table">']
    if head is not None:
        out.append("<thead><tr>%s</tr></thead>"
                   % "".join("<th>%s</th>" % render_inline(c) for c in _cells(head)))
    out.append("<tbody>")
    for r in rows:
        out.append("<tr>%s</tr>" % "".join("<td>%s</td>" % render_inline(c) for c in _cells(r)))
    out.append("</tbody></table>")
    return "".join(out)


# --------------------------------------------------------------------------
# Section assembly: each heading starts a section that carries a stable id
# and a reserved gloss aside.
# --------------------------------------------------------------------------

def slugify(text):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s or "section"


def unique_id(registry, base):
    cand, k = base, 2
    while cand in registry:
        cand, k = "%s-%d" % (base, k), k + 1
    registry.add(cand)
    return cand


def _split_sections(md, extended=False):
    blocks = parse_blocks(md, extended)
    sections, cur = [], None
    for b in blocks:
        if b[0] == "heading":
            cur = {"level": b[1], "title": b[2], "blocks": []}
            sections.append(cur)
        else:
            if cur is None:
                cur = {"level": 0, "title": None, "blocks": []}
                sections.append(cur)
            cur["blocks"].append(b)
    return sections


def render_document(prefix, title, md, gloss, registry, nav, index,
                    extra_after_title="", active=True, diff_href=None):
    sections = _split_sections(md)
    nav.append({"id": prefix, "title": title, "level": 0})
    out = ['<div class="doc" id="%s"%s>' % (prefix, "" if active else " hidden")]
    out.append('<h1 class="doc-title">%s</h1>' % html.escape(title))
    if extra_after_title:
        out.append(extra_after_title)

    for sec in sections:
        _render_section(prefix, sec, gloss, registry, nav, index, out, diff_href)
    out.append("</div>")
    return "\n".join(out)


def _render_section(prefix, sec, gloss, registry, nav, index, out, diff_href=None):
    title, level = sec["title"], sec["level"]
    kind, chip, display = "", None, title
    if title and title.startswith("Requirement:"):
        kind, chip, display = "requirement", "Requirement", title[len("Requirement:"):].strip()
    elif title and title.startswith("Scenario:"):
        kind, chip, display = "scenario", "Scenario", title[len("Scenario:"):].strip()

    base = "%s--%s" % (prefix, slugify(title) if title else "intro")
    sid = unique_id(registry, base)
    index.append((sid, display or "(intro)"))
    if title and level in (2, 3):
        nav.append({"id": sid, "title": display, "level": level, "kind": kind})

    classes = "sec lvl-%d%s" % (level, (" " + kind) if kind else "")
    out.append('<section id="%s" class="%s">' % (sid, classes))
    out.append('<div class="sec-main">')
    if title:
        hl = min(max(level, 2), 4)
        chip_html = '<span class="chip chip-%s">%s</span> ' % (kind, chip) if chip else ""
        # The vibe-diff twin gives its intent-map entries ids equal to these
        # section ids, so a requirement can deep-link into the diff page.
        link_html = ""
        if kind == "requirement" and diff_href:
            link_html = ('<a class="diff-link" href="%s#%s">diff ↗</a>'
                         % (html.escape(diff_href), sid))
        out.append('<h%d class="sec-h">%s%s%s</h%d>'
                   % (hl, chip_html, render_inline(display), link_html, hl))
    for b in sec["blocks"]:
        out.append(render_block(b))
    out.append("</div>")

    out.append(gloss_aside(gloss, sid))
    out.append("</section>")


def gloss_aside(gloss, sid):
    g = gloss.get(sid)
    if isinstance(g, str) and g.strip():
        paras = "".join("<p>%s</p>" % render_inline(ln)
                        for ln in g.split("\n") if ln.strip())
        return ('<aside class="sec-gloss has-gloss">'
                '<span class="gloss-label">譯</span>%s</aside>' % paras)
    return '<aside class="sec-gloss"></aside>'


def render_spec_group(group_id, title, specs, gloss, registry, nav, index,
                      active=True, diff_href=None):
    # specs: [(spec_prefix, spec_title, md_text), ...], used when a change
    # has more than one spec delta file. Each spec keeps its own section-id
    # prefix (so section ids, and any /vibe-diff links into them, are
    # unchanged by grouping), but all of them share one tab and one
    # nav-group, group_id, since render_nav and the JS tab switcher both key
    # off that shared id. Each spec renders inside its own collapsed
    # <details>, default closed, so N spec files do not blow out the tab bar.
    nav.append({"id": group_id, "title": title, "level": 0})
    out = ['<div class="doc" id="%s"%s>' % (group_id, "" if active else " hidden")]
    out.append('<h1 class="doc-title">%s</h1>' % html.escape(title))
    for spec_prefix, spec_title, md in specs:
        inner = []
        for sec in _split_sections(md):
            _render_section(spec_prefix, sec, gloss, registry, nav, index, inner, diff_href)
        out.append('<details class="spec-toggle"><summary>%s</summary>'
                   '<div class="spec-toggle-body">%s</div></details>'
                   % (html.escape(spec_title), "".join(inner)))
    out.append("</div>")
    return "\n".join(out)


# --------------------------------------------------------------------------
# Tasks progress: count checkbox state across the parsed tasks blocks.
# --------------------------------------------------------------------------

def count_tasks(md):
    done = total = 0
    trees = [_build_tree(b[1]) for b in parse_blocks(md) if b[0] == "list"]
    nodes = [n for tree in trees for n in tree]
    while nodes:
        node = nodes.pop()
        if node["chk"] is not None:
            total += 1
            done += 1 if node["chk"] else 0
        nodes.extend(node["children"])
    return done, total


def progress_html(done, total):
    pct = round(100 * done / total) if total else 0
    return ('<div class="progress"><div class="progress-bar">'
            '<span style="width:%d%%"></span></div>'
            '<span class="progress-text">%d / %d tasks done (%d%%)</span></div>'
            ) % (pct, done, total, pct)


# --------------------------------------------------------------------------
# Page shell.
# --------------------------------------------------------------------------

CSS = """
:root{--bg:#fbfaf7;--fg:#23201b;--muted:#6b6459;--rule:#e4ded3;--card:#fff;
--accent:#8a5a2b;--req:#b45309;--scn:#0e7490;--code:#f0ece3;
--when:#1d4ed8;--then:#15803d;--and:#6b6459;--given:#7c3aed;
--done:#15803d;--todo:#b8b0a2;--navbg:#f4f1ea;
--wrong:#dc2626;--wrong-bg:#fbe4e4;--done-bg:#e3f3e6;}
@media (prefers-color-scheme:dark){:root{--bg:#181614;--fg:#e9e4da;
--muted:#a49b8c;--rule:#332f29;--card:#211e1b;--accent:#d9a066;--req:#f0a95a;
--scn:#4fc4dc;--code:#2a2723;--when:#7aa2f7;--then:#8bd08b;--and:#a49b8c;
--given:#c4a7f0;--done:#8bd08b;--todo:#5a5347;--navbg:#1f1c19;
--wrong:#f87171;--wrong-bg:#3a2020;--done-bg:#1f3324;}}
:root[data-theme=light]{--bg:#fbfaf7;--fg:#23201b;--muted:#6b6459;--rule:#e4ded3;
--card:#fff;--accent:#8a5a2b;--req:#b45309;--scn:#0e7490;--code:#f0ece3;
--when:#1d4ed8;--then:#15803d;--and:#6b6459;--given:#7c3aed;--done:#15803d;
--todo:#b8b0a2;--navbg:#f4f1ea;
--wrong:#dc2626;--wrong-bg:#fbe4e4;--done-bg:#e3f3e6;}
:root[data-theme=dark]{--bg:#181614;--fg:#e9e4da;--muted:#a49b8c;--rule:#332f29;
--card:#211e1b;--accent:#d9a066;--req:#f0a95a;--scn:#4fc4dc;--code:#2a2723;
--when:#7aa2f7;--then:#8bd08b;--and:#a49b8c;--given:#c4a7f0;--done:#8bd08b;
--todo:#5a5347;--navbg:#1f1c19;
--wrong:#f87171;--wrong-bg:#3a2020;--done-bg:#1f3324;}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--fg);
font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;}
code{background:var(--code);padding:.1em .35em;border-radius:4px;
font:0.85em/1.4 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;}
pre{background:var(--code);border:1px solid var(--rule);border-radius:8px;
padding:.8rem 1rem;overflow-x:auto;margin:.6rem 0;
font:0.82rem/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;}
pre code{background:none;padding:0;border-radius:0;font-size:inherit}
strong{font-weight:650}
.topbar{position:sticky;top:0;z-index:5;background:var(--navbg);
border-bottom:1px solid var(--rule);padding:.7rem 1.2rem;
display:flex;flex-wrap:wrap;gap:.6rem 1rem;align-items:baseline;}
.topbar h1{margin:0;font-size:1.05rem;font-weight:700}
.topbar .sub{color:var(--muted);font-size:.85rem}
.legend{margin-left:auto;display:flex;gap:.5rem;flex-wrap:wrap;font-size:.72rem}
[hidden]{display:none!important}
.tabs{position:sticky;top:48px;z-index:4;display:flex;gap:.15rem;
overflow-x:auto;background:var(--navbg);border-bottom:1px solid var(--rule);
padding:0 .6rem}
.tab{flex:0 0 auto;border:none;background:none;color:var(--muted);font:inherit;
font-size:.85rem;padding:.55rem .9rem;cursor:pointer;white-space:nowrap;
border-bottom:2px solid transparent}
.tab:hover{color:var(--fg)}
.tab.active{color:var(--fg);border-bottom-color:var(--accent);font-weight:650}
.layout{display:grid;grid-template-columns:250px 1fr;align-items:start}
.sidenav{position:sticky;top:97px;max-height:calc(100vh - 97px);overflow:auto;
padding:1rem .6rem 3rem;border-right:1px solid var(--rule);background:var(--navbg);
font-size:.85rem}
.sidenav a{display:block;color:var(--muted);text-decoration:none;
padding:.15rem .5rem;border-radius:5px;border-left:2px solid transparent}
.sidenav a:hover{color:var(--fg);background:var(--card)}
.sidenav a.active{color:var(--fg);border-left-color:var(--accent);font-weight:600}
.sidenav a.nav-l3{padding-left:1.3rem;font-size:.8rem}
.content{padding:1.4rem clamp(1rem,4vw,3rem);padding-bottom:80vh;max-width:1180px}
.doc-title{font-size:1.5rem;border-bottom:2px solid var(--rule);
padding-bottom:.3rem;margin:.5rem 0 1rem}
.sec{display:grid;grid-template-columns:1fr;gap:0 1.4rem;margin:0 0 .2rem;
scroll-margin-top:104px}
body.has-any-gloss .sec{grid-template-columns:minmax(0,1fr) 230px}
.sec-main{min-width:0}
.sec-h{margin:1.2rem 0 .5rem;line-height:1.3}
h2.sec-h{font-size:1.2rem}h3.sec-h{font-size:1.02rem}h4.sec-h{font-size:.92rem}
.sec.requirement{background:var(--card);border:1px solid var(--rule);
border-left:3px solid var(--req);border-radius:8px;padding:.2rem 1rem;margin:1.1rem 0}
.sec.scenario{border-left:2px solid var(--scn);padding:.1rem 0 .1rem 1rem;
margin:.7rem 0 .7rem .4rem}
.chip{display:inline-block;font-size:.62rem;font-weight:700;text-transform:uppercase;
letter-spacing:.06em;padding:.12em .5em;border-radius:20px;vertical-align:.15em}
.chip-requirement{background:var(--req);color:#fff}
.chip-scenario{background:var(--scn);color:#fff}
.gwt{display:inline-block;font-size:.66rem;font-weight:700;letter-spacing:.05em;
padding:.08em .45em;border-radius:4px;color:#fff;margin-right:.15em}
.gwt-when{background:var(--when)}.gwt-then{background:var(--then)}
.gwt-and{background:var(--and)}.gwt-given{background:var(--given)}
.content ul{margin:.4rem 0;padding-left:1.4rem}
.content li{margin:.22rem 0}
li.task{list-style:none;margin-left:-1.1rem;display:flex;gap:.5rem;align-items:baseline}
li.task .chk{flex:0 0 auto;width:1.05em;height:1.05em;border-radius:4px;
border:1.5px solid var(--todo);display:inline-flex;align-items:center;
justify-content:center;font-size:.75em;line-height:1;transform:translateY(.12em)}
li.task.done .chk{background:var(--done);border-color:var(--done);color:#fff}
li.task.done>.chk-text{color:var(--muted)}
.sec-gloss{font-size:.82rem;color:var(--muted);line-height:1.55}
body:not(.has-any-gloss) .sec-gloss{display:none}
.sec-gloss.has-gloss{border-left:2px solid var(--rule);padding-left:.9rem;
padding-top:.2rem}
.sec-gloss p{margin:.3rem 0}
.gloss-label{display:inline-block;font-size:.62rem;font-weight:700;color:#fff;
background:var(--accent);border-radius:4px;padding:.05em .4em;margin-right:.35em}
.progress{display:flex;align-items:center;gap:.7rem;margin:.2rem 0 1rem}
.progress-bar{flex:0 0 220px;height:9px;background:var(--rule);border-radius:6px;overflow:hidden}
.progress-bar span{display:block;height:100%;background:var(--done)}
.progress-text{font-size:.82rem;color:var(--muted)}
.leg{display:inline-flex;align-items:center;gap:.25em;color:var(--muted)}
.leg .sw{width:.8em;height:.8em;border-radius:3px;display:inline-block}
.topbar-diff{font-size:.8rem;color:var(--accent);text-decoration:none;
border:1px solid var(--rule);border-radius:6px;padding:.1em .55em;white-space:nowrap}
.topbar-diff:hover{background:var(--card)}
.sec-h .diff-link{font-size:.68rem;font-weight:600;color:var(--accent);
text-decoration:none;margin-left:.6em;vertical-align:.15em;opacity:.75}
.sec-h .diff-link:hover{opacity:1;text-decoration:underline}
@media (max-width:820px){.layout{grid-template-columns:1fr}
.sidenav{position:static;max-height:none;border-right:none;
border-bottom:1px solid var(--rule)}
body.has-any-gloss .sec{grid-template-columns:1fr}
body.has-any-gloss .sec-gloss.has-gloss{margin:.3rem 0 .6rem;border-left:none;
border-top:1px dashed var(--rule);padding:.5rem 0 0}}
.layout.wide{grid-template-columns:1fr}
.layout.wide .sidenav{display:none}
.layout.wide .content{max-width:760px;margin:0 auto}
.quiz-status{display:flex;align-items:center;gap:.8rem;margin:.4rem 0 1.3rem;
flex-wrap:wrap}
.quiz-gauge{display:inline-flex;align-items:center;gap:.4em;font-size:.92rem;
font-weight:700;padding:.4em 1.05em;border-radius:20px;background:var(--req);
color:#fff;transition:background .3s}
.quiz-gauge.full{background:var(--done)}
.quiz-gauge-check{margin-left:.05em}
.quiz-tab-dot{margin-left:.35em;font-size:.7em;color:var(--wrong)}
.quiz-tab-dot.full{color:var(--done);font-weight:800}
.quiz-extra{display:inline-flex;align-items:center;gap:.35em;font-size:.8rem;
color:var(--muted);padding:.28em .75em;border:1px dashed var(--rule);border-radius:20px}
.quiz-celebrate{position:fixed;left:50%;top:97px;
transform:translateX(-50%) translateY(-14px);background:var(--done);color:#fff;
padding:.6rem 1.3rem;border-radius:30px;font-weight:700;font-size:.92rem;
box-shadow:0 8px 22px rgba(0,0,0,.28);opacity:0;pointer-events:none;z-index:50}
.quiz-celebrate.show{animation:quizCelebrate 2.6s ease forwards}
@keyframes quizCelebrate{
0%{opacity:0;transform:translateX(-50%) translateY(-14px)}
15%{opacity:1;transform:translateX(-50%) translateY(0)}
82%{opacity:1;transform:translateX(-50%) translateY(0)}
100%{opacity:0;transform:translateX(-50%) translateY(-6px)}
}
.quiz-list{background:var(--card);border:1px solid var(--rule);border-radius:10px;
padding:1rem 1.2rem}
.quiz-item{margin:.9rem 0}
.quiz-item:first-child{margin-top:0}
.quiz-item[hidden]{display:none}
.quiz-item.revealing{animation:quizReveal .38s ease both}
@keyframes quizReveal{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:translateY(0)}}
.quiz-q{font-weight:650;font-size:.94rem;margin:0 0 .5rem;line-height:1.4}
.quiz-options{display:flex;flex-direction:column;gap:.4rem}
.quiz-opt{text-align:left;font:inherit;font-size:.86rem;padding:.55rem .8rem;
border-radius:8px;border:1px solid var(--rule);background:var(--card);color:var(--fg);
cursor:pointer}
.quiz-opt:hover:not(:disabled){border-color:var(--accent)}
.quiz-opt.correct{border-color:var(--done);background:var(--done-bg)}
.quiz-opt.wrong{border-color:var(--wrong);background:var(--wrong-bg)}
.quiz-opt:disabled{cursor:default;opacity:.85}
.quiz-feedback{font-size:.82rem;padding:.6rem .8rem;border-radius:7px;
margin-top:.5rem;line-height:1.5}
.quiz-feedback[hidden]{display:none}
.quiz-feedback.correct{background:var(--done-bg)}
.quiz-feedback.wrong{background:var(--wrong-bg)}
.quiz-more-wrap{display:flex;flex-direction:column;align-items:center;gap:.4rem;
margin:1.4rem 0 2rem}
.quiz-more{font:inherit;font-size:.86rem;font-weight:600;padding:.6rem 1.5rem;
border-radius:20px;border:1px solid var(--rule);background:var(--card);color:var(--fg);
cursor:pointer}
.quiz-more:hover:not(:disabled){border-color:var(--accent)}
.quiz-more:disabled{cursor:not-allowed;opacity:.75;color:var(--muted);font-weight:500}
.quiz-shown-count{font-size:.74rem;color:var(--muted)}
.quiz-reset{margin-top:.3rem;border:none;background:none;color:var(--muted);
font:inherit;font-size:.72rem;text-decoration:underline;cursor:pointer;padding:.2rem .4rem}
.quiz-reset:hover{color:var(--fg)}
.quiz-reset.armed{color:var(--wrong);font-weight:650;text-decoration:none}
.spec-toggle{border:1px solid var(--rule);border-radius:8px;margin:0 0 1rem;
background:var(--card);overflow:hidden}
.spec-toggle>summary{cursor:pointer;list-style:none;padding:.7rem 1rem;
font-weight:650;font-size:1.02rem;display:flex;align-items:center;gap:.5em}
.spec-toggle>summary::-webkit-details-marker{display:none}
.spec-toggle>summary::before{content:'▸';display:inline-block;
transition:transform .15s;color:var(--muted);font-size:.8em}
.spec-toggle[open]>summary::before{transform:rotate(90deg)}
.spec-toggle>summary:hover{background:var(--navbg)}
.spec-toggle-body{padding:.2rem 1.1rem 1rem}
"""

JS = """
(function(){
var OFFSET=112;  // header height + a little; the "current section" line
var links={};
document.querySelectorAll('.sidenav a').forEach(function(a){
links[a.getAttribute('href').slice(1)]=a;});
function show(doc){
document.querySelectorAll('.tab').forEach(function(t){
t.classList.toggle('active',t.dataset.doc===doc);});
document.querySelectorAll('.doc').forEach(function(d){d.hidden=d.id!==doc;});
document.querySelectorAll('.nav-group').forEach(function(g){
g.hidden=g.dataset.doc!==doc;});
var layout=document.querySelector('.layout');
if(layout)layout.classList.toggle('wide',doc==='quiz');
}
function setActive(id){
Object.keys(links).forEach(function(k){links[k].classList.toggle('active',k===id);});
}
function spy(){
// Only sections in the visible doc that have a ToC link (offsetParent is
// null for a display:none section, so hidden docs drop out).
var secs=[].slice.call(document.querySelectorAll('section[id]'))
.filter(function(s){return s.offsetParent!==null&&links[s.id];});
if(!secs.length)return;
var doc=document.documentElement;
if(window.innerHeight+window.scrollY>=doc.scrollHeight-4){
setActive(secs[secs.length-1].id);return;}  // at page bottom: last item wins
var cur=secs[0].id;
for(var i=0;i<secs.length;i++){
if(secs[i].getBoundingClientRect().top<=OFFSET)cur=secs[i].id;else break;}
setActive(cur);
}
document.querySelectorAll('.tab').forEach(function(t){
t.addEventListener('click',function(){show(t.dataset.doc);
window.scrollTo(0,0);spy();});});
// A sidebar link may point into a not-yet-active doc; switch to it first.
// It may also point inside a collapsed spec <details>; open that too, before
// the browser's own hash navigation tries to scroll to it.
document.querySelectorAll('.sidenav a').forEach(function(a){
a.addEventListener('click',function(){
var g=a.closest('.nav-group');if(g)show(g.dataset.doc);
var target=document.getElementById(a.getAttribute('href').slice(1));
var det=target?target.closest('details'):null;
if(det)det.open=true;});});
window.addEventListener('scroll',spy,{passive:true});
window.addEventListener('resize',spy);
spy();
})();
(function(){
// Quiz tab. Inert when the page carries no quiz data (QUIZ_B64 unset, or
// no #quiz-list element because --quiz was not passed to generate.py).
var listEl=document.getElementById('quiz-list');
var b64=(typeof QUIZ_B64!=='undefined')?QUIZ_B64:null;
if(!listEl||!b64)return;
var change=(typeof QUIZ_CHANGE!=='undefined')?QUIZ_CHANGE:'';
var PREFIX='spec-viewer-review:'+change+':';
var items;
try{
var bin=atob(b64);
var bytes=new Uint8Array(bin.length);
for(var i=0;i<bin.length;i++)bytes[i]=bin.charCodeAt(i);
items=JSON.parse(new TextDecoder('utf-8').decode(bytes));
}catch(e){
listEl.textContent='Quiz data failed to load.';
return;
}
if(!items||!items.length)return;

var FIRST=Math.min(8,items.length);
var BATCH=8;

function key(suffix){return PREFIX+suffix;}
function isSolved(id){
try{return localStorage.getItem(key('q:'+id))==='1';}
catch(e){return false;}
}
function setSolved(id){
try{localStorage.setItem(key('q:'+id),'1');}catch(e){}
}
function getShown(){
var v=0;
try{v=parseInt(localStorage.getItem(key('shown'))||'',10);}catch(e){}
if(!v||v<FIRST)v=FIRST;
return Math.min(v,items.length);
}
function setShown(n){
try{localStorage.setItem(key('shown'),String(n));}catch(e){}
}

var shown=getShown();

var gaugeEl=document.getElementById('quiz-gauge');
var gaugeN=document.getElementById('quiz-gauge-n');
var gaugeD=document.getElementById('quiz-gauge-d');
var gaugeCheckEl=document.getElementById('quiz-gauge-check');
var tabDotEl=document.getElementById('quiz-tab-dot');
var extraEl=document.getElementById('quiz-extra');
var extraN=document.getElementById('quiz-extra-n');
var extraD=document.getElementById('quiz-extra-d');
var celebrateEl=document.getElementById('quiz-celebrate');
var moreBtn=document.getElementById('quiz-more');
var shownCountEl=document.getElementById('quiz-shown-count');

gaugeD.textContent=String(FIRST);

function countUnderstanding(){
var n=0;
for(var i=0;i<FIRST;i++)if(isSolved(items[i].id))n++;
return n;
}
function countExtra(){
var n=0,d=0;
for(var i=FIRST;i<shown;i++){d++;if(isSolved(items[i].id))n++;}
return [n,d];
}

var understandingCount=countUnderstanding();

function renderGauge(prevCount){
gaugeN.textContent=String(understandingCount);
var full=FIRST>0&&understandingCount>=FIRST;
gaugeEl.classList.toggle('full',full);
if(gaugeCheckEl)gaugeCheckEl.hidden=!full;
if(tabDotEl){
tabDotEl.textContent=full?'✓':'●';
tabDotEl.classList.toggle('full',full);
}
if(full&&prevCount!==undefined&&prevCount<FIRST){
celebrateEl.classList.remove('show');
void celebrateEl.offsetWidth;  // restart the CSS animation
celebrateEl.classList.add('show');
}
}
renderGauge();

function renderExtra(){
var r=countExtra();
if(r[1]>0){
extraEl.hidden=false;
extraN.textContent=String(r[0]);
extraD.textContent=String(r[1]);
}else{
extraEl.hidden=true;
}
}
renderExtra();

function renderShownCount(){
shownCountEl.textContent='Shown '+shown+'/'+items.length;
}

function updateMoreButton(){
renderShownCount();
if(shown>=items.length){
moreBtn.disabled=true;
moreBtn.textContent='All questions shown. Ask your session to generate more for this change.';
}
}

function onAnswer(item,idx,oi,buttons,feedbackEl,itemEl){
if(itemEl.classList.contains('solved'))return;
buttons.forEach(function(b){b.classList.remove('wrong');});
if(oi===item.correct){
buttons.forEach(function(b,i){
b.disabled=true;
if(i===oi)b.classList.add('correct');
});
feedbackEl.hidden=false;
feedbackEl.className='quiz-feedback correct';
feedbackEl.textContent=item.cite;
itemEl.classList.add('solved');
setSolved(item.id);
if(idx<FIRST){
var prev=understandingCount;
understandingCount=countUnderstanding();
renderGauge(prev);
}
renderExtra();
}else{
buttons[oi].classList.add('wrong');
feedbackEl.hidden=false;
feedbackEl.className='quiz-feedback wrong';
feedbackEl.textContent=(item.why&&item.why[oi])||'Not quite, try again.';
}
}

function buildItem(item,idx){
var el=document.createElement('div');
el.className='quiz-item';
el.id='qz-'+item.id;
el.dataset.id=String(item.id);
if(idx>=shown)el.hidden=true;

var qEl=document.createElement('div');
qEl.className='quiz-q';
qEl.textContent=(idx+1)+'. '+item.q;
el.appendChild(qEl);

var optsEl=document.createElement('div');
optsEl.className='quiz-options';
var feedbackEl=document.createElement('div');
feedbackEl.className='quiz-feedback';
feedbackEl.hidden=true;

var solved=isSolved(item.id);
var buttons=[];
item.options.forEach(function(opt,oi){
var b=document.createElement('button');
b.type='button';
b.className='quiz-opt';
b.textContent=opt;
b.disabled=solved;
if(solved&&oi===item.correct)b.classList.add('correct');
b.addEventListener('click',function(){onAnswer(item,idx,oi,buttons,feedbackEl,el);});
buttons.push(b);
optsEl.appendChild(b);
});
el.appendChild(optsEl);

if(solved){
feedbackEl.hidden=false;
feedbackEl.className='quiz-feedback correct';
feedbackEl.textContent=item.cite;
el.classList.add('solved');
}
el.appendChild(feedbackEl);
return el;
}

items.forEach(function(item,idx){listEl.appendChild(buildItem(item,idx));});
updateMoreButton();

moreBtn.addEventListener('click',function(){
var newShown=Math.min(shown+BATCH,items.length);
var kids=listEl.children;
for(var i=shown;i<newShown;i++){
var node=kids[i];
if(node){
node.hidden=false;
node.classList.add('revealing');
(function(n){setTimeout(function(){n.classList.remove('revealing');},450);})(node);
}
}
shown=newShown;
setShown(shown);
renderExtra();
updateMoreButton();
});

var resetBtn=document.getElementById('quiz-reset');
if(resetBtn){
var resetArmed=false,resetTimer=null;
resetBtn.addEventListener('click',function(){
if(!resetArmed){
resetArmed=true;
resetBtn.textContent='Sure? Reset';
resetBtn.classList.add('armed');
resetTimer=setTimeout(function(){
resetArmed=false;
resetBtn.textContent='Reset answers';
resetBtn.classList.remove('armed');
},4000);
return;
}
clearTimeout(resetTimer);
try{
var toRemove=[];
for(var i=0;i<localStorage.length;i++){
var k=localStorage.key(i);
if(k&&k.indexOf(PREFIX)===0)toRemove.push(k);
}
toRemove.forEach(function(k){localStorage.removeItem(k);});
}catch(e){}
location.reload();
});
}
})();
"""

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>__CSS__</style>
</head>
<body class="__BODYCLASS__">
<div class="topbar">
<h1>__HEADING__</h1>
<span class="sub">__SUB__</span>
__DIFFLINK__
__QUIZTOPBAR__
<div class="legend">
__LEGEND__
</div>
</div>
__TABS__
<div class="layout">
<nav class="sidenav">__NAV__</nav>
<main class="content">__BODY__</main>
</div>
__QUIZINIT__
<script>__JS__</script>
</body>
</html>
"""


OPENSPEC_SUB = "OpenSpec change review"
OPENSPEC_LEGEND = """<span class="leg"><span class="chip chip-requirement">Req</span></span>
<span class="leg"><span class="chip chip-scenario">Scn</span></span>
<span class="leg"><span class="gwt gwt-when">WHEN</span></span>
<span class="leg"><span class="gwt gwt-then">THEN</span></span>
<span class="leg"><span class="sw" style="background:var(--done)"></span>done</span>
<span class="leg"><span class="sw" style="border:1.5px solid var(--todo)"></span>todo</span>"""


def render_tabs(tab_items):
    # tab_items: [(prefix, title), ...], real docs plus the optional trailing
    # Quiz tab; the first entry is always the initially active one. The Quiz
    # tab carries an extra status dot, kept in sync with the topbar gauge by
    # the fixed JS (red until 8/8, then a green check).
    out = ['<div class="tabs" role="tablist">']
    for i, (prefix, title) in enumerate(tab_items):
        cls = "tab active" if i == 0 else "tab"
        dot = ('<span class="quiz-tab-dot" id="quiz-tab-dot" aria-hidden="true">●</span>'
               if prefix == "quiz" else "")
        out.append('<button class="%s" data-doc="%s">%s%s</button>'
                   % (cls, prefix, html.escape(title), dot))
    out.append("</div>")
    return "".join(out)


def render_nav(nav):
    # Group the section links per document; only the active doc's group is
    # shown, and the tab bar switches between groups. A group with no section
    # links (a doc that is all intro prose) still renders, so its tab has a
    # matching, if empty, side panel.
    out, open_group, first = [], False, True
    for e in nav:
        if e["level"] == 0:
            if open_group:
                out.append("</div>")
            out.append('<div class="nav-group" data-doc="%s"%s>'
                       % (e["id"], "" if first else " hidden"))
            open_group, first = True, False
        else:
            out.append('<a class="nav-l%d" href="#%s">%s</a>'
                       % (e["level"], e["id"], render_inline(e["title"])))
    if open_group:
        out.append("</div>")
    return "\n".join(out)


# --------------------------------------------------------------------------
# Quiz tab (optional, --quiz PATH): a JSON question bank, always the last
# tab. All interactive behavior lives in the fixed JS above; this side only
# validates the JSON and emits the static shell plus the base64 data blob it
# reads at runtime. No question text is ever rendered server-side.
# --------------------------------------------------------------------------

def load_quiz(path):
    p = Path(path)
    if not p.is_file():
        print("error: quiz file not found: %s" % p, file=sys.stderr)
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8-sig"))
    except (ValueError, OSError) as exc:
        print("error: could not read quiz %s: %s" % (p, exc), file=sys.stderr)
        return None
    if not isinstance(data, list) or not data:
        print("error: quiz %s must be a non-empty JSON array" % p, file=sys.stderr)
        return None

    required = ("id", "q", "options", "correct", "why", "cite")
    seen_ids = set()
    for i, item in enumerate(data):
        if not isinstance(item, dict) or not all(k in item for k in required):
            print("error: quiz item %d missing one of %s" % (i, required), file=sys.stderr)
            return None
        opts = item["options"]
        if not isinstance(opts, list) or not (3 <= len(opts) <= 4) \
                or not all(isinstance(o, str) for o in opts):
            print("error: quiz item %d 'options' must be 3-4 strings" % i, file=sys.stderr)
            return None
        why = item["why"]
        if not isinstance(why, list) or len(why) != len(opts):
            print("error: quiz item %d 'why' must have one entry per option" % i,
                  file=sys.stderr)
            return None
        correct = item["correct"]
        if not isinstance(correct, int) or isinstance(correct, bool) \
                or not (0 <= correct < len(opts)):
            print("error: quiz item %d 'correct' must be a valid option index" % i,
                  file=sys.stderr)
            return None
        qid = item["id"]
        if not isinstance(qid, str) or not qid:
            print("error: quiz item %d 'id' must be a non-empty string" % i, file=sys.stderr)
            return None
        if qid in seen_ids:
            print("error: duplicate quiz id: %s" % qid, file=sys.stderr)
            return None
        seen_ids.add(qid)
    return data


def _shuffle_seed(qid):
    # sha256, not the builtin hash(), so the seed is stable across processes
    # and platforms (Python randomizes str hashing per process by default).
    digest = hashlib.sha256(qid.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big")


def shuffle_options(items):
    # Quiz authors tend to write the correct option first far more often
    # than chance alone would explain, letting a reader guess by position
    # instead of reading. Each question's options are permuted with a seed
    # derived from its own id, so the same id always yields the same order
    # (stable across re-renders) while different ids yield different orders.
    # Only presentation order changes; correct and why are carried along so
    # they still point at the right option, and the JSON on disk is untouched.
    shuffled = []
    for item in items:
        order = list(range(len(item["options"])))
        random.Random(_shuffle_seed(item["id"])).shuffle(order)
        new_item = dict(item)
        new_item["options"] = [item["options"][i] for i in order]
        new_item["why"] = [item["why"][i] for i in order]
        new_item["correct"] = order.index(item["correct"])
        shuffled.append(new_item)
    return shuffled


QUIZ_SHELL = """<div class="doc" id="quiz" hidden>
<h1 class="doc-title">Quiz</h1>
<div class="quiz-status">
<span class="quiz-extra" id="quiz-extra" hidden>Extra <span id="quiz-extra-n">0</span>/<span id="quiz-extra-d">0</span></span>
</div>
<div class="quiz-list" id="quiz-list"></div>
<div class="quiz-more-wrap">
<button type="button" class="quiz-more" id="quiz-more">Ask me more</button>
<span class="quiz-shown-count" id="quiz-shown-count"></span>
<button type="button" class="quiz-reset" id="quiz-reset">Reset answers</button>
</div>
</div>"""


# --------------------------------------------------------------------------
# specs/ layout: the development-flow tree (README.md, current/, changes/,
# archive/). Rendered as one page for the whole project, not one change.
# tasks.md, record.md headings and spec.md Detail phases are parsed by the
# adopt skill's progress.py, loaded from the sibling skill folder; without
# it every file is still shown, as plain Markdown with a note.
# --------------------------------------------------------------------------

def _load_progress():
    here = Path(__file__)
    for base in (here.resolve().parent, here.parent):
        cand = base.parent.parent / "adopt" / "scripts" / "progress.py"
        if cand.is_file():
            try:
                spec = importlib.util.spec_from_file_location("adopt_progress", cand)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                return mod
            except Exception:  # a broken sibling must not take the page down
                return None
    return None


PROGRESS = _load_progress()


def _load_diagram():
    """The Mermaid subset renderer next to this script, or None."""
    cand = Path(__file__).resolve().parent / "diagram.py"
    if not cand.is_file():
        return None
    try:
        spec = importlib.util.spec_from_file_location("spec_viewer_diagram", cand)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:
        return None


DIAGRAM = _load_diagram()

SPECS_SUB = "specs/ overview"
SPECS_LEGEND = """<span class="leg"><span class="st st-verified">verified</span></span>
<span class="leg"><span class="st st-implemented">implemented</span></span>
<span class="leg"><span class="st st-pending">pending</span></span>
<span class="leg"><span class="st st-blocked">blocked</span></span>"""

SPECS_CSS = """
.md-table{border-collapse:collapse;margin:.6rem 0;font-size:.86rem}
.md-table th,.md-table td{border:1px solid var(--rule);padding:.3rem .6rem;
text-align:left;vertical-align:top}
.md-table th{background:var(--navbg);font-weight:650}
.st{display:inline-block;font-size:.66rem;font-weight:700;letter-spacing:.04em;
padding:.08em .5em;border-radius:20px;color:#fff;vertical-align:.12em;white-space:nowrap}
.st-verified,.st-clean,.st-fixed{background:var(--done)}
.st-implemented{background:var(--when)}
.st-pending,.st-other,.st-acted-yes{background:var(--and)}
.st-blocked,.st-open,.st-acted-no{background:var(--wrong)}
.note{border-left:3px solid var(--wrong);background:var(--wrong-bg);
padding:.5rem .8rem;border-radius:6px;font-size:.85rem;margin:.6rem 0}
.muted{color:var(--muted);font-size:.85rem}
.stats{display:flex;flex-wrap:wrap;gap:.3rem 1rem;font-size:.86rem;margin:.3rem 0}
.stats b{font-weight:700}
.card{background:var(--card);border:1px solid var(--rule);border-radius:8px;
padding:.3rem 1rem .6rem;margin:.8rem 0}
.card.acted-no{border-left:3px solid var(--wrong)}
.card dl{margin:.3rem 0;display:grid;grid-template-columns:max-content 1fr;gap:.2rem .8rem}
.card dt{font-weight:650}.card dd{margin:0}
li.task>.chk-text{flex:1;min-width:0}
.task-behavior{color:var(--muted);font-size:.9rem}
details.more{margin:.2rem 0;font-size:.85rem}
details.more>summary{cursor:pointer;color:var(--muted)}
.md-h{margin:.9rem 0 .4rem}
.archive-list{list-style:none;padding-left:0}
.archive-list li{display:flex;gap:1rem}
.dg{display:block;max-width:100%;height:auto;margin:.6rem 0;
font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
.dg text{font-size:13px;fill:var(--fg)}
.dg .dg-n>rect,.dg .dg-n>polygon,.dg .dg-n>circle{fill:var(--card);stroke:var(--muted);stroke-width:1.2}
.dg .dg-hot>rect,.dg .dg-hot>polygon,.dg .dg-hot>circle{stroke:var(--accent);stroke-width:2.6;
fill:color-mix(in srgb,var(--accent) 13%,var(--card))}
.dg .dg-verified>rect{stroke:var(--done);fill:var(--done-bg)}
.dg .dg-implemented>rect{stroke:var(--when);fill:color-mix(in srgb,var(--when) 12%,var(--card))}
.dg .dg-pending>rect{stroke:var(--and);stroke-dasharray:5 3}
.dg .dg-blocked>rect{stroke:var(--wrong);stroke-width:2;fill:var(--wrong-bg)}
.dg .dg-decision>polygon{stroke:var(--wrong);stroke-width:2;fill:var(--card)}
.dg .dg-muted{opacity:.55}
.dg .dg-start{fill:var(--fg)}.dg .dg-endring{fill:none;stroke:var(--fg);stroke-width:1.5}
.dg .dg-e{fill:none;stroke:var(--muted);stroke-width:1.4;stroke-linejoin:round}
.dg .dg-e-hot{stroke:var(--accent);stroke-width:2.6}
.dg .dg-e-dash{stroke-dasharray:5 4}
.dg .dg-ah{fill:var(--muted)}.dg .dg-ah-hot{fill:var(--accent)}
.dg .dg-lb{fill:var(--bg);opacity:.92}
.dg .dg-note{fill:color-mix(in srgb,var(--given) 10%,var(--card));stroke:var(--rule)}
.dg .dg-life{stroke:var(--rule);stroke-dasharray:3 3}
.dg .dg-frame{fill:none;stroke:var(--muted)}
.dg .dg-ft{font-size:12px;font-weight:700;fill:var(--muted)}.dg .dg-fl{font-weight:400}
.dg .dg-hotband{fill:color-mix(in srgb,var(--accent) 10%,transparent);stroke:var(--accent);
stroke-dasharray:2 3}
.dg a text{fill:var(--accent);text-decoration:underline}
.dg-over{color:var(--wrong);font-size:.82rem;margin:.2rem 0}
.fm-strip{display:flex;flex-wrap:wrap;gap:.5rem .35rem;align-items:stretch;margin:.4rem 0}
.fm-phase{display:flex;flex-direction:column;gap:.2rem;border:1px solid var(--rule);
border-radius:8px;padding:.25rem .4rem .35rem}
.fm-phase.fm-cur{border-color:var(--accent);border-width:2px}
.fm-ph{font-size:.72rem;color:var(--muted);font-weight:650}
.fm-row{display:flex;gap:.3rem;flex-wrap:wrap}
.fm-box{display:flex;flex-direction:column;justify-content:center;min-width:4.6rem;
padding:.25rem .55rem;border-radius:6px;border:1.5px solid var(--todo);font-size:.82rem;
line-height:1.25;background:var(--card)}
.fm-box .fm-sub{font-size:.68rem;color:var(--muted)}
.fm-done{border-color:var(--done);background:var(--done-bg)}
.fm-part{border-color:var(--when)}
.fm-skip{border-style:dashed;color:var(--muted)}
.fm-next{border:2.5px solid var(--accent);box-shadow:0 0 0 3px color-mix(in srgb,var(--accent) 22%,transparent)}
.fm-next .fm-name::after{content:" \\2190 next";color:var(--accent);font-weight:700;font-size:.7rem}
.fm-arrow{align-self:center;color:var(--muted)}
.fm-step{font-size:.9rem;margin:.3rem 0 .6rem}
.fm-legend{display:flex;gap:.6rem;flex-wrap:wrap;font-size:.72rem;margin:.2rem 0}
.tour-h{margin:1.1rem 0 .3rem;font-size:.98rem}
.tour-ol li{margin:.25rem 0}
details.tour-answer{display:block}
"""


def find_specs_root(path):
    """The specs/ folder this path belongs to, or None for the OpenSpec layout."""
    def is_specs(d):
        if not d.is_dir() or (d / "proposal.md").is_file():
            return False
        if (d / "current").is_dir():
            return True
        readme = d / "README.md"
        if readme.is_file():
            try:
                text = readme.read_text(encoding="utf-8-sig")
            except (OSError, UnicodeDecodeError):
                return False
            return "## Coverage" in text or "<!-- progress:begin -->" in text
        return False

    if is_specs(path):
        return path
    if is_specs(path / "specs"):
        return path / "specs"
    if path.parent.name == "changes" and is_specs(path.parent.parent) \
            and not (path / "proposal.md").is_file():
        return path.parent.parent
    return None


def _read(path):
    return path.read_text(encoding="utf-8-sig")


def md_html(md):
    """Plain Markdown (specs/ flavour) with headings, no section ids or nav."""
    out = []
    for b in parse_blocks(md, extended=True):
        if b[0] == "heading":
            hl = {1: 3, 2: 4}.get(b[1], 5)
            out.append('<h%d class="md-h">%s</h%d>' % (hl, render_inline(b[2]), hl))
        else:
            out.append(render_block(b))
    return "".join(out)


def note(text):
    return '<div class="note">%s</div>' % render_inline(text)


def raw_file(path, root, why):
    """Fallback for a file the structured view could not use."""
    rel = path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path)
    try:
        body = md_html(_read(path))
    except (OSError, UnicodeDecodeError) as exc:
        body = note("could not read the file: %s" % exc)
    return note("%s: %s; shown as plain Markdown." % (rel, why)) + body


def collapsed(summary, inner, open_=False):
    return ('<details class="spec-toggle"%s><summary>%s</summary>'
            '<div class="spec-toggle-body">%s</div></details>'
            % (" open" if open_ else "", render_inline(summary), inner))


def chip(word, cls=None):
    return '<span class="st st-%s">%s</span>' % (cls or slugify(word), html.escape(word))


class Page:
    """Collects sections for one tab, keeping ids, nav and gloss consistent."""

    def __init__(self, gloss, registry, nav, index):
        self.gloss, self.registry, self.nav, self.index = gloss, registry, nav, index
        self.body, self.tabs = [], []
        self.cur = None

    def tab(self, doc_id, title):
        doc_id = unique_id(self.registry, doc_id)
        self.nav.append({"id": doc_id, "title": title, "level": 0})
        self.cur = ['<div class="doc" id="%s"%s>' % (doc_id, "" if not self.tabs else " hidden"),
                    '<h1 class="doc-title">%s</h1>' % html.escape(title)]
        self.tabs.append((doc_id, title))
        self.body.append(self.cur)
        return doc_id

    def section(self, base, title, inner, level=2, cls=""):
        sid = unique_id(self.registry, base)
        self.index.append((sid, title))
        self.nav.append({"id": sid, "title": title, "level": level, "kind": ""})
        hl = min(max(level, 2), 4)
        self.cur.append('<section id="%s" class="sec lvl-%d%s"><div class="sec-main">'
                        '<h%d class="sec-h">%s</h%d>%s</div>%s</section>'
                        % (sid, level, (" " + cls) if cls else "", hl, render_inline(title),
                           hl, inner, gloss_aside(self.gloss, sid)))
        return sid

    def markdown_sections(self, prefix, md):
        for sec in _split_sections(md, extended=True):
            _render_section(prefix, sec, self.gloss, self.registry, self.nav, self.index, self.cur)

    def raw(self, html_text):
        self.cur.append(html_text)

    def html(self):
        return "\n".join("\n".join(parts) + "\n</div>" for parts in self.body)


# ---- tasks.md -------------------------------------------------------------

_TASK_TITLE_RE = re.compile(r"^- \[[ x]\] \*\*T\d+\*\*\s*(.*)$")


def _status_word(status):
    return "blocked" if status.startswith("blocked") else (
        status if status in ("pending", "implemented", "verified") else "other")


def _counts(tasks):
    st = [t["status"] for t in tasks]
    return (len(st), st.count("implemented"), st.count("verified"),
            sum(1 for x in st if x.startswith("blocked")))


def task_html(t, lines):
    f = t["fields"]
    title = ""
    m = _TASK_TITLE_RE.match(lines[t["line"] - 1])
    if m:
        title = m.group(1)
    status = t["status"]
    head = "<strong>%s</strong> %s %s" % (t["id"], render_inline(title),
                                           chip(status, _status_word(status)))
    behavior = f.get("Behavior", ("", 0))[0]
    rest = "".join("<div><strong>%s:</strong> %s</div>" % (k, render_inline(f[k][0]))
                   for k in ("Depends", "Covers", "Files", "Evidence") if k in f)
    state = "done" if t["checked"] else "todo"
    return ('<li class="task %s"><span class="chk chk-%s" aria-hidden="true">%s</span>'
            '<div class="chk-text">%s<div class="task-behavior">%s</div>'
            '<details class="more"><summary>details</summary>%s</details></div></li>'
            % (state, state, "✔" if t["checked"] else "", head,
               render_inline(behavior), rest))


def table_html(header, rows):
    out = ['<table class="md-table"><thead><tr>']
    out += ["<th>%s</th>" % html.escape(h) for h in header]
    out.append("</tr></thead><tbody>")
    for r in rows:
        out.append("<tr>%s</tr>" % "".join("<td>%s</td>" % render_inline(str(c)) for c in r))
    out.append("</tbody></table>")
    return "".join(out)


def load_change(d):
    """Parsed state of one change folder; parse failures become notes."""
    c = {"name": d.name, "dir": d, "header": {}, "phases": None, "notes": [],
         "records": None, "pending": 0, "spec_phases": None, "lines": []}
    if PROGRESS is None:
        return c
    rec = d / "record.md"
    try:
        c["records"] = PROGRESS.record_entries(str(rec))
        c["pending"] = sum(1 for k, s in (c["records"] or {}).values()
                           if (k, s) == ("decision", "pending"))
    except Exception as exc:
        c["notes"].append(("record.md", "could not parse (%s)" % exc))
    tasks = d / "tasks.md"
    if tasks.is_file():
        try:
            header, phases, errors = PROGRESS.parse_tasks(str(tasks), "tasks.md", c["records"])
            if errors:
                c["notes"].append(("tasks.md", "does not match the tasks contract (%s)"
                                   % "; ".join(errors)))
            else:
                c["header"], c["phases"] = header, phases
                c["lines"] = PROGRESS.read_lines(str(tasks))
        except Exception as exc:
            c["notes"].append(("tasks.md", "could not parse (%s)" % exc))
    spec = d / "spec.md"
    if spec.is_file():
        try:
            _, sp, errors = PROGRESS.parse_detail(str(spec), "spec.md")
            c["spec_phases"] = sp
            if errors:
                c["notes"].append(("spec.md", "Detail section: %s" % "; ".join(errors)))
        except Exception as exc:
            c["notes"].append(("spec.md", "could not parse Detail (%s)" % exc))
    return c


def render_progress(page, changes, root):
    page.tab("progress", "Progress")
    if not changes:
        page.raw('<p class="muted">No active changes.</p>')
    for c in changes:
        slug = slugify(c["name"])
        parts = []
        tasks_md = c["dir"] / "tasks.md"
        if c["phases"] is None:
            why = dict(c["notes"]).get("tasks.md")
            if PROGRESS is None:
                why = "the progress parser (adopt skill) is not installed"
            if tasks_md.is_file():
                parts.append(raw_file(tasks_md, root, why or "not parsed"))
            else:
                parts.append('<p class="muted">No tasks.md yet.</p>')
            page.section("progress--" + slug, c["name"], "".join(parts))
            continue
        all_tasks = [t for p in c["phases"] for t in p["tasks"]]
        n, i, v, b = _counts(all_tasks)
        sp = c["spec_phases"] or []
        landed = sum(1 for p in sp if p["landed"])
        stats = [("Branch", c["header"].get("Branch", "-")), ("Tasks", n),
                 ("Implemented", i), ("Verified", v), ("Blocked", b),
                 ("Pending decisions", c["pending"]),
                 ("Spec phases landed", "%d/%d" % (landed, len(sp)))]
        parts.append('<div class="stats">%s</div>' % "".join(
            "<span>%s: <b>%s</b></span>" % (k, render_inline(str(val))) for k, val in stats))
        parts.append(progress_html(v, n))
        parts.append(table_html(
            ["Phase", "Total", "Implemented", "Verified", "Blocked", "Re-check at phase end"],
            [["%d: %s" % (p["num"], p["title"]), *_counts(p["tasks"]), p["review"] or ""]
             for p in c["phases"]]))
        for fname, why in c["notes"]:
            if fname != "tasks.md":
                parts.append(note("%s: %s" % (fname, why)))
        page.section("progress--" + slug, c["name"], "".join(parts))
        for p in c["phases"]:
            landed_mark = ""
            for s in sp:
                if s["num"] == p["num"] and s["landed"]:
                    landed_mark = " (landed %s)" % s["landed"]
            inner = "<ul>%s</ul>" % "".join(task_html(t, c["lines"]) for t in p["tasks"])
            inner += '<p class="muted">Review at phase end: %s</p>' % render_inline(p["review"] or "")
            page.section("progress--%s--phase-%d" % (slug, p["num"]),
                         "Phase %d: %s%s" % (p["num"], p["title"], landed_mark), inner, level=3)


# ---- record.md decisions --------------------------------------------------

_FIELD_LINE_RE = re.compile(r"^- ([A-Z][\w ]*?):\s?(.*)$")


def parse_record_entries(md):
    """[{id, kind, state, fields}] for every R heading, plus stray R headings."""
    entries, stray, cur = [], [], None
    for line in md.splitlines():
        if line.startswith("### "):
            m = PROGRESS.RECORD_RE.match(line)
            if m:
                cur = {"id": m[1], "kind": m[2], "state": m[3], "fields": {}}
                entries.append(cur)
            else:
                cur = None
                if line.startswith("### R"):
                    stray.append(line)
            continue
        if line.startswith("## "):
            cur = None
            continue
        if cur is None:
            continue
        m = _FIELD_LINE_RE.match(line)
        if m:
            for piece in (m[1] + ": " + m[2]).split(" | "):
                k, sep, v = piece.partition(": ")
                if sep:
                    cur["fields"][k.strip()] = v.strip()
                else:
                    cur["fields"][m[1]] = (m[2]).strip()
        elif line.startswith("  ") and cur["fields"]:
            last = list(cur["fields"])[-1]
            cur["fields"][last] += " " + line.strip()
    return entries, stray


def render_decisions(page, changes, root):
    found, notes = [], []
    for order, c in enumerate(changes):
        rec = c["dir"] / "record.md"
        if not rec.is_file():
            continue
        if PROGRESS is None:
            notes.append(raw_file(rec, root, "the progress parser (adopt skill) is not installed"))
            continue
        try:
            entries, stray = parse_record_entries(_read(rec))
        except Exception as exc:
            notes.append(raw_file(rec, root, "could not parse (%s)" % exc))
            continue
        if stray:
            notes.append(raw_file(rec, root, "entry headings do not match the record contract (%s)"
                                  % "; ".join(stray)))
        for e in entries:
            if (e["kind"], e["state"]) == ("decision", "pending"):
                acted_no = e["fields"].get("Acted", "").lower().startswith("no")
                num = int(e["id"][1:]) if e["id"][1:].isdigit() else 0
                found.append((0 if acted_no else 1, order, num, c["name"], e, acted_no))
    found.sort(key=lambda x: x[:3])
    page.tab("decisions", "Decisions (%d)" % len(found))
    if not found:
        page.raw('<p class="muted">No pending decisions.</p>')
    for _, _, _, name, e, acted_no in found:
        f = e["fields"]
        acted = f.get("Acted", "")
        head = '%s %s' % (chip("Acted: " + (acted or "?"), "acted-no" if acted_no else "acted-yes"),
                          '<span class="muted">%s, task %s, %s</span>'
                          % (html.escape(name), html.escape(f.get("Task", "-")),
                             html.escape(f.get("Class", "-"))))
        dl = "".join("<dt>%s</dt><dd>%s</dd>" % (k, render_inline(f.get(k, "")))
                     for k in ("Found", "Options", "Recommendation", "Why"))
        extra = "".join("<div><strong>%s:</strong> %s</div>" % (k, render_inline(f[k]))
                        for k in ("Date", "Evidence") if f.get(k))
        inner = ('<div class="card%s">%s<dl>%s</dl><details class="more"><summary>details'
                 '</summary>%s</details></div>'
                 % (" acted-no" if acted_no else "", head, dl, extra))
        page.section("decisions--%s--%s" % (slugify(name), e["id"].lower()),
                     "%s (%s)" % (e["id"], name), inner)
    for n_html in notes:
        page.raw(n_html)


# ---- one change: spec reading layer, verification, review -----------------

def _phase_files(folder):
    def num(p):
        m = re.match(r"phase-(\d+)$", p.stem)
        return int(m.group(1)) if m else 10 ** 9
    return sorted((p for p in folder.glob("phase-*.md")), key=lambda p: (num(p), p.name)) \
        if folder.is_dir() else []


def render_verification(path, root):
    md = _read(path)
    lines = md.splitlines()
    try:
        at = next(k for k, ln in enumerate(lines) if ln.strip() == "## Results")
    except StopIteration:
        return raw_file(path, root, "no '## Results' section yet")
    results = "\n".join(lines[at + 1:])
    steps = "\n".join(lines[:at])
    return md_html(results) + collapsed("Steps for the user", md_html(steps))


_FINDING_RE = re.compile(r"^### (F\d+) \| (\w+) \| (.+?)\s*$", re.M)


def render_review(path, root):
    md = _read(path)
    head = {}
    for ln in md.splitlines():
        if ln.startswith("### "):
            break
        k, sep, v = ln.partition(": ")
        if sep and k in ("Outcome", "Round", "Stage", "Reviewed head", "Fixed point"):
            head[k] = v.strip()
    outcome = head.get("Outcome")
    if outcome not in ("clean", "fixed", "open"):
        return raw_file(path, root, "no valid 'Outcome:' line")
    findings = _FINDING_RE.findall(md)
    by = {}
    for _, sev, status in findings:
        word = status.split(" ")[0]
        by[word] = by.get(word, 0) + 1
    summary = ('<div class="stats"><span>Outcome: %s</span><span>Round: <b>%s</b></span>'
               '<span>Stage: <b>%s</b></span><span>Findings: <b>%s</b></span></div>'
               % (chip(outcome), html.escape(head.get("Round", "-")),
                  html.escape(head.get("Stage", "-")),
                  html.escape(", ".join("%d %s" % (n, w) for w, n in sorted(by.items())) or "none")))
    return summary + collapsed("Findings (%d)" % len(findings), md_html(md))


# ---- diagrams, flow map, phase tour ----------------------------------------

def diagram_html(source, links=None):
    if DIAGRAM is None:
        return ('<div class="note">Diagram not drawn: the renderer (diagram.py) is missing. '
                'Shown as Mermaid source.</div><pre><code>%s</code></pre>'
                % html.escape(source, quote=False))
    return DIAGRAM.render(source, links)


_FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})\s*([\w-]*)\s*$")
_OL_RE = re.compile(r"^(\d+)\.\s+(.*)$")
_PATH_LINE_RE = re.compile(r"(?<![\w`/.-])((?:[\w.-]+/)*[\w-]+\.[A-Za-z0-9]+:\d+(?:-\d+)?)(?![\w`])")


def _codeify(line):
    """Wrap bare path:line pointers in backticks (outside existing code spans)."""
    parts = line.split("`")
    if len(parts) % 2 == 0:
        return line
    for k in range(0, len(parts), 2):
        parts[k] = _PATH_LINE_RE.sub(r"`\1`", parts[k])
    return "`".join(parts)


def _ol_html(items):
    out = []
    for text, subs in items:
        merged = []
        for s in subs:
            if s.startswith(("- ", "* ")) or not merged:
                merged.append(re.sub(r"^[-*]\s+", "", s))
            else:
                merged[-1] += " " + s
        answers = [s for s in merged if s.startswith("Answer:")]
        others = [s for s in merged if not s.startswith("Answer:")]
        body = render_inline(_codeify(text))
        if others:
            body += "<ul>%s</ul>" % "".join("<li>%s</li>" % render_inline(_codeify(s)) for s in others)
        body += "".join('<details class="more tour-answer"><summary>answer</summary><p>%s</p></details>'
                        % render_inline(_codeify(a[len("Answer:"):].strip())) for a in answers)
        out.append("<li>%s</li>" % body)
    return '<ol class="tour-ol">%s</ol>' % "".join(out)


def rich_md(md, links=None):
    """specs/ Markdown plus fenced mermaid blocks drawn as SVG, numbered lists
    (an indented '- Answer:' line becomes a collapsed answer) and bare
    path:line pointers shown as code."""
    lines = md.splitlines()
    out, buf, i, n = [], [], 0, len(lines)

    def flush():
        if buf:
            out.append(md_html("\n".join(_codeify(ln) for ln in buf)))
            buf.clear()

    while i < n:
        m = _FENCE_RE.match(lines[i])
        if m:
            fence = m.group(1)
            j = i + 1
            while j < n and not (lines[j].strip().startswith(fence)
                                 and set(lines[j].strip()) == {fence[0]}):
                j += 1
            flush()
            if m.group(2) == "mermaid":
                out.append(diagram_html("\n".join(lines[i + 1:j]), links))
            else:
                out.append(md_html("\n".join(lines[i:j + 1])))
            i = j + 1
            continue
        if _OL_RE.match(lines[i]):
            flush()
            items = []
            while i < n:
                ln = lines[i]
                mm = _OL_RE.match(ln)
                if mm:
                    items.append([mm.group(2), []])
                elif ln.strip() and ln[0] in " \t":
                    items[-1][1].append(ln.strip())
                elif not ln.strip() and i + 1 < n and (_OL_RE.match(lines[i + 1])
                                                      or lines[i + 1][:1] in (" ", "\t")):
                    pass
                else:
                    break
                i += 1
            out.append(_ol_html(items))
            continue
        buf.append(lines[i])
        i += 1
    flush()
    return "".join(out)


def example_links(doc, lines):
    """{E1: '#<section id>', ...} for the example and variation headings."""
    links = {}
    for ln in lines:
        m = re.match(r"^###\s+(([EV]\d+)\b.*)$", ln)
        if m:
            links.setdefault(m.group(2), "#%s--%s" % (doc, slugify(m.group(1).strip())))
    return links


def _next_step(c, root):
    """The handoff.md Next step for this change, from the progress script."""
    if PROGRESS is None:
        return None
    try:
        vc = PROGRESS.validate_change(str(root), c["name"])
        text = PROGRESS.render_handoff(vc, "", None)
    except Exception:
        return None
    m = re.search(r"^- Next step: (.*)$", text, re.M)
    return m.group(1).strip() if m else None


def _review_outcome(d, num):
    p = d / "review" / ("phase-%d.md" % num)
    m = re.search(r"^Outcome: (clean|fixed|open)\b", _read(p), re.M) if p.is_file() else None
    return m.group(1) if m else None


def _reviewed_head(d, num):
    p = d / "review" / ("phase-%d.md" % num)
    m = re.search(r"^Reviewed head: (\S+)", _read(p), re.M) if p.is_file() else None
    return m.group(1) if m else None


def _fm_box(name, state, sub="", nxt=False):
    return ('<span class="fm-box fm-%s%s"><span class="fm-name">%s</span>%s</span>'
            % (state, " fm-next" if nxt else "", html.escape(name),
               '<span class="fm-sub">%s</span>' % html.escape(sub) if sub else ""))


def _current_phase(c):
    landed = {p["num"] for p in (c["spec_phases"] or []) if p["landed"]}
    return next((p for p in (c["phases"] or []) if p["num"] not in landed), None)


def flow_strip(c, step):
    """design, specify, sequence, then build, verify, inspect, land per phase."""
    d = c["dir"]
    phases = c["phases"] or []
    landed = {p["num"]: p["landed"] for p in (c["spec_phases"] or []) if p["landed"]}
    current = _current_phase(c)
    word = (step or "").split(", then ")[-1]
    arrow = '<span class="fm-arrow" aria-hidden="true">›</span>'
    items = [
        _fm_box("design", "done" if (d / "design.md").is_file() else "skip",
                "" if (d / "design.md").is_file() else "no design.md"),
        _fm_box("specify", "done" if (d / "spec.md").is_file() else "todo", nxt=word == "specify"),
        _fm_box("sequence", "done" if phases else "todo",
                "%d phases" % len(phases) if phases else "", nxt=word == "sequence"),
    ]
    for p in phases:
        tasks = p["tasks"]
        total = len(tasks)
        built = sum(1 for t in tasks if t["status"] in ("implemented", "verified"))
        ver = sum(1 for t in tasks if t["status"] == "verified")
        if p["num"] in landed:
            boxes = [_fm_box(s, "done") for s in ("build", "verify", "inspect")]
            boxes.append(_fm_box("land", "done", landed[p["num"]]))
            label = "Phase %d: %s (landed)" % (p["num"], p["title"])
        elif current is not None and p["num"] == current["num"]:
            outcome = _review_outcome(d, p["num"])

            def part(done, some):
                return "done" if done else ("part" if some else "todo")
            boxes = [
                _fm_box("build", part(built == total, built), "%d/%d built" % (built, total),
                        word == "build"),
                _fm_box("verify", part(ver == total, ver), "%d/%d verified" % (ver, total),
                        word == "verify"),
                _fm_box("inspect", "done" if outcome in ("clean", "fixed") else
                        ("part" if outcome else "todo"), outcome or "", word == "inspect"),
                _fm_box("land", "todo", "", word == "land"),
            ]
            label = "Phase %d: %s" % (p["num"], p["title"])
        else:
            boxes = [_fm_box(s, "todo", "%d tasks" % total if s == "build" else "")
                     for s in ("build", "verify", "inspect", "land")]
            label = "Phase %d: %s" % (p["num"], p["title"])
        cur = current is not None and p["num"] == current["num"]
        items.append('<span class="fm-phase%s"><span class="fm-ph">%s</span><span class="fm-row">%s'
                     '</span></span>' % (" fm-cur" if cur else "", html.escape(label), arrow.join(boxes)))
    if phases and current is None:
        items.append(_fm_box("archive", "todo", "", word == "land"))
    return '<div class="fm-strip">%s</div>' % arrow.join(items)


def _pending_decisions(c):
    """{R id: fields} of the change's pending decisions."""
    rec = c["dir"] / "record.md"
    if PROGRESS is None or not rec.is_file():
        return {}
    try:
        entries, _ = parse_record_entries(_read(rec))
    except Exception:
        return {}
    return {e["id"]: e["fields"] for e in entries if (e["kind"], e["state"]) == ("decision", "pending")}


def task_graph(c, phase, decisions):
    """SVG of one phase's tasks: Depends as arrows, Status as colour."""
    if DIAGRAM is None:
        return note("the diagram renderer (diagram.py) is missing")
    if not phase["tasks"]:
        return '<p class="muted">No tasks in this phase.</p>'
    where = {t["id"]: (p, t) for p in c["phases"] for t in p["tasks"]}
    nodes, edges, seen = [], [], set()
    for t in phase["tasks"]:
        nodes.append(DIAGRAM.Node(t["id"], "%s %s\n%s" % (t["id"], t["status"], t["title"].replace("`", "")),
                                  "box", {_status_word(t["status"])}))
        seen.add(t["id"])
    for t in phase["tasks"]:
        deps = t["fields"].get("Depends", ("none",))[0]
        for dep in ([] if deps.strip() == "none" else [x.strip() for x in deps.split(",") if x.strip()]):
            if dep not in seen and dep in where:
                p, dt = where[dep]
                nodes.append(DIAGRAM.Node(dep, "%s %s\nphase %d: %s" % (dep, dt["status"], p["num"],
                                                                    dt["title"].replace("`", "")),
                                          "box", {_status_word(dt["status"]), "muted"}))
                seen.add(dep)
            if dep in seen:
                edges.append(DIAGRAM.Edge(dep, t["id"]))
        m = re.match(r"^blocked \((R\d+)\)$", t["status"])
        if m and m.group(1) in decisions:
            r = m.group(1)
            if r not in seen:
                found = decisions[r].get("Found", "").replace("`", "")
                if len(found) > 60:
                    found = found[:57].rsplit(" ", 1)[0] + "..."
                nodes.append(DIAGRAM.Node(r, "%s decision pending\n%s" % (r, found), "decision", {"decision"}))
                seen.add(r)
            edges.append(DIAGRAM.Edge(r, t["id"], "blocks", "dashed"))
    return DIAGRAM.render_graph(nodes, edges, "LR", label="tasks of phase %d" % phase["num"])


FM_LEGEND = ('<div class="fm-legend"><span class="st st-verified">verified</span>'
             '<span class="st st-implemented">implemented</span><span class="st st-pending">pending</span>'
             '<span class="st st-blocked">blocked</span><span class="muted">hexagon: pending decision; '
             'faded: task of an earlier phase</span></div>')


def render_flow_map(c, root):
    step = _next_step(c, root)
    out = [flow_strip(c, step)]
    if step:
        out.append('<p class="fm-step">Next step: <b>%s</b></p>' % html.escape(step))
    if c["phases"] is None:
        out.append('<p class="muted">No task graph: tasks.md is missing or does not parse.</p>')
        return "".join(out)
    decisions = _pending_decisions(c)
    current = _current_phase(c)
    if current is not None:
        out.append(task_graph(c, current, decisions) + FM_LEGEND)
    others = [p for p in c["phases"] if current is None or p["num"] != current["num"]]
    landed = {p["num"]: p["landed"] for p in (c["spec_phases"] or []) if p["landed"]}
    for p in others:
        mark = " (landed %s)" % landed[p["num"]] if p["num"] in landed else ""
        out.append(collapsed("Phase %d: %s%s" % (p["num"], p["title"], mark), task_graph(c, p, decisions)))
    return "".join(out)


TOUR_SECTIONS = ("What changed", "Path of one request", "What decides", "What guards it",
                 "Surprises", "Start here tomorrow", "Check yourself")


def render_tour(path, root, links, reviewed_head):
    lines = _read(path).splitlines()
    head, secs, cur = None, [], None
    for ln in lines:
        if ln.startswith("## "):
            cur = [ln[3:].strip(), []]
            secs.append(cur)
        elif cur is not None:
            cur[1].append(ln)
        else:
            m = re.match(r"^Head:\s*(\S+)", ln)
            if m:
                head = m.group(1)
    names = [s[0] for s in secs]
    known = [x for x in names if x in TOUR_SECTIONS]
    if not known:
        return raw_file(path, root, "no section of the tour contract")
    notes = []
    if not head:
        notes.append("no 'Head:' line, so the code pointers have no reference commit")
    elif reviewed_head and not (reviewed_head.startswith(head) or head.startswith(reviewed_head)):
        notes.append("written at %s but the review last covered %s: line numbers may have moved"
                     % (head, reviewed_head))
    missing = [x for x in TOUR_SECTIONS if x not in names]
    if missing:
        notes.append("missing section(s): " + ", ".join(missing))
    extra = [x for x in names if x not in TOUR_SECTIONS]
    if extra:
        notes.append("section(s) outside the tour contract: " + ", ".join(extra))
    if known != [x for x in TOUR_SECTIONS if x in known]:
        notes.append("sections are not in the contract's order")
    out = ['<div class="stats"><span>Head: <code>%s</code></span></div>' % html.escape(head or "none")]
    out += [note(x) for x in notes]
    for name, body in secs:
        out.append('<h4 class="tour-h">%s</h4>' % render_inline(name))
        out.append(rich_md("\n".join(body), links))
    return "".join(out)


def split_reading_layer(lines):
    """(head, diagrams, rest) of the reading layer: the lines before the
    first ## heading, the ## Diagrams section without its heading, the rest."""
    first = next((k for k, ln in enumerate(lines) if ln.startswith("## ")), len(lines))
    at = next((k for k, ln in enumerate(lines) if ln.strip() == "## Diagrams"), None)
    if at is None:
        return lines[:first], None, lines[first:]
    end = next((k for k in range(at + 1, len(lines)) if lines[k].startswith("## ")), len(lines))
    return lines[:first], lines[at + 1:end], lines[first:at] + lines[end:]


def render_diagrams(page, doc, dlines, links):
    intro, groups, cur = [], [], None
    for ln in dlines:
        if ln.startswith("### "):
            cur = [ln[4:].strip(), []]
            groups.append(cur)
        elif cur is None:
            intro.append(ln)
        else:
            cur[1].append(ln)
    page.section(doc + "--diagrams", "Diagrams",
                 '<p class="muted">Pictures of the behaviour; a labelled arrow names the example '
                 'that proves it (click it to jump there).</p>' + rich_md("\n".join(intro), links))
    for title, body in groups:
        text = "\n".join(body)
        inner = rich_md(text, links)
        if not re.search(r"^\s*(`{3,}|~{3,})\s*mermaid\s*$", text, re.M):
            inner = note("%s has no mermaid block" % title) + inner
        page.section("%s--%s" % (doc, slugify(title)), title, inner, level=3)


def _safe(what, fn, *args):
    """fn(*args), or a note when it fails, so one part never blanks the tab."""
    try:
        return fn(*args)
    except Exception as exc:
        return note("%s could not be rendered: %s: %s" % (what, type(exc).__name__, exc))


def render_change(page, c, root):
    d, name = c["dir"], c["name"]
    doc = page.tab("change-" + slugify(name), name)
    page.section(doc + "--flow-map", "Flow map", _safe("The flow map", render_flow_map, c, root))
    spec = d / "spec.md"
    spec_lines = _read(spec).splitlines() if spec.is_file() else []
    at = next((k for k, ln in enumerate(spec_lines) if ln.strip() == "## Detail"), len(spec_lines))
    links = example_links(doc, spec_lines[:at])
    tours = _phase_files(d / "tour")
    for k, p in enumerate(reversed(tours)):
        m = re.match(r"phase-(\d+)$", p.stem)
        inner = _safe("This tour", render_tour, p, root, links,
                      _reviewed_head(d, int(m.group(1))) if m else None)
        title = "Tour %s" % p.stem.replace("-", " ")
        page.section("%s--tour-%s" % (doc, slugify(p.stem)), title,
                     inner if k == 0 else collapsed("Older tour, read when needed", inner))
    if spec.is_file():
        lines = spec_lines
        head, dlines, rest = split_reading_layer(lines[:at])
        page.markdown_sections(doc, "\n".join(head))
        if dlines is not None:
            render_diagrams(page, doc, dlines, links)
        page.markdown_sections(doc, "\n".join(rest))
        if at < len(lines):
            page.section(doc + "--detail", "Detail",
                         collapsed("Complete layer (blocks that land in current/)",
                                   md_html("\n".join(lines[at + 1:]))))
    else:
        page.raw('<p class="muted">No spec.md yet.</p>')
    for p in _phase_files(d / "verification"):
        page.section("%s--verification-%s" % (doc, slugify(p.stem)),
                     "Verification %s" % p.stem.replace("-", " "), render_verification(p, root))
    for p in _phase_files(d / "review"):
        page.section("%s--review-%s" % (doc, slugify(p.stem)),
                     "Review %s" % p.stem.replace("-", " "), render_review(p, root))
    others = [f for f in ("design.md", "handoff.md", "record.md", "tasks.md") if (d / f).is_file()]
    if others:
        page.section(doc + "--files", "Other files",
                     "".join(collapsed(f, md_html(_read(d / f))) for f in others))


# ---- living spec and archive ----------------------------------------------

_DEFERRED_RE = re.compile(r"^### (D\d+) \| (\w+)\s*$")


def render_deferred(path, root):
    md = _read(path)
    head, entries, cur = [], [], None
    for ln in md.splitlines():
        if ln.startswith("### "):
            m = _DEFERRED_RE.match(ln)
            if not m:
                return raw_file(path, root, "entry heading '%s' does not match the deferred contract" % ln)
            cur = [m[2], [ln]]
            entries.append(cur)
        elif cur is None:
            head.append(ln)
        else:
            cur[1].append(ln)
    open_ = [e for e in entries if e[0] == "open"]
    closed = [e for e in entries if e[0] != "open"]
    out = ['<p class="muted">%d open, %d closed</p>' % (len(open_), len(closed))]
    out.append(md_html("\n".join(ln for e in open_ for ln in e[1])))
    if closed:
        out.append(collapsed("Closed (%d)" % len(closed),
                             md_html("\n".join(ln for e in closed for ln in e[1]))))
    return "".join(out)


def render_living(page, specs, root):
    page.tab("living", "Living spec")
    readme = specs / "README.md"
    if readme.is_file():
        lines = _read(readme).splitlines()
        at = next((k for k, ln in enumerate(lines) if ln.strip() == "## Coverage"), None)
        if at is None:
            page.section("living--coverage", "Coverage", raw_file(readme, root, "no '## Coverage' section"))
        else:
            cov = []
            for ln in lines[at + 1:]:
                if ln.startswith("## ") or ln.strip() == "<!-- progress:begin -->":
                    break
                cov.append(ln)
            page.section("living--coverage", "Coverage", md_html("\n".join(cov)))
    current = specs / "current"
    files = sorted(current.glob("*.md"), key=lambda p: (
        {"invariants.md": 0, "decisions.md": 2}.get(p.name, 1), p.name)) if current.is_dir() else []
    if files:
        page.section("living--current", "current/",
                     '<p class="muted">The living spec, one file per domain.</p>')
        for p in files:
            page.section("living--current-" + slugify(p.stem), "current/" + p.name,
                         collapsed(p.name, md_html(_read(p))), level=3)
    orig = specs / "original"
    docs = sorted(p for p in orig.rglob("*") if p.is_file() and p.name != ".gitkeep") if orig.is_dir() else []
    if docs:
        page.section("living--original", "original/",
                     '<p class="muted">Documents imported whole at adoption; a section moves to current/ '
                     'the first time a change touches it.</p>')
        for p in docs:
            rel = p.relative_to(orig).as_posix()
            if p.suffix == ".md":
                try:
                    body = md_html(_read(p))
                except (OSError, UnicodeDecodeError) as exc:
                    body = note("could not read the file: %s" % exc)
            else:
                body = note("not Markdown; open the file itself.")
            page.section("living--original-" + slugify(rel), "original/" + rel,
                         collapsed(rel, body), level=3)
    gl = specs / "glossary.md"
    if gl.is_file():
        page.section("living--glossary", "Glossary", collapsed("glossary.md", md_html(_read(gl))))
    df = specs / "deferred.md"
    if df.is_file():
        page.section("living--deferred", "Deferred", render_deferred(df, root))


_ARCHIVE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-(.+)$")


def render_archive(page, specs, root):
    arch = specs / "archive"
    rows = []
    for d in (sorted(p for p in arch.iterdir() if p.is_dir()) if arch.is_dir() else []):
        m = _ARCHIVE_RE.match(d.name)
        rows.append((m.group(1), m.group(2), d) if m else ("?", d.name, d))
    rows.sort(key=lambda r: r[0], reverse=True)
    page.tab("archive", "Archive (%d)" % len(rows))
    if not rows:
        page.raw('<p class="muted">No archived changes.</p>')
        return
    page.raw('<ul class="archive-list">%s</ul>' % "".join(
        '<li><code>%s</code><span>%s</span></li>' % (html.escape(dt), html.escape(nm))
        for dt, nm, _ in rows))
    for dt, nm, d in rows:
        tours = _phase_files(d / "tour")
        if not tours:
            continue
        inner = []
        for p in tours:
            m = re.match(r"phase-(\d+)$", p.stem)
            # Examples of an archived change have no section on this page: no links.
            body = _safe("This tour", render_tour, p, root, {},
                         _reviewed_head(d, int(m.group(1))) if m else None)
            inner.append(collapsed("Tour %s" % p.stem.replace("-", " "), body))
        page.section("archive--" + slugify(d.name), "%s %s" % (dt, nm), "".join(inner))


def _guard(page, title, fn):
    """Run one tab's renderer; any surprise becomes a note, never a crash."""
    before = len(page.tabs)
    try:
        fn()
    except Exception as exc:
        if len(page.tabs) == before:
            page.tab(slugify(title), title)
        page.raw(note("%s could not be rendered: %s: %s" % (title, type(exc).__name__, exc)))


def render_specs_tree(specs, gloss, registry, nav, index, body):
    page = Page(gloss, registry, nav, index)
    root = specs.parent
    ch_dir = specs / "changes"
    changes = [load_change(d) for d in sorted(ch_dir.iterdir()) if d.is_dir()] \
        if ch_dir.is_dir() else []

    _guard(page, "Progress", lambda: render_progress(page, changes, root))
    _guard(page, "Decisions", lambda: render_decisions(page, changes, root))
    for c in changes:
        _guard(page, c["name"], lambda c=c: render_change(page, c, root))
    _guard(page, "Living spec", lambda: render_living(page, specs, root))
    _guard(page, "Archive", lambda: render_archive(page, specs, root))
    body.append(page.html())
    return page.tabs



# --------------------------------------------------------------------------

def collect_docs(change):
    # Doc prefixes are load-bearing ids (the tab's data-doc, the doc div id,
    # the nav-group's data-doc), so they must be unique. Two spec files whose
    # capability names slugify the same (e.g. specs/user auth/ and
    # specs/user-auth/) would otherwise collide and break tab switching; run
    # every prefix through the same de-dup as section ids.
    docs, seen = [], set()

    def add(base, title, path):
        docs.append((unique_id(seen, base), title, path))

    if (change / "proposal.md").is_file():
        add("proposal", "Proposal", change / "proposal.md")
    if (change / "design.md").is_file():
        add("design", "Design", change / "design.md")
    specs = change / "specs"
    if specs.is_dir():
        for sp in sorted(specs.glob("**/*.md")):
            cap = sp.parent.name if sp.name == "spec.md" else sp.stem
            add("spec-%s" % slugify(cap), "Spec: %s" % cap, sp)
    if (change / "tasks.md").is_file():
        add("tasks", "Tasks", change / "tasks.md")
    return docs


def main(argv=None):
    # The stdout report echoes section titles and gloss keys, which for a
    # zh-TW gloss are non-ASCII; force UTF-8 so a legacy console (e.g. Windows
    # cp1252) does not raise UnicodeEncodeError after the file is written.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

    ap = argparse.ArgumentParser(description="Render an OpenSpec change, or a specs/ tree, to one HTML page.")
    ap.add_argument("change_dir", help="path to openspec/changes/<name>/, or a project, specs/ or "
                                       "specs/changes/<name>/ directory in the specs/ layout")
    ap.add_argument("--out", help="output HTML path (default: <change_dir>/review.html, "
                                  "or specs/review.html in the specs/ layout)")
    ap.add_argument("--gloss", help="zh-TW gloss JSON (default: gloss.zh-TW.json next to the default output)")
    ap.add_argument("--quiz", help="quiz JSON; when given, appends a Quiz tab after the last document")
    args = ap.parse_args(argv)

    change = Path(args.change_dir)
    if not change.is_dir():
        print("error: not a directory: %s" % change, file=sys.stderr)
        return 2

    # Layout detection: a specs/ tree (current/ or a README with Coverage)
    # is rendered as a whole; anything else takes the OpenSpec path unchanged.
    specs_root = find_specs_root(change)
    docs = []
    if specs_root is not None:
        change = specs_root
    else:
        docs = collect_docs(change)
        if not docs:
            print("error: no OpenSpec files found in %s" % change, file=sys.stderr)
            return 2

    gloss_path = Path(args.gloss) if args.gloss else change / "gloss.zh-TW.json"
    gloss = {}
    if gloss_path.is_file():
        try:
            gloss = json.loads(gloss_path.read_text(encoding="utf-8-sig"))
        except (ValueError, OSError) as exc:
            print("error: could not read gloss %s: %s" % (gloss_path, exc), file=sys.stderr)
            return 2
        if not isinstance(gloss, dict):
            print("error: gloss %s must be a JSON object keyed by section id" % gloss_path,
                  file=sys.stderr)
            return 2

    quiz_items = None
    if args.quiz:
        quiz_items = load_quiz(args.quiz)
        if quiz_items is None:
            return 2
        quiz_items = shuffle_options(quiz_items)

    out_path = Path(args.out) if args.out else change / "review.html"

    # Twin link: when /vibe-diff's page already sits next to the change, link
    # into it (topbar link + per-requirement "diff ↗" anchors). The href is
    # computed relative to where this page is written so it works from --out
    # locations too; forward slashes keep it a valid URL on Windows.
    diff_page = change / "diff-review.html"
    diff_href = None
    if specs_root is None and diff_page.is_file():
        diff_href = Path(os.path.relpath(diff_page, out_path.parent)).as_posix()

    # Spec deltas: one tab each normally, but a change with several (each
    # its own file under specs/) would blow out the tab bar (it has, up to
    # 7 in practice), pushing the Quiz tab off-screen behind horizontal
    # scroll. Past the first spec file, merge them into one "specs (N)" tab
    # of collapsed toggles instead; a single spec file still gets its own
    # plain tab, unchanged.
    registry, nav, index, body = set(), [], [], []
    tab_items = []
    if specs_root is not None:
        tab_items = render_specs_tree(specs_root, gloss, registry, nav, index, body)
    spec_docs = [d for d in docs if d[0].startswith("spec-")]
    grouped_specs = len(spec_docs) > 1
    spec_group_done, first_rendered = False, True
    for prefix, title, path in docs:
        if grouped_specs and prefix.startswith("spec-"):
            if spec_group_done:
                continue
            group_title = "specs (%d)" % len(spec_docs)
            specs_payload = [(sp_prefix, sp_title, sp_path.read_text(encoding="utf-8-sig"))
                             for sp_prefix, sp_title, sp_path in spec_docs]
            body.append(render_spec_group("specs", group_title, specs_payload, gloss,
                                          registry, nav, index, active=first_rendered,
                                          diff_href=diff_href))
            tab_items.append(("specs", group_title))
            spec_group_done, first_rendered = True, False
            continue
        md = path.read_text(encoding="utf-8-sig")
        extra = ""
        if prefix == "tasks":
            extra = progress_html(*count_tasks(md))
        body.append(render_document(prefix, title, md, gloss, registry, nav,
                                    index, extra, active=first_rendered,
                                    diff_href=diff_href))
        tab_items.append((prefix, title))
        first_rendered = False

    name = change.name
    sub, legend, css = OPENSPEC_SUB, OPENSPEC_LEGEND, CSS
    if specs_root is not None:
        name = specs_root.resolve().parent.name
        sub, legend, css = SPECS_SUB, SPECS_LEGEND, CSS + SPECS_CSS
    # Substitute the fixed-template slots first and the document body last, so
    # a source document that literally contains a slot token (e.g. the text
    # "__TITLE__") cannot be rewritten by a later replace pass.
    diff_link_html = ""
    if diff_href:
        diff_link_html = ('<a class="topbar-diff" href="%s">diff review ↗</a>'
                          % html.escape(diff_href))

    # Quiz tab: appended after every real doc tab. No question text is ever
    # rendered server-side; the shell is a fixed constant, and the questions
    # travel as a base64 JSON blob the fixed JS decodes at runtime (base64
    # has no HTML-significant characters, so it needs no escaping to sit
    # inside a <script> tag).
    quiz_body_html = ""
    quiz_init_html = ""
    quiz_topbar_html = ""
    if quiz_items:
        tab_items.append(("quiz", "Quiz"))
        quiz_body_html = QUIZ_SHELL
        blob = base64.b64encode(
            json.dumps(quiz_items, ensure_ascii=False).encode("utf-8")).decode("ascii")
        quiz_init_html = ("<script>var QUIZ_B64=%s;var QUIZ_CHANGE=%s;</script>"
                          % (json.dumps(blob), json.dumps(name)))
        # The understanding gate: persistent in the topbar (visible on every
        # tab, not just Quiz), solid-filled so it reads as a status, not
        # decoration. quiz-gauge-check is the 8/8 checkmark; the amber-to-
        # green fill and the Quiz tab's dot (see render_tabs) are driven by
        # the same JS state.
        quiz_topbar_html = (
            '<span class="quiz-gauge" id="quiz-gauge">Understanding '
            '<span id="quiz-gauge-n">0</span>/<span id="quiz-gauge-d">8</span>'
            '<span class="quiz-gauge-check" id="quiz-gauge-check" hidden> ✓</span>'
            '</span>'
            '<div class="quiz-celebrate" id="quiz-celebrate" aria-hidden="true">'
            'Great work, full understanding of the first 8!</div>')

    page = (PAGE
            .replace("__CSS__", css)
            .replace("__SUB__", sub)
            .replace("__LEGEND__", legend)
            .replace("__JS__", JS)
            .replace("__QUIZINIT__", quiz_init_html)
            .replace("__QUIZTOPBAR__", quiz_topbar_html)
            .replace("__BODYCLASS__", "has-any-gloss" if gloss else "")
            .replace("__HEADING__", html.escape(name))
            .replace("__TITLE__", html.escape(name))
            .replace("__TABS__", render_tabs(tab_items))
            .replace("__NAV__", render_nav(nav))
            .replace("__DIFFLINK__", diff_link_html)
            .replace("__BODY__", "\n".join(body) + quiz_body_html))

    out_path.write_text(page, encoding="utf-8")

    # Report to stdout: the ids a gloss author keys on, and gloss coverage.
    if specs_root is not None:
        print("wrote %s (%d sections, %d tabs, specs/ layout at %s)"
              % (out_path, len(index), len(tab_items), specs_root))
        if PROGRESS is None:
            print("progress parser: not found (adopt skill missing); files shown as plain markdown")
    else:
        print("wrote %s (%d sections, %d docs)" % (out_path, len(index), len(docs)))
        if diff_href:
            print("diff page: linked (%s)" % diff_href)
        else:
            print("diff page: none (looked for %s)" % diff_page)
        if len(spec_docs) > 1:
            print("specs: merged %d files into one tab" % len(spec_docs))
        elif len(spec_docs) == 1:
            print("specs: 1 file (own tab)")
        else:
            print("specs: none")
    matched = sum(1 for sid, _ in index if sid in gloss)
    if gloss:
        print("gloss: %s (%d/%d sections matched)" % (gloss_path, matched, len(index)))
        stale = [k for k in gloss if k not in registry]
        if stale:
            print("gloss keys with no matching section: %s" % ", ".join(sorted(stale)))
    else:
        print("gloss: none (looked for %s)" % gloss_path)
    if quiz_items:
        print("quiz: %s (%d questions)" % (args.quiz, len(quiz_items)))
    else:
        print("quiz: none (pass --quiz PATH to add the Quiz tab)")
    print("section ids:")
    for sid, disp in index:
        flag = " [gloss]" if sid in gloss else ""
        print("  %s  %s%s" % (sid, disp, flag))
    return 0


if __name__ == "__main__":
    sys.exit(main())
