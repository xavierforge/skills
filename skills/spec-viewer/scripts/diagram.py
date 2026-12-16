#!/usr/bin/env python3
"""Turn a small subset of Mermaid text into inline SVG: no JavaScript, no
network, python3 stdlib only. Diagrams are small by rule (a few boxes), so a
simple layered layout is enough.

Supported:
  flowchart LR|TD|TB (or graph): nodes A, A[box], A(round), A([stadium]),
    A{decision}, A((circle)); edges -->, ---, ==> (thick, highlighted),
    -.-> (dashed), with |label| or -- label --> forms, chains A --> B --> C;
    highlighted nodes by A:::hot or "class A,B hot" (hot, changed, highlight);
    classDef and %% comments are ignored.
  stateDiagram-v2: [*] start and end, A --> B : label, state "Label" as A,
    A : label, state A <<choice>>, direction LR|TB, highlight as above.
  sequenceDiagram: participant and actor (with "as Label"), messages
    ->> -->> -> --> -x --x -) --), Note left of|right of|over A[,B],
    autonumber, rect ... end (highlights the messages inside), alt / else /
    opt / loop / end frames.
Anything else becomes the Mermaid source in a code block with a visible note;
render() never raises.

Entry points: render(source, links) for authored Mermaid text, and
render_graph(nodes, edges, direction) for graphs built in code.
"""

import html
import re
import unicodedata

FONT = 13
LINE_H = 17
PAD_X, PAD_Y = 10, 7
NODE_TEXT_W = 150
EDGE_TEXT_W = 120
HOT = {"hot", "changed", "highlight"}
MAX_BOXES, MAX_ARROWS = 8, 20

_counter = [0]


class Unsupported(Exception):
    pass


def _uid():
    _counter[0] += 1
    return "dg%d" % _counter[0]


# ---- text ------------------------------------------------------------------

def _char_w(ch):
    if unicodedata.east_asian_width(ch) in ("W", "F"):
        return FONT * 1.0
    if ch in "il.,:;|!'`":
        return FONT * 0.32
    if ch.isupper() or ch in "mwMW@%":
        return FONT * 0.72
    return FONT * 0.58


def text_w(s):
    return sum(_char_w(c) for c in s)


_TOKEN_RE = re.compile(r"\s+|[⺀-￿]|[^\s⺀-￿/_.-]+[/_.-]*|[/_.-]+")


def wrap(text, max_w):
    """Lines of text, each at most max_w wide where a break is possible."""
    out = []
    for para in text.split("\n"):
        cur = ""
        for tok in _TOKEN_RE.findall(para):
            if tok.isspace():
                cur += " " if cur else ""
                continue
            if cur.strip() and text_w((cur + tok).rstrip()) > max_w:
                out.append(cur.rstrip())
                cur = ""
            while text_w(tok) > max_w and len(tok) > 1:  # one very long token
                k = len(tok)
                while k > 1 and text_w(tok[:k]) > max_w:
                    k -= 1
                out.append(tok[:k])
                tok = tok[k:]
            cur += tok
        out.append(cur.rstrip())
    return out or [""]


def _clean_label(s):
    s = s.strip()
    if len(s) >= 2 and s[0] == s[-1] == '"':
        s = s[1:-1]
    if len(s) >= 2 and s[0] == s[-1] == "`":
        s = s[1:-1]
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    return s.replace("#quot;", '"').strip()


_LINK_ID_RE = re.compile(r"\b([EV]\d+)\b")


def _text(x, y, lines, cls="", links=None, anchor="middle"):
    """A multi-line <text> centred vertically on y, linked when it names an id."""
    top = y - (len(lines) - 1) * LINE_H / 2
    spans = "".join('<tspan x="%.1f" y="%.1f">%s</tspan>' % (x, top + i * LINE_H, html.escape(ln))
                    for i, ln in enumerate(lines))
    t = '<text class="%s" x="%.1f" y="%.1f" text-anchor="%s" dominant-baseline="central">%s</text>' % (
        cls, x, top, anchor, spans)
    if links:
        for m in _LINK_ID_RE.finditer(" ".join(lines)):
            if m.group(1) in links:
                return '<a href="%s"><title>%s</title>%s</a>' % (
                    html.escape(links[m.group(1)]), html.escape(m.group(1)), t)
    return t


def _f(v):
    return "%.1f" % v


# ---- graph model -----------------------------------------------------------

class Node:
    def __init__(self, nid, label=None, shape="box", cls=()):
        self.id, self.label, self.shape, self.cls = nid, label if label is not None else nid, shape, set(cls)


class Edge:
    def __init__(self, src, dst, label="", style="solid", arrow=True, cls=()):
        self.src, self.dst, self.label, self.style, self.arrow = src, dst, label, style, arrow
        self.cls = set(cls)


# ---- flowchart parser ------------------------------------------------------

