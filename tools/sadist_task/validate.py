"""Offline checks of the files the delivery loop depends on.

Needs no GitHub access, so it runs the same way locally and in CI.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml

from . import plan as planlib
from .report import Report

SKIP_DIRS = {".git", ".idea", "node_modules"}


def _yaml_files(root: Path) -> list[Path]:
    found = []
    for pattern in (".agents/*.yaml", ".agents/*.yml", ".github/**/*.yml", ".github/**/*.yaml"):
        found += [p for p in root.glob(pattern) if not SKIP_DIRS & set(p.parts)]
    return sorted(set(found))


def _load(path: Path, rep: Report, root: Path):
    rel = path.relative_to(root)
    try:
        data = yaml.safe_load(path.read_text())
    except yaml.YAMLError as e:
        rep.add(f"{rel}", "stop", f"not valid YAML: {str(e).splitlines()[0]}")
        return None
    return data


def check_plans(root: Path, rep: Report) -> None:
    plans = planlib.find_plans(root)
    if not plans:
        rep.add("plans", "stop", f"no plan files in {planlib.PLANS_DIR}")
    for p in plans:
        problems = list(p.errors)
        if p.meta and not problems:
            prefix = p.path.stem.split("-")[0]
            if p.meta["plan"] != prefix:
                problems.append(f"plan id {p.meta['plan']!r} does not match the file name prefix {prefix!r}")
        rep.add(f"plan {p.path.name}", "stop" if problems else "ok", "; ".join(problems))


def check_labels(root: Path, rep: Report) -> None:
    path = root / ".github/labels.yml"
    if not path.exists():
        return rep.add(".github/labels.yml", "stop", "missing")
    data = _load(path, rep, root)
    if data is None:
        return
    bad = []
    names = set()
    for item in data if isinstance(data, list) else []:
        ok = (isinstance(item, dict) and isinstance(item.get("name"), str)
              and re.fullmatch(r"[0-9a-fA-F]{6}", str(item.get("color", ""))))
        if not ok:
            bad.append(str(item))
        elif item["name"] in names:
            bad.append(f"duplicate {item['name']}")
        else:
            names.add(item["name"])
    if not isinstance(data, list) or bad or not names:
        rep.add(".github/labels.yml", "stop", "needs a list of {name, color (6 hex digits)}: " + "; ".join(bad))
    else:
        rep.add(".github/labels.yml", "ok", f"{len(names)} labels")


def check_access(root: Path, rep: Report) -> None:
    path = root / ".github/agent-access.yml"
    if not path.exists():
        return rep.add(".github/agent-access.yml", "stop", "missing")
    data = _load(path, rep, root)
    if data is None:
        return
    problems = []
    if not isinstance(data, dict) or data.get("version") != 1:
        problems.append("version must be 1")
    else:
        agent, allowed = data.get("agent_login"), data.get("allowed_logins")
        if not isinstance(agent, str) or not agent:
            problems.append("agent_login must be a string")
        if (not isinstance(allowed, list) or not allowed
                or not all(isinstance(x, str) and x for x in allowed)):
            problems.append("allowed_logins must be a non-empty list of logins")
        elif isinstance(agent, str) and agent.lower() in {x.lower() for x in allowed}:
            problems.append("the agent's own login must not be allowlisted")
    rep.add(".github/agent-access.yml", "stop" if problems else "ok", "; ".join(problems))


# Docker Agent drops a script tool whose `cmd` is not a plain command line or
# whose args are not declared, without any warning. This is what we rely on.
TASK_TOOLS = ("task_status", "task_list", "task_switch", "task_validate", "task_preflight",
              "task_preflight_reconcile", "task_pr", "task_comment", "task_label", "task_merge")


def _script_problems(agents: dict, root: Path) -> list[str]:
    problems = []
    for name, agent in agents.items():
        tools = {}
        for ts in (agent or {}).get("toolsets") or []:
            if isinstance(ts, dict) and ts.get("type") == "script":
                tools.update(ts.get("shell") or {})
        for tool in TASK_TOOLS:
            if tool not in tools:
                problems.append(f"{name}: tool {tool} is missing")
        for tool, spec in tools.items():
            cmd = (spec or {}).get("cmd", "")
            args = (spec or {}).get("args") or {}
            for var in sorted(set(re.findall(r"\$\{?([a-z_][a-z0-9_]*)\b", cmd))):
                if var in ("target", "body", "summary", "ready", "plan", "title", "issue", "op", "name",
                           "needs_human") and var not in args:
                    problems.append(f"{name}: {tool} uses ${var} but does not declare it in args")
            if "\n" in cmd.strip() and "set --" in cmd:
                problems.append(f"{name}: {tool} builds its command line in shell; use agent-tool")
    return problems


def check_agents(root: Path, rep: Report) -> None:
    path = root / ".agents/sadist.yaml"
    if not path.exists():
        return rep.add(".agents/sadist.yaml", "stop", "missing")
    data = _load(path, rep, root)
    if data is None:
        return
    problems = []
    agents = (data or {}).get("agents") if isinstance(data, dict) else None
    if not isinstance(agents, dict):
        problems.append("no agents")
    else:
        for name in ("planner", "coder"):
            agent = agents.get(name)
            if not isinstance(agent, dict):
                problems.append(f"agent {name} is missing")
                continue
            instr = agent.get("instruction_file")
            if instr and not (path.parent / instr).exists():
                problems.append(f"{name}: instruction_file {instr} not found")
    problems += _script_problems(agents if isinstance(agents, dict) else {}, root)
    rep.add(".agents/sadist.yaml", "stop" if problems else "ok", "; ".join(problems))


UNTRUSTED = re.compile(r"\$\{\{[^}]*github\.(?:event\.(?:issue|comment|pull_request|review|head_commit)\."
                       r"(?:title|body|message|label|name|ref)|head_ref)[^}]*\}\}")


def _injection_problems(data: dict) -> list[str]:
    """Untrusted text in a `run:` script is a shell injection; pass it through env or a file."""
    problems = []
    for job_name, job in (data.get("jobs") or {}).items():
        for step in (job or {}).get("steps") or []:
            hit = UNTRUSTED.search(str((step or {}).get("run", "")))
            if hit:
                problems.append(f"job {job_name}: {hit.group(0)} is interpolated into a run script")
    return problems


def check_workflows(root: Path, rep: Report) -> None:
    for path in sorted((root / ".github/workflows").glob("*.y*ml")):
        data = _load(path, rep, root)
        if data is None:
            continue
        rel = path.relative_to(root)
        # YAML 1.1 reads the key `on` as the boolean True.
        triggers = isinstance(data, dict) and (True in data or "on" in data)
        jobs = isinstance(data, dict) and isinstance(data.get("jobs"), dict) and data["jobs"]
        problems = []
        if not triggers:
            problems.append("no `on` triggers")
        if not jobs:
            problems.append("no jobs")
        if isinstance(data, dict):
            problems += _injection_problems(data)
        if isinstance(data, dict) and "permissions" not in data:
            problems.append("no top-level `permissions` (default to least privilege)")
        rep.add(str(rel), "stop" if problems else "ok", "; ".join(problems))


def check_yaml_parses(root: Path, rep: Report) -> None:
    done = {".github/labels.yml", ".github/agent-access.yml", ".agents/sadist.yaml"}
    for path in _yaml_files(root):
        rel = str(path.relative_to(root))
        if rel in done or rel.startswith(".github/workflows/"):
            continue
        if _load(path, rep, root) is not None:
            rep.add(rel, "ok")


def run(root: Path) -> Report:
    rep = Report()
    for check in (check_plans, check_labels, check_access, check_agents, check_workflows, check_yaml_parses):
        check(root, rep)
    return rep
