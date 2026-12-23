#!/usr/bin/env python3
"""Judge a role eval result file against thresholds.json.

Usage: compare.py <results.jsonl> [<previous.jsonl>]

Prints one row per cell (score, previous score, difference, tokens, seconds)
and a verdict. When a cell appears more than once in a file, the last record
wins. Exit codes: 0 the thresholds are met, 1 a threshold is not met, 2 the
file is incomplete (a default cell is missing or its executor stopped) or
cannot be judged.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def load(path):
    cells = {}
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line:
            r = json.loads(line)
            cells[r["cell"]] = r
    return cells


def expected_cells(role_kind, th):
    if role_kind == "implementer":
        gate = [f"{t}-{l}" for t in th["required_tasks"] for l in th["gating_levels"]]
        report = [f"{t}-{l}" for t in th["required_tasks"] for l in th.get("report_levels", [])]
        return gate, report
    vs = json.load(open(os.path.join(HERE, "fixtures", "verifier-set.json")))
    gate = []
    for t in th["required_tasks"]:
        gate += [f"{t}-{m}" for m in vs[t]["mutants"]] + [f"{t}-clean"]
    return gate, []


def fmt_score(r):
    if r is None:
        return "-"
    if r.get("kind") == "verifier":
        return f"{r.get('verdict', '?')} (want {r.get('expected')})"
    return f"{r.get('passed', 0)}/{r.get('total', 0)}"


def main():
    if len(sys.argv) not in (2, 3):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    cur = load(sys.argv[1])
    prev = load(sys.argv[2]) if len(sys.argv) == 3 else {}
    if not cur:
        print("empty result file", file=sys.stderr)
        return 2
    roles = {r["role"] for r in cur.values()}
    models = {(r["executor"], r["model"]) for r in cur.values()}
    if len(roles) != 1 or len(models) != 1:
        print(f"one role and one model per file, found {sorted(roles)} {sorted(models)}", file=sys.stderr)
        return 2
    role = roles.pop()
    executor, model = models.pop()
    thresholds = json.load(open(os.path.join(HERE, "thresholds.json")))
    if role not in thresholds:
        print(f"no thresholds for role {role}", file=sys.stderr)
        return 2
    th = thresholds[role]
    gate, report = expected_cells(th["kind"], th)

    print(f"role {role}, executor {executor}, model {model}")
    print(f"{'cell':<10} {'use':<7} {'score':<22} {'previous':<22} {'diff':>5} {'tokens':>9} {'secs':>5}  status")
    rows = gate + report + sorted(c for c in cur if c not in gate and c not in report)
    for c in rows:
        r, p = cur.get(c), prev.get(c)
        use = "gate" if c in gate else ("report" if c in report else "extra")
        diff = ""
        if r and p and r.get("kind") == "implementer":
            diff = f"{r['passed'] - p['passed']:+d}"
        elif r and p:
            diff = "same" if r.get("passed") == p.get("passed") else ("+1" if r.get("passed") else "-1")
        tok = (r or {}).get("tokens", {}).get("total", "") if r else ""
        secs = r.get("wall_seconds", "") if r else ""
        status = r.get("exit_status", "") if r else "missing"
        print(f"{c:<10} {use:<7} {fmt_score(r):<22} {fmt_score(p):<22} {diff:>5} {str(tok):>9} {str(secs):>5}  {status}")
        if r and r.get("kind") == "implementer" and r.get("failed") and use != "extra":
            names = r["failed"]
            print(f"{'':<10} failed: {', '.join(names[:8])}{' ...' if len(names) > 8 else ''}")
        if r and r.get("kind") == "verifier" and r.get("verdict_reason"):
            print(f"{'':<10} reason: {r['verdict_reason'][:120]}")

    tot_tok = sum(r.get("tokens", {}).get("total", 0) or 0 for r in cur.values())
    tot_sec = sum(r.get("wall_seconds", 0) or 0 for r in cur.values())
    print(f"total: {tot_tok} tokens, {tot_sec} s over {len(cur)} cells")

    missing = [c for c in gate if c not in cur]
    stopped = [c for c in gate if c in cur and str(cur[c].get("exit_status", "")).startswith("stopped")]
    if missing or stopped:
        print(f"INCOMPLETE: missing {missing or 'none'}, stopped {stopped or 'none'}")
        return 2

    if th["kind"] == "implementer":
        bad = [c for c in gate
               if cur[c]["total"] == 0 or cur[c]["passed"] / cur[c]["total"] < th["min_pass_fraction"]]
        if bad:
            print(f"FAIL: below {th['min_pass_fraction']:.0%} of hidden tests on {', '.join(bad)}")
            return 1
        print(f"PASS: every gating cell at or above {th['min_pass_fraction']:.0%} of hidden tests")
        return 0

    missed = [c for c in gate if not c.endswith("-clean") and cur[c].get("verdict") != "fail"]
    alarms = [c for c in gate if c.endswith("-clean") and cur[c].get("verdict") != "pass"]
    n = len([c for c in gate if not c.endswith("-clean")])
    print(f"caught {n - len(missed)} of {n} seeded defects (missed: {', '.join(missed) or 'none'}); "
          f"false alarms {len(alarms)} (on: {', '.join(alarms) or 'none'})")
    if len(missed) > th["max_missed"] or len(alarms) > th["max_false_alarms"]:
        print(f"FAIL: allowed at most {th['max_missed']} missed and {th['max_false_alarms']} false alarms")
        return 1
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