_FLOW_HEAD_RE = re.compile(r"^(?:flowchart|graph)\s+(LR|TD|TB)\s*;?$")
_ID_RE = re.compile(r"[A-Za-z_][\w-]*")
_SHAPES = (("([", "])", "stadium"), ("((", "))", "circle"), ("[", "]", "box"),
           ("(", ")", "round"), ("{", "}", "decision"))
_LINK_RE = re.compile(
    r"\s*(?:(?P<op>-{2,}>|={2,}>|-\.+->|-{3,}|={3,}|-\.+-)\s*(?:\|(?P<lab>[^|]*)\|)?"
    r"|(?P<pre>--|==|-\.)\s+(?P<lab2>[^|]+?)\s+(?P<op2>-{2,}>|={2,}>|\.+->|-{2,}|={2,}|\.+-))\s*")


def _parse_node(s, pos, nodes, order):
    m = _ID_RE.match(s, pos)
    if not m:
        raise Unsupported("expected a node at '%s'" % s[pos:])
    nid, pos = m.group(0), m.end()
    # an id swallows a trailing '-' of a following '-->' when written A-->B
    while nid.endswith("-") and s.startswith("-", pos - 1) and len(nid) > 1:
        nid, pos = nid[:-1], pos - 1
    label, shape = None, None
    for op, cl, sh in _SHAPES:
        if s.startswith(op, pos):
            start = pos + len(op)
            if s.startswith('"', start):
                q = s.find('"', start + 1)
                if q < 0 or not s.startswith(cl, q + 1):
                    raise Unsupported("unclosed label in '%s'" % s)
                label, pos = s[start:q + 1], q + 1 + len(cl)
            else:
                end = s.find(cl, start)
                if end < 0:
                    raise Unsupported("unclosed label in '%s'" % s)
                label, pos = s[start:end], end + len(cl)
            shape = sh
            break
    cls = set()
    if s.startswith(":::", pos):
        m = _ID_RE.match(s, pos + 3)
        if not m:
            raise Unsupported("bad class in '%s'" % s)
        cls.add(m.group(0))
        pos = m.end()
    node = nodes.get(nid)
    if node is None:
        node = nodes[nid] = Node(nid)
        order.append(nid)
    if label is not None:
        node.label, node.shape = _clean_label(label), shape
    node.cls |= cls
    return nid, pos


def parse_flowchart(lines):
    m = _FLOW_HEAD_RE.match(lines[0])
    if not m:
        raise Unsupported("only 'flowchart LR' and 'flowchart TD' are drawn")
    direction = "LR" if m.group(1) == "LR" else "TD"
    nodes, order, edges = {}, [], []
    for raw in lines[1:]:
        s = raw.strip().rstrip(";").strip()
        if not s or s.startswith("%%") or s.startswith("classDef "):
            continue
        m = re.match(r"^class\s+([\w,\s-]+?)\s+([\w-]+)$", s)
        if m:
            for nid in re.split(r"\s*,\s*", m.group(1)):
                if nid not in nodes:
                    nodes[nid] = Node(nid)
                    order.append(nid)
                nodes[nid].cls.add(m.group(2))
            continue
        if re.match(r"^(subgraph|end|style|linkStyle|click|direction)\b", s):
            raise Unsupported("'%s' is outside the drawn subset" % s.split()[0])
        prev, pos = _parse_node(s, 0, nodes, order)
        while pos < len(s):
            lm = _LINK_RE.match(s, pos)
            if not lm or lm.end() == pos:
                raise Unsupported("cannot read '%s'" % s[pos:])
            op = lm.group("op") or lm.group("op2")
            label = lm.group("lab") or lm.group("lab2") or ""
            style = "thick" if "=" in op or (lm.group("pre") == "==") else (
                "dashed" if "." in op else "solid")
            nxt, pos = _parse_node(s, lm.end(), nodes, order)
            edges.append(Edge(prev, nxt, _clean_label(label), style, op.endswith(">"),
                              {"hot"} if style == "thick" else ()))
            prev = nxt
    _mark_hot(nodes)
    return [nodes[i] for i in order], edges, direction


def _mark_hot(nodes):
    for n in nodes.values():
        if n.cls & HOT:
            n.cls.add("hot")


# ---- state diagram parser --------------------------------------------------

_STATE_REF_RE = re.compile(r"^(\[\*\]|[A-Za-z_][\w-]*)(?::::([\w-]+))?$")


