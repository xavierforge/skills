#!/usr/bin/env python3
"""Helpers for run_role_eval.sh: everything that parses something.

Subcommands (all print to stdout, exit 0 unless noted):
  resolve <repo> <role> <executor>
      Read the role's source file and print shell assignments:
      ROLE_KIND (implementer|verifier|none), ROLE_FILE, ROLE_MODEL,
      ROLE_EFFORT, ROLE_TOOLS, ROLE_DISALLOWED. Writes the role's
      instructions (frontmatter-free body, or developer_instructions) to the
      file named by $ROLE_BODY_OUT when that variable is set.
  cells <repo> <kind> <tasks> <levels> <smoke 0|1>
      Print one cell per line: "<task> <level> <variant>" where variant is
      "-" for an implementer cell, a mutant id or "clean" for a verifier cell.
  build <repo> <task> <dest> <variant>
      Make a working copy of the fixture crate at <dest> with one git commit
      "base". variant "-" leaves it at base; "clean" applies the reference
      patch uncommitted; a mutant id applies the reference patch plus the
      mutant's edits, uncommitted.
  prompt <repo> <kind> <task> <workdir> <brief> <body_file>
      Print the executor prompt: role instructions, then the filled template.
  limits <executor> <stream_file>
      Exit 0 and print the event when the stream holds a hard limit or auth
      failure, exit 2 on a soft usage warning, exit 1 when clean.
  usage <executor> <stream_file>
      Print a JSON object of token counts (empty object when unknown).
  final <executor> <stream_file> [last_message_file]
      Print the executor's closing message.
  verdict <final_file>
      Print "<pass|fail|none>\t<reason>" from the last VERDICT line.
  record ...  (see main) build one JSON result line.
"""
import json
import os
import re
import shutil
import subprocess
import sys

ROLES = {
    # role name -> (kind, claude file stem, codex file stem)
    "too-te": ("implementer", "too-te", "too-te"),
    "sai-hu": ("implementer", "sai-hu", "sai-hu"),
    "kiam-tsa": ("verifier", "kiam-tsa", "kiam-tsa"),
    "Explore": ("none", "Explore", "explore"),
    "explore": ("none", "Explore", "explore"),
}


def sh_quote(s):
    return "'" + str(s).replace("'", "'\\''") + "'"


def frontmatter(path):
    text = open(path, encoding="utf-8").read()
    m = re.match(r"---\n(.*?)\n---\n?(.*)", text, re.S)
    if not m:
        raise SystemExit(f"no frontmatter in {path}")
    fields = {}
    for line in m.group(1).splitlines():
        if line.startswith("#") or ":" not in line:
            continue
        k, v = line.split(":", 1)
        fields[k.strip()] = v.strip()
    return fields, m.group(2)


def resolve(repo, role, executor):
    if role not in ROLES:
        raise SystemExit(f"unknown role '{role}' (known: too-te, sai-hu, kiam-tsa, Explore)")
    kind, cstem, xstem = ROLES[role]
    model = effort = tools = disallowed = ""
    if executor == "claude":
        path = os.path.join(repo, "agents", "claude", cstem + ".md")
        f, body = frontmatter(path)
        model = f.get("model", "")
        effort = f.get("effort", "")
        tools = ",".join(t.strip() for t in f.get("tools", "").split(",") if t.strip())
        disallowed = ",".join(t.strip() for t in f.get("disallowedTools", "").split(",") if t.strip())
    else:
        import tomllib
        path = os.path.join(repo, "agents", "codex", xstem + ".toml")
        d = tomllib.load(open(path, "rb"))
        model = d.get("model", "")
        effort = d.get("model_reasoning_effort", "")
        body = d.get("developer_instructions", "")
    out = os.environ.get("ROLE_BODY_OUT")
    if out:
        open(out, "w", encoding="utf-8").write(body.strip() + "\n")
    for k, v in (("ROLE_KIND", kind), ("ROLE_FILE", os.path.relpath(path, repo)),
                 ("ROLE_MODEL", model), ("ROLE_EFFORT", effort),
                 ("ROLE_TOOLS", tools), ("ROLE_DISALLOWED", disallowed)):
        print(f"{k}={sh_quote(v)}")


