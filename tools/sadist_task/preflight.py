"""Pre-flight: local checks, then the plan metadata compared with GitHub.

`check` mode reads only. `reconcile` creates what is missing, in this order:
labels, issue, linked branch, metadata, pull request. It never repairs a
contradiction silently; those are reported as STOP.
"""
from __future__ import annotations

import os
from pathlib import Path

import yaml

from . import plan as planlib
from .gh import Ctx
from .report import Report, Stop
from .taskpr import ensure_pr

LABELS_FILE = ".github/labels.yml"


def local_checks(ctx: Ctx, rep: Report) -> None:
    top = ctx.git("rev-parse", "--show-toplevel", check=False).out.strip()
    ok = top and Path(top).resolve() == ctx.root.resolve() and (ctx.root / "AGENTS.md").exists()
    rep.add("repo root", "ok" if ok else "stop", str(ctx.root) if ok else "not the coordination repo root")
    has_gh = ctx.gh("--version", check=False).code == 0
    rep.add("GitHub CLI", "ok" if has_gh else "stop", "" if has_gh else "gh is not installed")
    authed = has_gh and ctx.auth_ok()
    rep.add("GitHub authentication", "ok" if authed else "stop",
            "" if authed else "gh auth status failed; set GH_TOKEN for sadist-agent")
    env = os.environ.get("SADIST_ENV_ACTION")
    if env in ("created", "updated"):
        rep.add("python environment", "ok", env)
        rep.actions.append(f"{env} the python environment")
    elif env == "ok":
        rep.add("python environment", "ok")
    elif env:
        rep.add("python environment", "missing", env.removeprefix("fallback: ") + " (using system Python for now)")
    name = ctx.git("config", "user.name", check=False).out.strip()
    email = ctx.git("config", "user.email", check=False).out.strip()
    rep.add("git identity", "ok" if name and email else "stop",
            f"{name} <{email}>" if name and email else "user.name / user.email not set")
    if not any(os.environ.get(k) for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GOOGLE_API_KEY")):
        rep.add("model credentials", "info", "no provider key in the environment (fine if Docker Agent is set up another way)")
    dirty = ctx.dirty()
    rep.add("working tree", "info", f"{len(dirty)} changed path(s)" if dirty else "clean")


def ensure_labels(ctx: Ctx, rep: Report, reconcile: bool) -> None:
    wanted = yaml.safe_load((ctx.root / LABELS_FILE).read_text()) or []
    have = ctx.label_names()
    missing = [l for l in wanted if l["name"] not in have]
    if not missing:
        rep.add("labels", "ok")
        return
    names = ", ".join(l["name"] for l in missing)
    if not reconcile:
        rep.add("labels", "missing", names)
        return
    for l in missing:
        ctx.create_label(l["name"], l["color"], l.get("description", ""))
    rep.add("labels", "ok")
    rep.actions.append(f"created labels: {names}")


def start_task(ctx: Ctx, rep: Report, plan: planlib.Plan, title: str | None, base: str,
               body: str | None, issue: int | None = None) -> dict:
    old = plan.repos.get(ctx.repo)
    if old:
        prev = ctx.issue(old["issue"])
        if prev and prev["state"] == "OPEN":
            raise Stop(f"plan {plan.id} still has an open task, issue #{old['issue']}")
    rel = plan.path.relative_to(ctx.root)
    if issue:  # adopt an issue a human already opened
        existing = ctx.issue(issue)
        if not existing:
            raise Stop(f"issue #{issue} not found")
        if existing["state"] != "OPEN":
            raise Stop(f"issue #{issue} is {existing['state'].lower()}")
        number, title = issue, title or existing["title"]
        rep.actions.append(f"adopted issue #{number}")
    else:
        number = ctx.create_issue(title, body or f"Task for plan {plan.id} (`{rel}`).\n\nSee the plan for goal, scope and acceptance criteria.")
        rep.actions.append(f"created issue #{number}")
    branch = f"agents/{number}-{planlib.slugify(title)}"
    ctx.develop(number, branch, base)
    rep.actions.append(f"created branch {branch} linked to issue #{number}, from {base}")
    entry = {"issue": number, "branch": branch}
    planlib.set_entry(plan, ctx.repo, entry)
    rep.actions.append(f"wrote the task metadata into {rel} (not committed yet)")
    return entry


def run(ctx: Ctx, reconcile: bool = False, plan_id: str | None = None, title: str | None = None,
        base: str | None = None, body: str | None = None, issue: int | None = None) -> Report:
    rep = Report()
    local_checks(ctx, rep)
    if rep.exit_code == 2:
        return rep
    try:
        plans = planlib.find_plans(ctx.root)
        bad = [p for p in plans if p.errors and p.meta is not None]
        for p in bad:
            rep.add(f"plan metadata {p.path.name}", "stop", "; ".join(p.errors))
        if bad:
            return rep
        branch = ctx.branch()
        found = planlib.current_task(plans, ctx.repo, branch)
        ensure_labels(ctx, rep, reconcile)
        if not found:
            _no_task(ctx, rep, plans, branch, reconcile, plan_id, title, base, body, issue)
            return rep
        plan, entry = found
        rep.task = {"plan": plan.id, "repo": ctx.repo, **entry}
        _known_task(ctx, rep, plan, entry, branch, reconcile)
    except Stop as e:
        rep.add("stopped", "stop", str(e))
    return rep


def _no_task(ctx, rep, plans, branch, reconcile, plan_id, title, base, body, issue=None) -> None:
    default = ctx.default_branch()
    if branch.startswith("agents/"):
        raise Stop(f"branch {branch} belongs to no plan; add its metadata or switch branches")
    if branch != default and not base:
        raise Stop(f"unexpected branch {branch}; start from {default} or a task branch")
    rep.add("task", "missing", f"no plan has branch {branch}")
    if not reconcile:
        return
    if not title and not issue:
        raise Stop("pass --title <text> (or --issue <n> to adopt an existing issue) to start a task")
    if not plan_id and len(plans) == 1:
        plan_id = plans[0].id
    if not plan_id:
        raise Stop("several plans exist; pass --plan <id>")
    plan = next((p for p in plans if p.id == plan_id), None)
    if not plan:
        raise Stop(f"no plan with id {plan_id}")
    entry = start_task(ctx, rep, plan, title, base or default, body, issue)
    rep.task = {"plan": plan.id, "repo": ctx.repo, **entry}
    rep.checks = [c for c in rep.checks if c.name != "task"]
    rep.add("task", "ok", f"issue #{entry['issue']}, branch {entry['branch']}")
    rep.add("pull request", "info", "opens after the first commit: run `task pr`")


def _known_task(ctx, rep, plan, entry, branch, reconcile) -> None:
    issue = ctx.issue(entry["issue"])
    if not issue:
        raise Stop(f"issue #{entry['issue']} not found")
    if issue["state"] != "OPEN":
        raise Stop(f"issue #{entry['issue']} is {issue['state'].lower()}; the plan's metadata is stale")
    rep.add("issue", "ok", f"#{issue['number']} {issue['title']}")
    if ctx.remote_branch_exists(branch):
        rep.add("branch", "ok", f"{branch} exists on origin")
    elif reconcile:
        ctx.git("push", "-u", "origin", branch)
        rep.add("branch", "ok", f"{branch} pushed")
        rep.actions.append(f"pushed {branch}")
    else:
        rep.add("branch", "missing", f"{branch} is not on origin")
    prs = ctx.prs_for_branch(branch)
    live = [p for p in prs if p["state"] == "OPEN"]
    if prs and not live:
        rep.add("pull request", "info", f"PR #{prs[0]['number']} is {prs[0]['state'].lower()}")
        return
    if live:
        pr = live[0]
        closes = [i["number"] for i in pr.get("closingIssuesReferences") or []]
        if entry.get("pr") not in (None, pr["number"]):
            raise Stop(f"metadata says PR #{entry['pr']}, GitHub has #{pr['number']}")
        problems = []
        if entry.get("pr") is None:
            problems.append("PR number not in the plan metadata")
        if entry["issue"] not in closes:
            problems.append(f"PR does not close #{entry['issue']}")
        if not problems:
            rep.add("pull request", "ok", f"#{pr['number']} {'draft' if pr['isDraft'] else 'ready'}")
        elif reconcile:
            ensure_pr(ctx, plan, entry, rep.actions)
            rep.add("pull request", "ok", f"#{pr['number']} reconciled")
        else:
            rep.add("pull request", "missing", "; ".join(problems))
        return
    ahead = ctx.commits_ahead(plan.meta["base"], branch)
    if ahead == 0:
        rep.add("pull request", "info", f"no commits ahead of {plan.meta['base']} yet")
    elif reconcile:
        n = ensure_pr(ctx, plan, entry, rep.actions)
        rep.add("pull request", "ok", f"#{n} opened")
    else:
        rep.add("pull request", "missing", f"{ahead} commit(s) ahead, no PR")