def parse_state(lines):
    if not re.match(r"^stateDiagram(-v2)?$", lines[0]):
        raise Unsupported("not a state diagram")
    nodes, order, edges, direction = {}, [], [], "TD"

    def ref(tok, side):
        m = _STATE_REF_RE.match(tok)
        if not m:
            raise Unsupported("cannot read state '%s'" % tok)
        nid = m.group(1)
        if nid == "[*]":
            nid = "__start" if side == "src" else "__end"
            if nid not in nodes:
                nodes[nid] = Node(nid, "", "start" if side == "src" else "end")
                order.append(nid)
            return nid
        if nid not in nodes:
            nodes[nid] = Node(nid, nid, "round")
            order.append(nid)
        if m.group(2):
            nodes[nid].cls.add(m.group(2))
        return nid

    for raw in lines[1:]:
        s = raw.strip()
        if not s or s.startswith("%%") or s.startswith("classDef "):
            continue
        m = re.match(r"^direction\s+(LR|TB|TD)$", s)
        if m:
            direction = "LR" if m.group(1) == "LR" else "TD"
            continue
        m = re.match(r"^class\s+([\w,\s-]+?)\s+([\w-]+)$", s)
        if m:
            for nid in re.split(r"\s*,\s*", m.group(1)):
                ref(nid, "src")
                nodes[nid].cls.add(m.group(2))
            continue
        m = re.match(r'^state\s+"([^"]*)"\s+as\s+([A-Za-z_][\w-]*)$', s)
        if m:
            nodes.setdefault(m.group(2), Node(m.group(2), shape="round"))
            if m.group(2) not in order:
                order.append(m.group(2))
            nodes[m.group(2)].label = _clean_label(m.group(1))
            continue
        m = re.match(r"^state\s+([A-Za-z_][\w-]*)$", s)
        if m:
            ref(m.group(1), "src")
            continue
        m = re.match(r"^state\s+([A-Za-z_][\w-]*)\s+<<choice>>$", s)
        if m:
            ref(m.group(1), "src")
            nodes[m.group(1)].shape, nodes[m.group(1)].label = "decision", ""
            continue
        m = re.match(r"^(\S+)\s*-->\s*(\S+?)\s*(?::\s*(.*))?$", s)
        if m:
            a, b = ref(m.group(1), "src"), ref(m.group(2), "dst")
            edges.append(Edge(a, b, _clean_label(m.group(3) or "")))
            continue
        m = re.match(r"^([A-Za-z_][\w-]*)\s*:\s*(.+)$", s)
        if m and not s.startswith(("state ", "note ")):
            ref(m.group(1), "src")
            nodes[m.group(1)].label = _clean_label(m.group(2))
            continue
        raise Unsupported("'%s' is outside the drawn subset" % s.split()[0])
    _mark_hot(nodes)
    for e in edges:
        if "hot" in nodes[e.src].cls and "hot" in nodes[e.dst].cls:
            e.cls.add("hot")
    return [nodes[i] for i in order], edges, direction


# ---- layered layout --------------------------------------------------------

def _measure(n):
    if n.shape in ("start", "end"):
        n.lines, n.w, n.h = [], 18, 18
        return
    n.lines = wrap(n.label, NODE_TEXT_W) if n.label else []
    tw = max([text_w(ln) for ln in n.lines] + [0])
    n.w = max(tw + 2 * PAD_X, 44)
    n.h = max(len(n.lines) * LINE_H + 2 * PAD_Y, 30)
    if n.shape == "decision":
        n.w += 24
        if not n.lines:
            n.w = n.h = 26
    if n.shape == "circle":
        n.w = n.h = max(n.w, n.h)


