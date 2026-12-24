"""status, list and switch."""
from __future__ import annotations

from . import plan as planlib
from .gh import Ctx, approved_by, checks_state, label_applied_by
from .report import Stop


def next_actor(issue: dict | None, pr: dict | None, labels: set[str], approved_ok: bool,
               checks: str, human_approvals: list[str]) -> tuple[str, str]:
    """Who must act next and what they should do. Pure: no I/O."""
    if issue is None:
        return "agent", "run `task preflight --reconcile`"
    if issue["state"] != "OPEN":
        return ("none", "done") if pr and pr["state"] == "MERGED" else ("human", "issue closed without a merged PR")
    if "needs-human" in labels:
        return "human", "answer the agent's question on the issue"
    if "agent:working" in labels:
        return "agent", "a run is in progress"
    if pr is None:
        return "agent", "commit the plan and open the pull request (`task pr`)"
    if pr["state"] == "MERGED":
        return "none", "merged"
    if pr["state"] == "CLOSED":
        return "human", "PR was closed without a merge"
    if not approved_ok:
        return "human", "review the plan, then apply the `approved` label"
    if pr["isDraft"]:
        return "agent", "implement, then mark the PR ready (`task pr --ready`)"
    if checks == "failing":
        return "agent", "fix the failing checks"
    if checks == "pending":
        return "none", "waiting for checks"
    if not human_approvals:
        return "human", "review and approve the pull request"
    return "human", "merge: tell the agent, or run `task merge --yes`"


def status(ctx: Ctx) -> dict:
    branch = ctx.branch()
    found = planlib.current_task(planlib.find_plans(ctx.root), ctx.repo, branch)
    if not found:
        return {"task": None, "branch": branch,
                "message": f"branch {branch} is not a task branch; run `task list` or `task switch`"}
    plan, entry = found
    issue = ctx.issue(entry["issue"])
    labels = {l["name"] for l in (issue or {}).get("labels", [])}
    prs = ctx.prs_for_branch(entry["branch"])
    pr = next((p for p in prs if p["state"] == "OPEN"), prs[0] if prs else None)
    _, allowed = ctx.allowlist()
    who = label_applied_by(ctx.label_events(entry["issue"]), "approved") if "approved" in labels else None
    approved_ok = bool(who and who in allowed)
    checks = checks_state(pr) if pr else "none"
    humans = approved_by(pr, allowed) if pr else []
    actor, action = next_actor(issue, pr, labels, approved_ok, checks, humans)
    return {
        "task": {"plan": plan.id, "title": plan.meta["title"], "repo": ctx.repo, **entry},
        "issue": {"state": (issue or {}).get("state"), "labels": sorted(labels),
                  "approved_by": who, "approved_counts": approved_ok},
        "pr": None if not pr else {"number": pr["number"], "state": pr["state"], "draft": pr["isDraft"],
                                   "checks": checks, "approved_by": humans},
        "next": {"actor": actor, "action": action},
        "dirty": len(ctx.dirty()),
    }


def status_text(s: dict) -> str:
    if not s["task"]:
        return s["message"]
    t, i, p, n = s["task"], s["issue"], s["pr"], s["next"]
    lines = [f"task    plan {t['plan']}: {t['title']}",
             f"issue   #{t['issue']} {i['state']} labels={','.join(i['labels']) or '-'}"
             + (f" approved_by={i['approved_by']}" + ("" if i["approved_counts"] else " (not allowlisted)") if i["approved_by"] else ""),
             f"branch  {t['branch']}" + (f" ({s['dirty']} uncommitted)" if s["dirty"] else "")]
    lines.append("pr      none yet" if not p else
                 f"pr      #{p['number']} {p['state']}{' draft' if p['draft'] else ''} checks={p['checks']}"
                 f" approvals={','.join(p['approved_by']) or '-'}")
    lines.append(f"next    {n['actor']}: {n['action']}")
    return "\n".join(lines)


def list_tasks(ctx: Ctx) -> list[dict]:
    prs = ctx.open_prs()
    out = []
    for i in ctx.open_issues():
        pr = next((p for p in prs if p["headRefName"].startswith(f"agents/{i['number']}-")), None)
        out.append({"issue": i["number"], "title": i["title"],
                    "labels": sorted(l["name"] for l in i["labels"]),
                    "pr": None if not pr else {"number": pr["number"], "draft": pr["isDraft"],
                                               "branch": pr["headRefName"]}})
    return out


def list_text(tasks: list[dict]) -> str:
    if not tasks:
        return "no open tasks"
    rows = []
    for t in tasks:
        pr = "no PR" if not t["pr"] else f"PR #{t['pr']['number']}{' draft' if t['pr']['draft'] else ''}"
        rows.append(f"#{t['issue']:<4} {pr:<14} {t['title']}" + (f"  [{', '.join(t['labels'])}]" if t["labels"] else ""))
    return "\n".join(rows)


def resolve_branch(ctx: Ctx, target: str) -> str:
    if target.isdigit():
        n = int(target)
        for p in ctx.open_prs():  # a PR number (issues and PRs share one number space)
            if p["number"] == n and p["headRefName"].startswith("agents/"):
                return p["headRefName"]
        for p in ctx.open_prs():
            if p["headRefName"].startswith(f"agents/{n}-"):
                return p["headRefName"]
        heads = ctx.git("ls-remote", "--heads", "origin", f"agents/{n}-*").out.split()
        refs = [h.removeprefix("refs/heads/") for h in heads if h.startswith("refs/heads/")]
        if len(refs) == 1:
            return refs[0]
        raise Stop(f"no unique branch for issue #{n}")
    if "/" in target:
        return target
    for plan in planlib.find_plans(ctx.root):
        if plan.id == target and ctx.repo in plan.repos:
            return plan.repos[ctx.repo]["branch"]
    raise Stop(f"cannot resolve '{target}' to a branch")


def switch(ctx: Ctx, target: str) -> str:
    branch = resolve_branch(ctx, target)
    dirty = ctx.dirty()
    if dirty:
        raise Stop(f"working tree has {len(dirty)} uncommitted path(s); commit or stash first")
    ctx.git("fetch", "-q", "origin", branch, check=False)
    if ctx.git("rev-parse", "--verify", "--quiet", f"refs/heads/{branch}", check=False).code == 0:
        ctx.git("switch", branch)
    else:
        ctx.git("switch", "-c", branch, "--track", f"origin/{branch}")
    return branch