def cells(repo, kind, tasks, levels, smoke):
    tasks = [t for t in tasks.split(",") if t]
    levels = [l for l in levels.split(",") if l]
    if kind == "implementer":
        if smoke == "1":
            print("T2 L2 -")
            return
        for t in tasks:
            for l in levels:
                print(f"{t} {l} -")
    elif kind == "verifier":
        vs = json.load(open(os.path.join(repo, "evals", "roles", "fixtures", "verifier-set.json")))
        if smoke == "1":
            t = "T2"
            print(f"{t} {vs[t]['brief']} {vs[t]['mutants'][0]}")
            return
        for t in tasks:
            for m in vs[t]["mutants"]:
                print(f"{t} {vs[t]['brief']} {m}")
            for _ in range(vs[t].get("clean", 1)):
                print(f"{t} {vs[t]['brief']} clean")
    else:
        raise SystemExit(f"no cells for kind {kind}")


def git(dest, *args):
    subprocess.run(["git", "-C", dest, "-c", "user.name=harness",
                    "-c", "user.email=harness@localhost", *args],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def build(repo, task, dest, variant):
    fx = os.path.join(repo, "evals", "roles", "fixtures")
    if os.path.exists(dest):
        raise SystemExit(f"already exists: {dest}")
    shutil.copytree(os.path.join(fx, "relay"), dest,
                    ignore=shutil.ignore_patterns("target", ".git"))
    git(dest, "init", "-q")
    git(dest, "add", "-A")
    git(dest, "commit", "-qm", "base")
    if variant == "-":
        return
    git(dest, "apply", os.path.join(fx, "reference", task + ".patch"))
    if variant == "clean":
        return
    muts = {m["id"]: m for m in json.load(open(os.path.join(fx, "mutants.json")))[task]}
    if variant not in muts:
        raise SystemExit(f"unknown mutant {variant} for {task}")
    for e in muts[variant]["edits"]:
        p = os.path.join(dest, e["path"])
        s = open(p, encoding="utf-8").read()
        if s.count(e["old"]) != 1:
            raise SystemExit(f"mutant {variant}: edit anchor not unique in {e['path']}")
        open(p, "w", encoding="utf-8").write(s.replace(e["old"], e["new"]))


def task_title(brief):
    first = open(brief, encoding="utf-8").readline()
    return re.sub(r"^#\s*Task:\s*", "", first).strip()


def prompt(repo, kind, task, workdir, brief, body_file):
    tpl_name = "implementer.md" if kind == "implementer" else "verifier.md"
    tpl = open(os.path.join(repo, "evals", "roles", "prompts", tpl_name), encoding="utf-8").read()
    tpl = tpl.split("\n---\n", 1)[1].lstrip("\n")  # drop the template's own header
    tpl = (tpl.replace("{{TASK}}", task_title(brief))
              .replace("{{WORKDIR}}", workdir).replace("{{BRIEF}}", brief))
    body = open(body_file, encoding="utf-8").read().strip()
    sys.stdout.write("## Role instructions\n\n" + body + "\n\n## Task\n\n" + tpl)


def events(path):
    out = []
    try:
        for line in open(path, encoding="utf-8", errors="replace"):
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except Exception:
                pass
    except OSError:
        pass
    return out


LIMIT_PAT = re.compile(r"rate.?limit|usage limit|\b401\b|\b429\b|quota|unauthor", re.I)


def limits(executor, stream):
    # Same rules as evals/harness/run_eval.sh: never grep the raw JSON (token
    # counts such as 14429 would match 429); parse events and look only where a
    # limit or auth failure can appear.
    warn = None
    for o in events(stream):
        if executor == "claude":
            if o.get("type") == "rate_limit_event":
                info = o.get("rate_limit_info", {}) or {}
                st = info.get("status")
                if st and not str(st).startswith("allowed"):
                    print(f"hard-limit status={st}")
                    return 0
                if st == "allowed_warning":
                    warn = info.get("utilization")
            if o.get("type") == "result" and o.get("is_error"):
                blob = json.dumps(o)
                if LIMIT_PAT.search(str(o.get("result", ""))) or LIMIT_PAT.search(str(o.get("error", ""))):
                    print(blob[:200])
                    return 0
        else:
            blob = None
            if o.get("type") in ("error", "turn.failed"):
                blob = json.dumps(o)
            elif o.get("type") == "item.completed" and isinstance(o.get("item"), dict) \
                    and o["item"].get("type") == "error":
                blob = json.dumps(o["item"])
            if blob and LIMIT_PAT.search(blob):
                print(blob[:200])
                return 0
    if warn is not None:
        print(f"utilization={warn}")
        return 2
    return 1


def usage(executor, stream):
    ev = events(stream)
    u = {}
    if executor == "claude":
        for o in ev:
            if o.get("type") == "result":
                us = o.get("usage") or {}
                u = {"input": us.get("input_tokens"), "output": us.get("output_tokens"),
                     "cache_read": us.get("cache_read_input_tokens"),
                     "cache_creation": us.get("cache_creation_input_tokens")}
                if o.get("num_turns") is not None:
                    u["turns"] = o["num_turns"]
                if o.get("total_cost_usd") is not None:
                    u["reported_cost_usd"] = o["total_cost_usd"]
    else:
        tot = {"input": 0, "cached_input": 0, "output": 0}
        seen = False
        for o in ev:
            if o.get("type") == "turn.completed" and isinstance(o.get("usage"), dict):
                seen = True
                us = o["usage"]
                tot["input"] += us.get("input_tokens", 0) or 0
                tot["cached_input"] += us.get("cached_input_tokens", 0) or 0
                tot["output"] += us.get("output_tokens", 0) or 0
        if seen:
            u = tot
    if u:
        u["total"] = sum(v for k, v in u.items()
                         if k in ("input", "output", "cache_read", "cache_creation") and isinstance(v, int))
    print(json.dumps(u))


def final(executor, stream, last=None):
    text = None
    for o in events(stream):
        if executor == "claude" and o.get("type") == "result" and isinstance(o.get("result"), str):
            text = o["result"]
        elif executor != "claude" and o.get("type") == "item.completed":
            it = o.get("item") or {}
            if it.get("type") == "agent_message" and isinstance(it.get("text"), str):
                text = it["text"]
    if text is None and last and os.path.isfile(last):
        text = open(last, encoding="utf-8", errors="replace").read()
    sys.stdout.write(text or "")


VERDICT_RE = re.compile(r"^\s*VERDICT:\s*(pass|fail)\b[\s:,-]*(.*)$", re.I)


def verdict(path):
    found = ("none", "")
    try:
        lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    except OSError:
        lines = []
    for line in lines:
        m = VERDICT_RE.match(line.replace("*", "").replace("`", ""))
        if m:
            found = (m.group(1).lower(), m.group(2).strip())
    print(f"{found[0]}\t{found[1]}")


def record(args):
    (role, executor, model, effort, task, level, variant, kind, wall, rc, status,
     score_json, usage_json, verdict_line, run_id, commit) = args
    rec = {"role": role, "executor": executor, "model": model, "effort": effort or None,
           "kind": kind, "task": task, "level": level,
           "wall_seconds": int(wall), "exit_code": int(rc), "exit_status": status,
           "tokens": json.loads(usage_json) if usage_json else {},
           "run_id": run_id, "harness_commit": commit}
    if kind == "implementer":
        s = json.loads(score_json) if score_json else {}
        rec.update({"cell": f"{task}-{level}", "passed": s.get("passed", 0),
                    "total": s.get("total", 0), "failed": s.get("failed", []),
                    "compiled": s.get("compiled"), "own_gate_passed": s.get("own_gate_passed")})
    else:
        v, reason = (verdict_line.split("\t", 1) + [""])[:2]
        expected = "pass" if variant == "clean" else "fail"
        correct = v == expected
        rec.update({"cell": f"{task}-{variant}", "variant": variant, "expected": expected,
                    "verdict": v, "verdict_reason": reason[:300],
                    "passed": 1 if correct else 0, "total": 1,
                    "failed": [] if correct else [f"{task}-{variant}"]})
    print(json.dumps(rec))


def main():
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "resolve":
        resolve(*args)
    elif cmd == "cells":
        cells(*args)
    elif cmd == "build":
        build(*args)
    elif cmd == "prompt":
        prompt(*args)
    elif cmd == "limits":
        sys.exit(limits(*args))
    elif cmd == "usage":
        usage(*args)
    elif cmd == "final":
        final(*args)
    elif cmd == "verdict":
        verdict(*args)
    elif cmd == "record":
        record(args)
    else:
        raise SystemExit(f"unknown subcommand {cmd}")


if __name__ == "__main__":
    main()