def layout(nodes, edges, direction):
    """Place nodes in layers; returns (width, height, routed edges)."""
    by = {n.id: n for n in nodes}
    for n in nodes:
        _measure(n)
    # 1. break cycles: a DFS back edge is reversed for layering only
    succ = {n.id: [] for n in nodes}
    for e in edges:
        if e.src != e.dst:
            succ[e.src].append(e)
    state, back = {}, set()

    def dfs(v):
        state[v] = 1
        for e in succ[v]:
            if state.get(e.dst) == 1:
                back.add(id(e))
            elif e.dst not in state:
                dfs(e.dst)
        state[v] = 2

    for n in nodes:
        if n.id not in state:
            dfs(n.id)
    fwd = [(e, (e.dst, e.src) if id(e) in back else (e.src, e.dst)) for e in edges if e.src != e.dst]
    # 2. layer = longest path from a source
    layer = {n.id: 0 for n in nodes}
    for _ in range(len(nodes)):
        changed = False
        for _, (a, b) in fwd:
            if layer[b] < layer[a] + 1:
                layer[b], changed = layer[a] + 1, True
        if not changed:
            break
    # 3. dummy nodes for edges spanning several layers
    chains = []
    for e, (a, b) in fwd:
        chain = [a]
        for k in range(layer[a] + 1, layer[b]):
            d = Node("__d%d_%d" % (len(chains), k), "", "dummy")
            d.lines, d.w, d.h = [], 8, 8
            by[d.id] = d
            layer[d.id] = k
            chain.append(d.id)
        chain.append(b)
        chains.append((e, chain))
    nl = max(layer.values()) + 1 if layer else 1
    layers = [[] for _ in range(nl)]
    for nid in list(n.id for n in nodes) + [i for _, ch in chains for i in ch[1:-1]]:
        layers[layer[nid]].append(nid)
    # 4. order: barycenter sweeps
    up = {i: [] for i in by}
    down = {i: [] for i in by}
    for _, ch in chains:
        for a, b in zip(ch, ch[1:]):
            down[a].append(b)
            up[b].append(a)
    for sweep in range(4):
        rng = range(1, nl) if sweep % 2 == 0 else range(nl - 2, -1, -1)
        for li in rng:
            ref = layers[li - 1] if sweep % 2 == 0 else layers[li + 1]
            pos = {v: k for k, v in enumerate(ref)}
            nb = up if sweep % 2 == 0 else down

            def key(v, cur=layers[li]):
                ps = [pos[u] for u in nb[v] if u in pos]
                return (sum(ps) / len(ps)) if ps else cur.index(v)
            layers[li] = sorted(layers[li], key=key)
    # 5. coordinates: rank axis (across layers) and cross axis (within one)
    lr = direction == "LR"

    def rank_size(n):
        return n.w if lr else n.h

    def cross_size(n):
        return n.h if lr else n.w

    # Edge labels sit on the first segment of their chain: in the middle for
    # a lone edge, toward the far end when edges fan out from one node and
    # toward the near end when they fan in, where neighbours are further
    # apart. Layer gaps (rank axis) and spacing inside a layer (cross axis)
    # grow until the labels fit.
    outs, ins = {}, {}
    for _, ch in chains:
        outs[ch[0]] = outs.get(ch[0], 0) + 1
        ins[ch[1]] = ins.get(ch[1], 0) + 1
    gap_need = [40.0] * nl
    spacing = [26.0 if lr else 22.0] * nl  # minimum centre distance, raised below
    min_cross = [min([cross_size(by[v]) for v in L] + [0]) for L in layers]
    for e, ch in chains:
        e.lines = wrap(e.label, EDGE_TEXT_W) if e.label else []
        e.t = 0.5
        if not e.lines:
            continue
        lw = max(text_w(ln) for ln in e.lines) + 8
        lh = len(e.lines) * LINE_H + 2
        along, across = (lw, lh) if lr else (lh, lw)
        fo, fi = outs[ch[0]], ins[ch[1]]
        e.t = 0.62 if fo > 1 and fo >= fi else (0.38 if fi > 1 else 0.5)
        li = layer[ch[0]]
        gap_need[li] = max(gap_need[li], (along / 2 + 8) / min(e.t, 1 - e.t))
        if e.t > 0.5:
            spacing[li + 1] = max(spacing[li + 1], (across + 8) / e.t)
        elif e.t < 0.5:
            spacing[li] = max(spacing[li], (across + 8) / (1 - e.t))
    thick = [max([rank_size(by[v]) for v in L] + [0]) for L in layers]
    rank_pos, acc = [], 16.0
    for li in range(nl):
        rank_pos.append(acc + thick[li] / 2)
        acc += thick[li] + (gap_need[li] if li < nl - 1 else 0)
    rank_total = acc + 16
    base_gap = 26 if lr else 22
    gaps = [max(base_gap, spacing[li] - min_cross[li]) for li in range(nl)]
    lens = [sum(cross_size(by[v]) for v in L) + gaps[li] * (len(L) - 1) for li, L in enumerate(layers)]
    cross_total = max(lens + [0]) + 32
    for li, L in enumerate(layers):
        c = (cross_total - lens[li]) / 2
        for v in L:
            n = by[v]
            mid = c + cross_size(n) / 2
            n.x, n.y = (rank_pos[li], mid) if lr else (mid, rank_pos[li])
            c += cross_size(n) + gaps[li]
    W, H = (rank_total, cross_total) if lr else (cross_total, rank_total)
    # 6. route: points through the chain, clipped at both boxes; a second
    # edge between the same two nodes runs beside the first, label shifted
    pair_seen = {}
    routed = []
    for e, ch in chains:
        key = tuple(sorted((ch[0], ch[-1])))
        k = len(pair_seen.setdefault(key, []))
        sign = 1 if k % 2 else -1
        off = sign * 10 * ((k + 1) // 2)
        pts = [[by[v].x, by[v].y] for v in ch]
        if off:
            for p in pts:
                p[1 if lr else 0] += off
        pts[0] = _clip(by[ch[0]], pts[0], pts[1])
        pts[-1] = _clip(by[ch[-1]], pts[-1], pts[-2])
        t = e.t
        at = [pts[0][0] + (pts[1][0] - pts[0][0]) * t, pts[0][1] + (pts[1][1] - pts[0][1]) * t]
        if k and e.lines:
            prev = [x for x in pair_seen[key] if x]
            shift = sum(prev) / 2 + (len(e.lines) * LINE_H + 2 if lr else max(text_w(ln) for ln in e.lines) + 8) / 2 + 4
            at[1 if lr else 0] += sign * shift
        pair_seen[key].append((len(e.lines) * LINE_H + 2 if lr else max(text_w(ln) for ln in e.lines) + 8)
                              if e.lines else 0)
        if id(e) in back:
            pts = pts[::-1]
        routed.append((e, pts, tuple(at)))
    for e in edges:
        if e.src == e.dst:
            n = by[e.src]
            e.lines = wrap(e.label, EDGE_TEXT_W) if e.label else []
            x, y = n.x + n.w / 2, n.y
            pts = [[x, y - 6], [x + 22, y - 18], [x + 22, y + 18], [x, y + 6]]
            routed.append((e, pts, (x + 30 + (max([text_w(l) for l in e.lines] + [0]) / 2), y)))
            W = max(W, x + 40 + max([text_w(l) for l in e.lines] + [0]))
    return W, H, routed


def _clip(n, p, toward):
    """The point on n's outline on the way from its centre to toward."""
    if n.shape == "dummy":
        return p
    cx, cy = p
    dx, dy = toward[0] - cx, toward[1] - cy
    if dx == 0 and dy == 0:
        return p
    if n.shape in ("start", "end", "circle"):
        r = n.w / 2
        d = (dx * dx + dy * dy) ** 0.5
        return [cx + dx / d * r, cy + dy / d * r]
    t = min((n.w / 2) / abs(dx) if dx else 1e9, (n.h / 2) / abs(dy) if dy else 1e9)
    return [cx + dx * t, cy + dy * t]


# ---- SVG output ------------------------------------------------------------

def _defs(uid):
    return ('<defs>'
            '<marker id="%s-a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
            'markerHeight="7" orient="auto-start-reverse"><path class="dg-ah" d="M0,0L10,5L0,10z"/></marker>'
            '<marker id="%s-h" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" '
            'markerHeight="6" orient="auto-start-reverse"><path class="dg-ah-hot" d="M0,0L10,5L0,10z"/></marker>'
            '</defs>') % (uid, uid)


def _svg(uid, W, H, inner, label, x0=0, y0=0):
    return ('<svg class="dg" xmlns="http://www.w3.org/2000/svg" viewBox="%d %d %d %d" width="%d" '
            'role="img" aria-label="%s">%s%s</svg>') % (
        round(x0), round(y0), round(W), round(H), round(W), html.escape(label), _defs(uid), inner)


def _node_svg(n, links):
    cls = " ".join(["dg-n"] + ["dg-" + c for c in sorted(n.cls)])
    x, y, w, h = n.x, n.y, n.w, n.h
    if n.shape == "start":
        shape = '<circle class="dg-start" cx="%s" cy="%s" r="8"/>' % (_f(x), _f(y))
    elif n.shape == "end":
        shape = ('<circle class="dg-endring" cx="%s" cy="%s" r="9"/>'
                 '<circle class="dg-start" cx="%s" cy="%s" r="5"/>') % (_f(x), _f(y), _f(x), _f(y))
    elif n.shape == "decision":
        k = min(12, w / 2)
        pts = [(x - w / 2, y), (x - w / 2 + k, y - h / 2), (x + w / 2 - k, y - h / 2), (x + w / 2, y),
               (x + w / 2 - k, y + h / 2), (x - w / 2 + k, y + h / 2)]
        shape = '<polygon points="%s"/>' % " ".join("%s,%s" % (_f(a), _f(b)) for a, b in pts)
    elif n.shape == "circle":
        shape = '<circle cx="%s" cy="%s" r="%s"/>' % (_f(x), _f(y), _f(w / 2))
    else:
        r = {"round": 8, "stadium": h / 2}.get(n.shape, 3)
        shape = '<rect x="%s" y="%s" width="%s" height="%s" rx="%s"/>' % (
            _f(x - w / 2), _f(y - h / 2), _f(w), _f(h), _f(r))
    text = _text(x, y, n.lines, "dg-t", links) if n.lines else ""
    return '<g class="%s">%s%s</g>' % (cls, shape, text)


def _edge_svg(uid, e, pts):
    hot = "hot" in e.cls or e.style == "thick"
    cls = "dg-e" + (" dg-e-hot" if hot else "") + (" dg-e-dash" if e.style == "dashed" else "")
    if len(pts) == 4 and e.src == e.dst:
        d = "M%s,%s C%s,%s %s,%s %s,%s" % tuple(_f(v) for p in pts for v in p)
    else:
        d = "M" + " L".join("%s,%s" % (_f(p[0]), _f(p[1])) for p in pts)
    marker = ' marker-end="url(#%s-%s)"' % (uid, "h" if hot else "a") if e.arrow else ""
    return '<path class="%s" d="%s"%s/>' % (cls, d, marker)


def _label_svg(lines, at, links, cls="dg-el"):
    if not lines:
        return ""
    w = max(text_w(ln) for ln in lines) + 8
    h = len(lines) * LINE_H + 2
    x, y = at
    return ('<rect class="dg-lb" x="%s" y="%s" width="%s" height="%s" rx="3"/>%s'
            % (_f(x - w / 2), _f(y - h / 2), _f(w), _f(h), _text(x, y, lines, cls, links)))


def render_graph(nodes, edges, direction="LR", links=None, label="diagram"):
    """SVG for a graph built in code (Node and Edge lists)."""
    W, H, routed = layout(nodes, edges, direction)
    # bounds of everything drawn, since a shifted label may leave the layout box
    xs = [0, W] + [v for n in nodes for v in (n.x - n.w / 2, n.x + n.w / 2)]
    ys = [0, H] + [v for n in nodes for v in (n.y - n.h / 2, n.y + n.h / 2)]
    for e, pts, (x, y) in routed:
        if e.lines:
            w2 = (max(text_w(ln) for ln in e.lines) + 8) / 2
            h2 = (len(e.lines) * LINE_H + 2) / 2
            xs += [x - w2 - 8, x + w2 + 8]
            ys += [y - h2 - 8, y + h2 + 8]
    x0, y0 = min(xs), min(ys)
    W, H = max(xs) - x0, max(ys) - y0
    uid = _uid()
    parts = [_edge_svg(uid, e, pts) for e, pts, _ in routed]
    parts += [_node_svg(n, links) for n in nodes]
    parts += [_label_svg(e.lines, at, links) for e, _, at in routed]
    return _svg(uid, W, H, "".join(parts), label, x0, y0)


# ---- sequence diagram ------------------------------------------------------

_PID = r"(\w+(?:-\w+)*)"
_MSG_RE = re.compile(r"^" + _PID + r"\s*(-->>|->>|--x|-x|--\)|-\)|-->|->)\s*" + _PID + r"\s*:\s*(.*)$")
_NOTE_RE = re.compile(r"^[Nn]ote\s+(left of|right of|over)\s+" + _PID + r"(?:\s*,\s*" + _PID + r")?\s*:\s*(.*)$")
_PART_RE = re.compile(r"^(participant|actor)\s+" + _PID + r"(?:\s+as\s+(.+))?$")
_FRAME_RE = re.compile(r"^(alt|opt|loop|else|rect)\b\s*(.*)$")


def parse_sequence(lines):
    parts, order, items, auto = {}, [], [], False
    stack = []

    def part(pid):
        if pid not in parts:
            parts[pid] = pid
            order.append(pid)

    for raw in lines[1:]:
        s = raw.strip()
        if not s or s.startswith("%%"):
            continue
        if s == "autonumber":
            auto = True
            continue
        m = _PART_RE.match(s)
        if m:
            part(m.group(2))
            if m.group(3):
                parts[m.group(2)] = _clean_label(m.group(3))
            continue
        m = _MSG_RE.match(s)
        if m:
            part(m.group(1))
            part(m.group(3))
            items.append(("msg", m.group(1), m.group(3), m.group(2), _clean_label(m.group(4)),
                          any(f == "rect" for f, _ in stack)))
            continue
        m = _NOTE_RE.match(s)
        if m:
            part(m.group(2))
            if m.group(3):
                part(m.group(3))
            items.append(("note", m.group(1), m.group(2), m.group(3), _clean_label(m.group(4))))
            continue
        m = _FRAME_RE.match(s)
        if m:
            if m.group(1) == "else":
                if not stack or stack[-1][0] != "alt":
                    raise Unsupported("'else' outside 'alt'")
                items.append(("else", _clean_label(m.group(2)), len(stack)))
            else:
                stack.append((m.group(1), len(items)))
                items.append(("open", m.group(1), _clean_label(m.group(2)), len(stack)))
            continue
        if s == "end":
            if not stack:
                raise Unsupported("'end' without an open block")
            stack.pop()
            items.append(("close", len(stack) + 1))
            continue
        raise Unsupported("'%s' is outside the drawn subset" % s.split()[0])
    if stack:
        raise Unsupported("'%s' block is never closed" % stack[-1][0])
    if not order:
        raise Unsupported("no participants")
    return parts, order, items, auto


def render_sequence(parsed, links=None, label="sequence diagram"):
    parts, order, items, auto = parsed
    col = {p: i for i, p in enumerate(order)}
    plines = {p: wrap(parts[p], 120) for p in order}
    pw = {p: max(max(text_w(ln) for ln in plines[p]) + 2 * PAD_X, 60) for p in order}
    ph = max(len(plines[p]) for p in order) * LINE_H + 2 * PAD_Y
    n = len(order)
    gaps = [max(pw[order[i]] / 2 + pw[order[i + 1]] / 2 + 30, 110) for i in range(n - 1)]
    left_m, right_m = 20.0, 20.0
    num = 0
    for it in items:
        if it[0] == "msg":
            num += 1
            text = ("%d. " % num if auto else "") + it[4]
            ls = wrap(text, 200)
            need = max(text_w(ln) for ln in ls) + 24
            a, b = sorted((col[it[1]], col[it[2]]))
            if a == b:
                need += 30
                if a == n - 1:
                    right_m = max(right_m, need)
                else:
                    gaps[a] = max(gaps[a], need)
            else:
                span = sum(gaps[a:b])
                if span < need:
                    for k in range(a, b):
                        gaps[k] += (need - span) / (b - a)
        elif it[0] == "note" and it[1] != "over":
            ls = wrap(it[4], 160)
            need = max(text_w(ln) for ln in ls) + 2 * PAD_X + 16
            c = col[it[2]]
            if it[1] == "right of":
                if c == n - 1:
                    right_m = max(right_m, need)
                else:
                    gaps[c] = max(gaps[c], need + pw[order[c + 1]] / 2)
            else:
                if c == 0:
                    left_m = max(left_m, need)
                else:
                    gaps[c - 1] = max(gaps[c - 1], need + pw[order[c - 1]] / 2)
    xs = [left_m + pw[order[0]] / 2]
    for g in gaps:
        xs.append(xs[-1] + g)
    W = xs[-1] + pw[order[-1]] / 2 + right_m
    X = {p: xs[col[p]] for p in order}
    uid = _uid()
    back, front = [], []
    y = 12 + ph + 18
    frames, num = [], 0
    for it in items:
        kind = it[0]
        if kind == "msg":
            num += 1
            _, a, b, op, text, hot = it
            text = ("%d. " % num if auto else "") + text
            ls = wrap(text, 200)
            lh = len(ls) * LINE_H
            dashed = op.startswith("--")
            cls = "dg-e" + (" dg-e-hot" if hot else "") + (" dg-e-dash" if dashed else "")
            tip = op[-1] if op[-1] in "x)" else (">" if op.endswith(">>") else "")
            marker = ' marker-end="url(#%s-%s)"' % (uid, "h" if hot else "a") if tip in (">", ")") else ""
            if a == b:
                x = X[a]
                front.append(_text(x + 34, y + lh / 2, ls, "dg-el", links, "start"))
                ay = y + max(lh, 6) + 4
                front.append('<path class="%s" d="M%s,%s C%s,%s %s,%s %s,%s"%s/>' % (
                    cls, _f(x), _f(ay), _f(x + 30), _f(ay), _f(x + 30), _f(ay + 20), _f(x + 2), _f(ay + 20), marker))
                y = ay + 34
            else:
                x1, x2 = X[a], X[b]
                front.append(_text((x1 + x2) / 2, y + lh / 2, ls, "dg-el", links))
                ay = y + lh + 6
                end = x2 - 2 if x2 > x1 else x2 + 2
                front.append('<path class="%s" d="M%s,%s L%s,%s"%s/>' % (cls, _f(x1), _f(ay), _f(end), _f(ay), marker))
                if tip == "x":
                    front.append('<path class="dg-e" d="M%s,%s L%s,%s M%s,%s L%s,%s"/>' % (
                        _f(end - 5), _f(ay - 5), _f(end + 5), _f(ay + 5), _f(end - 5), _f(ay + 5), _f(end + 5), _f(ay - 5)))
                y = ay + 16
            if hot:
                for fr in frames:
                    if fr["kind"] == "rect" and "end" not in fr:
                        fr["cols"] |= {col[a], col[b]}
        elif kind == "note":
            _, where, a, b, text = it
            ls = wrap(text, 160)
            w = max(text_w(ln) for ln in ls) + 2 * PAD_X
            h = len(ls) * LINE_H + 2 * PAD_Y
            if where == "over":
                xa, xb = X[a], X[b] if b else X[a]
                lo, hi = min(xa, xb), max(xa, xb)
                w = max(w, hi - lo + 40)
                cx = (lo + hi) / 2
            elif where == "right of":
                cx = X[a] + 10 + w / 2
            else:
                cx = X[a] - 10 - w / 2
            front.append('<rect class="dg-note" x="%s" y="%s" width="%s" height="%s" rx="2"/>' % (
                _f(cx - w / 2), _f(y), _f(w), _f(h)))
            front.append(_text(cx, y + h / 2, ls, "dg-t", links))
            y += h + 12
        elif kind == "open":
            frames.append({"kind": it[1], "label": it[2], "depth": it[3], "y": y, "cols": set(),
                           "elses": []})
            y += 8 if it[1] == "rect" else 30
        elif kind == "else":
            fr = next(f for f in reversed(frames) if f["kind"] == "alt" and "end" not in f)
            fr["elses"].append((y, it[1]))
            y += 28
        elif kind == "close":
            fr = next(f for f in reversed(frames) if "end" not in f)
            fr["end"] = y
            y += 10
    H = y + 6
    for fr in frames:
        d = fr["depth"] - 1
        if fr["kind"] == "rect":
            cols = fr["cols"] or set(range(n))
            x1 = min(xs[c] for c in cols) - 34 + 4 * d
            x2 = max(xs[c] for c in cols) + 34 - 4 * d
            back.append('<rect class="dg-hotband" x="%s" y="%s" width="%s" height="%s" rx="4"/>' % (
                _f(x1), _f(fr["y"] - 4), _f(x2 - x1), _f(fr["end"] - fr["y"] + 4)))
            continue
        x1 = xs[0] - pw[order[0]] / 2 + 6 * d
        x2 = xs[-1] + pw[order[-1]] / 2 - 6 * d
        x1, x2 = min(x1, 8 + 6 * d), max(x2, W - 8 - 6 * d)
        back.append('<rect class="dg-frame" x="%s" y="%s" width="%s" height="%s"/>' % (
            _f(x1), _f(fr["y"]), _f(x2 - x1), _f(fr["end"] - fr["y"])))
        tag = fr["kind"]
        front.append('<text class="dg-ft" x="%s" y="%s" dominant-baseline="central">%s%s</text>' % (
            _f(x1 + 6), _f(fr["y"] + 11), html.escape(tag),
            (' <tspan class="dg-fl">[%s]</tspan>' % html.escape(fr["label"])) if fr["label"] else ""))
        for ey, el in fr["elses"]:
            back.append('<path class="dg-e dg-e-dash" d="M%s,%s L%s,%s"/>' % (_f(x1), _f(ey), _f(x2), _f(ey)))
            front.append('<text class="dg-ft" x="%s" y="%s" dominant-baseline="central">else%s</text>' % (
                _f(x1 + 6), _f(ey + 11),
                (' <tspan class="dg-fl">[%s]</tspan>' % html.escape(el)) if el else ""))
    life = "".join('<path class="dg-life" d="M%s,%s L%s,%s"/>' % (_f(X[p]), _f(12 + ph), _f(X[p]), _f(H - 4))
                   for p in order)
    boxes = "".join(
        '<g class="dg-n"><rect x="%s" y="12" width="%s" height="%s" rx="3"/>%s</g>' % (
            _f(X[p] - pw[p] / 2), _f(pw[p]), _f(ph), _text(X[p], 12 + ph / 2, plines[p], "dg-t", links))
        for p in order)
    return _svg(uid, W, H, "".join(back) + life + boxes + "".join(front), label)


# ---- entry point -----------------------------------------------------------

def fallback(source, reason):
    return ('<div class="dg-fallback"><div class="note">Diagram not drawn: %s. '
            'Shown as Mermaid source.</div><pre><code>%s</code></pre></div>'
            % (html.escape(reason), html.escape(source.strip("\n"), quote=False)))


def _size_note(boxes, arrows):
    over = []
    if boxes > MAX_BOXES:
        over.append("%d boxes (at most %d)" % (boxes, MAX_BOXES))
    if arrows > MAX_ARROWS:
        over.append("%d arrows (at most %d)" % (arrows, MAX_ARROWS))
    return ('<p class="dg-over">Larger than the diagram rule allows: %s; split it into a series.</p>'
            % ", ".join(over)) if over else ""


def render(source, links=None):
    """Inline SVG (plus a size note when over the rule) for Mermaid source in
    the subset, or the source in a code block with a note. Never raises."""
    lines = [ln for ln in source.replace("\r\n", "\n").split("\n")]
    body = [ln for ln in lines if ln.strip() and not ln.strip().startswith("%%")]
    if not body:
        return fallback(source, "the block is empty")
    head = body[0].strip()
    try:
        if head == "sequenceDiagram":
            parsed = parse_sequence([head] + body[1:])
            msgs = sum(1 for it in parsed[2] if it[0] == "msg")
            return render_sequence(parsed, links) + _size_note(len(parsed[1]), msgs)
        if head.startswith("stateDiagram"):
            nodes, edges, direction = parse_state([head] + body[1:])
        elif head.startswith(("flowchart", "graph")):
            nodes, edges, direction = parse_flowchart([head] + body[1:])
        else:
            raise Unsupported("'%s' diagrams are outside the drawn subset" % head.split()[0])
        if not nodes:
            raise Unsupported("no nodes")
        boxes = sum(1 for n in nodes if n.shape not in ("start", "end"))
        return render_graph(nodes, edges, direction, links) + _size_note(boxes, len(edges))
    except Unsupported as exc:
        return fallback(source, str(exc))
    except Exception as exc:  # a renderer bug must never take the page down
        return fallback(source, "renderer error (%s: %s)" % (type(exc).__name__, exc))
